
from django.db.models import (
    Count,
    Q,
    Prefetch,
    Exists,
    OuterRef,
)

from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework.decorators import (
    api_view,
    permission_classes,
)

from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import BasePermission
from rest_framework.response import Response
from rest_framework import status

from unit_app.models import (
    Organization,
    OrganizationMembership,
    OrganizationSubscription,
    Property,
    Unit,
    ConstructionProject,
)


# =====================================================
# CONSTANTS
# =====================================================

SUBSCRIPTION_CATEGORIES = (
    "property_management",
    "project_management",
)

SUBSCRIPTION_CATEGORY_LABELS = {
    "property_management": "Property Management",
    "project_management": "Project Management",
}

SUBSCRIPTION_STATUSES = (
    "none",
    "trial",
    "active",
    "past_due",
    "expired",
    "cancelled",
    "suspended",
)


# =====================================================
# PERMISSIONS
# =====================================================

class IsPlatformAdmin(BasePermission):

    message = "Platform administrator access required."

    def has_permission(self, request, view):

        user = request.user

        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and (
                user.is_staff
                or user.is_superuser
            )
        )


# =====================================================
# PAGINATION
# =====================================================

class OrganizationPagination(PageNumberPagination):

    page_size = 10

    page_size_query_param = "page_size"

    max_page_size = 100


# =====================================================
# EMPTY SUBSCRIPTION DATA
# =====================================================

def empty_subscription(category=None):

    return {
        "id": None,

        "category": category,

        "package_type": category,

        "category_display": (
            SUBSCRIPTION_CATEGORY_LABELS.get(category)
        ),

        "has_subscription": False,

        "package_id": None,

        "plan": "No Plan",

        "status": "none",

        "effective_status": "none",

        "billing_cycle": None,

        "trial_end": None,

        "current_period_end": None,

        "is_active": False,
    }


# =====================================================
# EFFECTIVE SUBSCRIPTION STATUS
# =====================================================

def effective_subscription_status(
    subscription,
    now=None,
):

    now = now or timezone.now()

    if subscription.status == "trial":

        if (
            not subscription.trial_end
            or subscription.trial_end <= now
        ):

            return "expired"

    elif subscription.status == "active":

        if (
            not subscription.current_period_end
            or subscription.current_period_end <= now
        ):

            return "expired"

    return subscription.status


# =====================================================
# SERIALIZE SINGLE SUBSCRIPTION
# =====================================================

def serialize_subscription(subscription):

    if not subscription:
        return empty_subscription()

    package = subscription.package
    package_type = subscription.package_type

    effective_status = effective_subscription_status(
        subscription
    )

    return {
        "id": subscription.id,

        "category": package_type,

        "package_type": package_type,

        "category_display": (
            SUBSCRIPTION_CATEGORY_LABELS.get(
                package_type,
                package_type,
            )
        ),

        "has_subscription": True,

        "package_id": (
            package.id if package else None
        ),

        "plan": (
            package.name if package else "No Plan"
        ),

        "status": subscription.status,

        "effective_status": effective_status,

        "billing_cycle": subscription.billing_cycle,

        "trial_end": subscription.trial_end,

        "current_period_end": (
            subscription.current_period_end
        ),

        "is_active": effective_status in (
            "active",
            "trial",
        ),
    }


# =====================================================
# GET ORGANIZATION SUBSCRIPTIONS
# =====================================================

def subscription_data(organization):

    subscriptions = getattr(
        organization,
        "prefetched_subscriptions",
        None,
    )

    if subscriptions is None:

        subscriptions = (
            OrganizationSubscription.objects
            .filter(organization=organization)
            .select_related("package")
            .order_by("-id")
        )

    result = {
        category: empty_subscription(category)
        for category in SUBSCRIPTION_CATEGORIES
    }

    for subscription in subscriptions:

        package_type = subscription.package_type

        if package_type not in result:
            continue

        if result[package_type]["has_subscription"]:
            continue

        result[package_type] = serialize_subscription(
            subscription
        )

    return result


# =====================================================
# LEGACY SUBSCRIPTION COMPATIBILITY
# =====================================================

def primary_subscription_data(
    subscriptions,
    category=None,
):

    # Preserve the old "subscription" response field
    # for existing frontend screens.

    if category in SUBSCRIPTION_CATEGORIES:

        return subscriptions[category]

    # Prefer an active property management subscription.

    property_subscription = subscriptions[
        "property_management"
    ]

    project_subscription = subscriptions[
        "project_management"
    ]

    if property_subscription["is_active"]:

        return property_subscription

    if project_subscription["is_active"]:

        return project_subscription

    if property_subscription["has_subscription"]:

        return property_subscription

    if project_subscription["has_subscription"]:

        return project_subscription

    return empty_subscription()


# =====================================================
# SERIALIZE ORGANIZATION
# =====================================================

def serialize_organization(
    org,
    subscription_category=None,
):

    owner = org.created_by

    subscriptions = subscription_data(org)

    primary_subscription = primary_subscription_data(
        subscriptions,
        subscription_category,
    )

    active_subscriptions = sum(
        1
        for subscription in subscriptions.values()
        if subscription["is_active"]
    )

    subscription_count = sum(
        1
        for subscription in subscriptions.values()
        if subscription["has_subscription"]
    )

    return {
        "id": org.id,

        "name": org.name,

        "slug": org.slug,

        "organization_type": org.organization_type,

        "logo": org.logo,

        "email": org.email,

        "phone_number": org.phone_number,

        "country": org.country,

        "county": org.county,

        "city": org.city,

        "address": org.address,

        "website": org.website,

        "is_verified": org.is_verified,

        "created_at": org.created_at,

        # =============================================
        # ORGANIZATION OWNER
        # =============================================

        "owner": {
            "id": owner.id,

            "name": (
                owner.get_full_name()
                or owner.get_username()
            ),

            "username": owner.get_username(),

            "email": owner.email,

        } if owner else None,

        # =============================================
        # ORGANIZATION STATISTICS
        # =============================================

        "properties": org.property_count,

        "units": org.unit_count,

        "projects": org.project_count,

        "members": org.member_count,

        # =============================================
        # SUBSCRIPTION INFORMATION
        # =============================================

        # Legacy frontend compatibility.

        "subscription": primary_subscription,

        # New category-based subscription structure.

        "subscriptions": subscriptions,

        "property_management_subscription": (
            subscriptions["property_management"]
        ),

        "project_management_subscription": (
            subscriptions["project_management"]
        ),

        "subscription_count": subscription_count,

        "active_subscription_count": (
            active_subscriptions
        ),

        "has_active_subscription": (
            active_subscriptions > 0
        ),
    }


# =====================================================
# ORGANIZATION QUERYSET
# =====================================================

def organization_queryset():

    subscriptions_queryset = (
        OrganizationSubscription.objects
        .select_related("package")
        .order_by("-id")
    )

    return (
        Organization.objects

        # ForeignKey relationship.

        .select_related("created_by")

        # Reverse ForeignKey relationship.

        .prefetch_related(
            Prefetch(
                "subscriptions",
                queryset=subscriptions_queryset,
                to_attr="prefetched_subscriptions",
            )
        )

        .annotate(

            property_count=Count(
                "properties",
                distinct=True,
            ),

            unit_count=Count(
                "properties__units",
                distinct=True,
            ),

            project_count=Count(
                "construction_projects",
                distinct=True,
            ),

            member_count=Count(
                "memberships",
                distinct=True,
            ),
        )
    )


# =====================================================
# SUBSCRIPTION STATUS FILTER
# =====================================================

def filter_subscription_status(
    queryset,
    plan_status,
    category=None,
):

    now = timezone.now()

    subscriptions = (
        OrganizationSubscription.objects.filter(
            organization_id=OuterRef("pk"),
        )
    )

    if category:

        subscriptions = subscriptions.filter(
            package_type=category,
        )

    if plan_status == "none":

        return queryset.filter(
            ~Exists(subscriptions)
        )

    if plan_status == "active":

        subscriptions = subscriptions.filter(
            status="active",
            current_period_end__gt=now,
        )

    elif plan_status == "trial":

        subscriptions = subscriptions.filter(
            status="trial",
            trial_end__gt=now,
        )

    elif plan_status == "expired":

        subscriptions = subscriptions.filter(

            Q(status="expired")

            | Q(
                status="active",
                current_period_end__lte=now,
            )

            | Q(
                status="active",
                current_period_end__isnull=True,
            )

            | Q(
                status="trial",
                trial_end__lte=now,
            )

            | Q(
                status="trial",
                trial_end__isnull=True,
            )
        )

    elif plan_status:

        subscriptions = subscriptions.filter(
            status=plan_status,
        )

    return queryset.filter(
        Exists(subscriptions)
    )


# =====================================================
# ADMIN ORGANIZATIONS LIST
# =====================================================

@api_view(["GET"])
@permission_classes([IsPlatformAdmin])
def admin_organizations(request):

    queryset = organization_queryset()

    # =============================================
    # QUERY PARAMETERS
    # =============================================

    search = request.query_params.get(
        "search", ""
    ).strip()

    verified = request.query_params.get(
        "verified", ""
    ).strip().lower()

    org_type = request.query_params.get(
        "type", ""
    ).strip()

    plan_status = request.query_params.get(
        "plan_status", ""
    ).strip().lower()

    subscription_category = (
        request.query_params.get("package_type")
        or request.query_params.get("category")
        or request.query_params.get("subscription_category")
        or ""
    ).strip().lower()

    # Support subscription_category as an alias.

    if not subscription_category:

        subscription_category = (
            request.query_params.get(
                "subscription_category", ""
            ).strip().lower()
        )

    if subscription_category == "all":

        subscription_category = ""

    if plan_status == "all":

        plan_status = ""

    if verified == "all":

        verified = ""

    if org_type == "all":

        org_type = ""

    # =============================================
    # VALIDATE FILTERS
    # =============================================

    if (
        subscription_category
        and subscription_category
        not in SUBSCRIPTION_CATEGORIES
    ):

        return Response(
            {
                "message": (
                    "Invalid subscription category."
                ),
                "valid_categories": (
                    SUBSCRIPTION_CATEGORIES
                ),
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    if (
        plan_status
        and plan_status not in SUBSCRIPTION_STATUSES
    ):

        return Response(
            {
                "message": "Invalid subscription status.",
                "valid_statuses": SUBSCRIPTION_STATUSES,
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    if verified not in ("", "true", "false"):

        return Response(
            {
                "message": (
                    "verified must be true or false."
                ),
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    # =============================================
    # SEARCH
    # =============================================

    if search:

        queryset = queryset.filter(

            Q(name__icontains=search)

            | Q(slug__icontains=search)

            | Q(email__icontains=search)

            | Q(phone_number__icontains=search)

            | Q(created_by__username__icontains=search)

            | Q(created_by__email__icontains=search)

            | Q(created_by__first_name__icontains=search)

            | Q(created_by__last_name__icontains=search)
        )

    # =============================================
    # VERIFICATION FILTER
    # =============================================

    if verified == "true":

        queryset = queryset.filter(
            is_verified=True
        )

    elif verified == "false":

        queryset = queryset.filter(
            is_verified=False
        )

    # =============================================
    # ORGANIZATION TYPE FILTER
    # =============================================

    if org_type:

        queryset = queryset.filter(
            organization_type=org_type
        )

    # =============================================
    # SUBSCRIPTION FILTER
    # =============================================

    if plan_status or subscription_category:

        queryset = filter_subscription_status(
            queryset=queryset,
            plan_status=plan_status,
            category=subscription_category or None,
        )

    # =============================================
    # ORDERING
    # =============================================

    queryset = queryset.order_by(
        "-created_at",
        "-id",
    )

    # =============================================
    # PAGINATION
    # =============================================

    paginator = OrganizationPagination()

    page = paginator.paginate_queryset(
        queryset,
        request,
    )

    results = [
        serialize_organization(
            org,
            subscription_category=(
                subscription_category or None
            ),
        )
        for org in page
    ]

    return paginator.get_paginated_response(
        results
    )


# =====================================================
# SUBSCRIPTION STATISTICS HELPER
# =====================================================

def get_subscription_stats(queryset, now):

    active = queryset.filter(
        status="active",
        current_period_end__gt=now,
    )

    trials = queryset.filter(
        status="trial",
        trial_end__gt=now,
    )

    expired = queryset.filter(

        Q(status="expired")

        | Q(
            status="active",
            current_period_end__lte=now,
        )

        | Q(
            status="active",
            current_period_end__isnull=True,
        )

        | Q(
            status="trial",
            trial_end__lte=now,
        )

        | Q(
            status="trial",
            trial_end__isnull=True,
        )
    )

    valid_subscriptions = queryset.filter(

        Q(
            status="active",
            current_period_end__gt=now,
        )

        | Q(
            status="trial",
            trial_end__gt=now,
        )
    )

    return {
        "total": queryset.count(),

        "active": active.count(),

        "trial": trials.count(),

        "expired": expired.count(),

        "past_due": queryset.filter(
            status="past_due"
        ).count(),

        "cancelled": queryset.filter(
            status="cancelled"
        ).count(),

        "suspended": queryset.filter(
            status="suspended"
        ).count(),

        "active_organizations": (
            valid_subscriptions
            .values("organization_id")
            .distinct()
            .count()
        ),
    }


# =====================================================
# ADMIN ORGANIZATION STATISTICS
# =====================================================

@api_view(["GET"])
@permission_classes([IsPlatformAdmin])
def admin_organization_stats(request):

    now = timezone.now()

    organizations = Organization.objects.all()

    subscriptions = (
        OrganizationSubscription.objects.all()
    )

    property_subscriptions = subscriptions.filter(
        package_type="property_management",
    )

    project_subscriptions = subscriptions.filter(
        package_type="project_management",
    )

    total_stats = get_subscription_stats(
        subscriptions,
        now,
    )

    property_stats = get_subscription_stats(
        property_subscriptions,
        now,
    )

    project_stats = get_subscription_stats(
        project_subscriptions,
        now,
    )

    # Organizations without any subscription record.

    organizations_without_subscription = (
        organizations.filter(
            ~Exists(
                subscriptions.filter(
                    organization_id=OuterRef("pk")
                )
            )
        ).count()
    )

    # Organizations without a currently valid
    # paid subscription or trial.

    valid_subscriptions = subscriptions.filter(

        Q(
            status="active",
            current_period_end__gt=now,
        )

        | Q(
            status="trial",
            trial_end__gt=now,
        )
    )

    organizations_without_active_subscription = (
        organizations.filter(
            ~Exists(
                valid_subscriptions.filter(
                    organization_id=OuterRef("pk")
                )
            )
        ).count()
    )

    return Response({

        # =============================================
        # ORGANIZATION STATISTICS
        # =============================================

        "total": organizations.count(),

        "verified": organizations.filter(
            is_verified=True
        ).count(),

        "unverified": organizations.filter(
            is_verified=False
        ).count(),

        # =============================================
        # GENERAL SUBSCRIPTION STATISTICS
        # =============================================

        "total_subscriptions": total_stats["total"],

        "active_subscriptions": total_stats["active"],

        "trial_subscriptions": total_stats["trial"],

        "expired_subscriptions": total_stats["expired"],

        "past_due_subscriptions": total_stats["past_due"],

        "cancelled_subscriptions": total_stats["cancelled"],

        "suspended_subscriptions": total_stats["suspended"],

        "organizations_with_active_subscription": (
            total_stats["active_organizations"]
        ),

        "organizations_without_subscription": (
            organizations_without_subscription
        ),

        "organizations_without_active_subscription": (
            organizations_without_active_subscription
        ),

        # =============================================
        # PROPERTY MANAGEMENT SUBSCRIPTIONS
        # =============================================

        "property_management": property_stats,

        # =============================================
        # PROJECT MANAGEMENT SUBSCRIPTIONS
        # =============================================

        "project_management": project_stats,

        # =============================================
        # PLATFORM STATISTICS
        # =============================================

        "total_properties": Property.objects.count(),

        "total_units": Unit.objects.count(),

        "total_projects": (
            ConstructionProject.objects.count()
        ),
    })


# =====================================================
# ADMIN ORGANIZATION DETAILS
# =====================================================

@api_view(["GET"])
@permission_classes([IsPlatformAdmin])
def admin_organization_detail(
    request,
    organization_id,
):

    org = get_object_or_404(
        organization_queryset(),
        pk=organization_id,
    )

    # =============================================
    # ORGANIZATION PROPERTIES
    # =============================================

    properties = (
        Property.objects
        .filter(organization=org)
        .annotate(
            total_units=Count(
                "units",
                distinct=True,
            )
        )
        .order_by("-created_at", "-id")[:20]
    )

    # =============================================
    # ORGANIZATION PROJECTS
    # =============================================

    projects = (
        ConstructionProject.objects
        .filter(organization=org)
        .order_by("-created_at", "-id")[:20]
    )

    # =============================================
    # ORGANIZATION MEMBERS
    # =============================================

    memberships = (
        OrganizationMembership.objects
        .filter(organization=org)
        .select_related(
            "user",
            "primary_role",
        )
        .prefetch_related("roles")
        .order_by("-joined_at", "-id")[:20]
    )

    organization_data = serialize_organization(org)

    return Response({

        "organization": organization_data,

        # =============================================
        # SUBSCRIPTIONS
        # =============================================

        "subscriptions": (
            organization_data["subscriptions"]
        ),

        # =============================================
        # PROPERTIES
        # =============================================

        "properties": [

            {
                "id": item.id,

                "name": item.name,

                "property_code": item.property_code,

                "property_type": item.property_type,

                "status": item.status,

                "city": item.city,

                "units": item.total_units,
            }

            for item in properties
        ],

        # =============================================
        # PROJECTS
        # =============================================

        "projects": [

            {
                "id": item.id,

                "name": item.name,

                "project_code": item.project_code,

                "project_type": item.project_type,

                "status": item.status,
            }

            for item in projects
        ],

        # =============================================
        # MEMBERS
        # =============================================

        "members": [

            {
                "id": member.id,

                "user_id": member.user_id,

                "name": (
                    member.user.get_full_name()
                    or member.user.get_username()
                ),

                "email": member.user.email,

                "role": (
                    member.primary_role.name
                    if member.primary_role
                    else None
                ),

                "roles": [
                    role.name
                    for role in member.roles.all()
                ],

                "is_active": member.is_active,
            }

            for member in memberships
        ],

        # =============================================
        # SUMMARY
        # =============================================

        "summary": {

            "total_properties": org.property_count,

            "total_units": org.unit_count,

            "total_projects": org.project_count,

            "total_members": org.member_count,

            "active_members": (
                OrganizationMembership.objects.filter(
                    organization=org,
                    is_active=True,
                ).count()
            ),

            "subscription_count": (
                organization_data["subscription_count"]
            ),

            "active_subscription_count": (
                organization_data[
                    "active_subscription_count"
                ]
            ),
        },
    })


# =====================================================
# ADMIN ORGANIZATION VERIFICATION
# =====================================================

@api_view(["PATCH"])
@permission_classes([IsPlatformAdmin])
def admin_organization_verification(
    request,
    organization_id,
):

    org = get_object_or_404(
        Organization,
        pk=organization_id,
    )

    verified = request.data.get(
        "is_verified"
    )

    if type(verified) is not bool:

        return Response(
            {
                "message": (
                    "is_verified must be a boolean."
                ),
            },
            status=status.HTTP_400_BAD_REQUEST,
        )

    if org.is_verified != verified:

        org.is_verified = verified

        org.save(
            update_fields=[
                "is_verified",
                "updated_at",
            ]
        )

    return Response({

        "message": (
            "Organization verified successfully."
            if verified
            else "Organization verification removed."
        ),

        "id": org.id,

        "is_verified": org.is_verified,

    }, status=status.HTTP_200_OK)
