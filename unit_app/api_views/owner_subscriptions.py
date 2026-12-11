
from .common_imports import *


# ============================================================
# CONFIGURATION
# ============================================================

DEFAULT_PACKAGE_TYPE = "property_management"

VALID_PACKAGE_TYPES = {
    "property_management",
    "project_management",
}

ORGANIZATION_ADMIN_ROLES = {
    "organization_owner",
    "organization_admin",
}

SUBSCRIPTION_MANAGER_ROLES = {
    "property_management": {
        "property_manager",
    },
    "project_management": {
        "project_manager",
    },
}


# ============================================================
# RESPONSE HELPERS
# ============================================================

def subscription_error(message, status=400):
    return JsonResponse(
        {
            "success": False,
            "message": message,
        },
        status=status,
    )


def format_datetime(value):
    return value.isoformat() if value else None


def format_date(value):
    return value.strftime("%d %b %Y") if value else None


# ============================================================
# ORGANIZATION SUBSCRIPTION PERMISSIONS
# ============================================================

def get_subscription_manager(
    user,
    organization_id,
    package_type=DEFAULT_PACKAGE_TYPE,
):
    if package_type not in VALID_PACKAGE_TYPES:
        return (
            None,
            None,
            subscription_error(
                "Invalid package type."
            ),
        )

    try:
        organization_id = int(organization_id)

        if organization_id <= 0:
            raise ValueError

    except (TypeError, ValueError):
        return (
            None,
            None,
            subscription_error(
                "Invalid organization ID."
            ),
        )

    try:
        organization = Organization.objects.get(
            id=organization_id
        )

    except Organization.DoesNotExist:
        return (
            None,
            None,
            subscription_error(
                "Organization not found.",
                status=404,
            ),
        )

    membership = (
        OrganizationMembership.objects
        .prefetch_related("roles")
        .filter(
            organization=organization,
            user=user,
            is_active=True,
        )
        .first()
    )

    if not membership:
        return (
            None,
            None,
            subscription_error(
                "You do not belong to this organization.",
                status=403,
            ),
        )

    roles = set(
        membership.roles
        .filter(is_active=True)
        .values_list("code", flat=True)
    )

    allowed_roles = (
        ORGANIZATION_ADMIN_ROLES
        | SUBSCRIPTION_MANAGER_ROLES.get(
            package_type,
            set(),
        )
    )

    if not roles.intersection(allowed_roles):
        return (
            None,
            None,
            subscription_error(
                "You do not have permission to manage "
                "this subscription.",
                status=403,
            ),
        )

    return (
        organization,
        membership,
        None,
    )


# ============================================================
# PACKAGE SERIALIZER
# ============================================================

def serialize_package(package):

    return {
        # Basic information
        "id": package.id,
        "code": package.code,
        "name": package.name,
        "description": package.description,
        "package_type": package.package_type,

        "package_type_display": (
            package.get_package_type_display()
        ),

        # Pricing
        "monthly_price": str(
            package.monthly_price
        ),

        "yearly_price": str(
            package.yearly_price
        ),

        "yearly_savings": str(
            package.yearly_savings
        ),

        "yearly_discount_percentage": float(
            package.yearly_discount_percentage
        ),

        # Package configuration
        "is_active": package.is_active,

        "is_custom_pricing": (
            package.is_custom_pricing
        ),

        "is_recommended": (
            package.is_recommended
        ),

        "sort_order": package.sort_order,

        # ====================================================
        # SHARED RESOURCE LIMITS
        # ====================================================

        "max_users": package.max_users,

        # ====================================================
        # PROPERTY MANAGEMENT RESOURCE LIMITS
        # ====================================================

        "max_properties": (
            package.max_properties
        ),

        "max_units": (
            package.max_units
        ),

        "max_portfolios": (
            package.max_portfolios
        ),

        # ====================================================
        # PROJECT MANAGEMENT RESOURCE LIMITS
        # ====================================================

        "max_projects": (
            package.max_projects
        ),

        "max_workforce": (
            package.max_workforce
        ),

        # ====================================================
        # PROPERTY MANAGEMENT FEATURES
        # ====================================================

        "has_maintenance": (
            package.has_maintenance
        ),

        "has_kaskazi_integration": (
            package.has_kaskazi_integration
        ),

        "has_owner_portal": (
            package.has_owner_portal
        ),

        "has_tenant_portal": (
            package.has_tenant_portal
        ),

        # ====================================================
        # PROJECT MANAGEMENT FEATURES
        # ====================================================

        "has_project_planning": (
            package.has_project_planning
        ),

        "has_task_management": (
            package.has_task_management
        ),

        "has_milestones": (
            package.has_milestones
        ),

        "has_site_diary": (
            package.has_site_diary
        ),

        "has_project_schedules": (
            package.has_project_schedules
        ),

        "has_boq": (
            package.has_boq
        ),

        "has_expense_management": (
            package.has_expense_management
        ),

        "has_procurement": (
            package.has_procurement
        ),

        "has_workforce_management": (
            package.has_workforce_management
        ),

        "has_risk_management": (
            package.has_risk_management
        ),

        "has_stakeholder_management": (
            package.has_stakeholder_management
        ),

        "has_quality_control": (
            package.has_quality_control
        ),

        "has_document_management": (
            package.has_document_management
        ),

        "has_project_closeout": (
            package.has_project_closeout
        ),

        "has_off_plan_sales": (
            package.has_off_plan_sales
        ),

        "has_project_reports": (
            package.has_project_reports
        ),

        # ====================================================
        # SHARED FEATURES
        # ====================================================

        "has_financial_reports": (
            package.has_financial_reports
        ),

        "has_advanced_reports": (
            package.has_advanced_reports
        ),

        "has_api_access": (
            package.has_api_access
        ),

        "has_priority_support": (
            package.has_priority_support
        ),

        # ====================================================
        # TIMESTAMPS
        # ====================================================

        "created_at": format_datetime(
            package.created_at
        ),

        "updated_at": format_datetime(
            package.updated_at
        ),
    }


# ============================================================
# SUBSCRIPTION SERIALIZER
# ============================================================

def serialize_subscription(subscription):

    if subscription is None:
        return None

    return {
        "id": subscription.id,

        "organization_id": (
            subscription.organization_id
        ),

        "package_type": (
            subscription.package_type
        ),

        "package_type_display": (
            subscription.get_package_type_display()
        ),

        # ====================================================
        # STATUS
        # ====================================================

        "status": (
            subscription.effective_status
        ),

        "billing_cycle": (
            subscription.billing_cycle
        ),

        "is_active": (
            subscription.is_active_subscription
        ),

        "is_trial_active": (
            subscription.is_trial_active
        ),

        "is_expired": (
            subscription.is_expired
        ),

        "days_remaining": (
            subscription.days_remaining
        ),

        # ====================================================
        # TRIAL INFORMATION
        # ====================================================

        "trial_start": format_datetime(
            subscription.trial_start
        ),

        "trial_end": format_datetime(
            subscription.trial_end
        ),

        "trial_end_display": format_date(
            subscription.trial_end
        ),

        # ====================================================
        # CURRENT BILLING PERIOD
        # ====================================================

        "current_period_start": format_datetime(
            subscription.current_period_start
        ),

        "current_period_start_display": format_date(
            subscription.current_period_start
        ),

        "current_period_end": format_datetime(
            subscription.current_period_end
        ),

        "current_period_end_display": format_date(
            subscription.current_period_end
        ),

        # ====================================================
        # EXPIRATION
        # ====================================================

        "expiration_date": format_datetime(
            subscription.expiration_date
        ),

        "expiration_date_display": format_date(
            subscription.expiration_date
        ),

        "auto_renew": (
            subscription.auto_renew
        ),

        "cancelled_at": format_datetime(
            subscription.cancelled_at
        ),

        # ====================================================
        # PACKAGE
        # ====================================================

        "package": serialize_package(
            subscription.package
        ),

        # ====================================================
        # TIMESTAMPS
        # ====================================================

        "created_at": format_datetime(
            subscription.created_at
        ),

        "updated_at": format_datetime(
            subscription.updated_at
        ),
    }


# ============================================================
# GET SUBSCRIPTION PACKAGES
# ============================================================

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def subscription_packages(request):

    package_type = (
        request.query_params.get(
            "package_type",
            DEFAULT_PACKAGE_TYPE,
        )
        .strip()
        .lower()
    )

    if package_type not in VALID_PACKAGE_TYPES:
        return subscription_error(
            "Invalid package type. Choose "
            "property_management or project_management."
        )

    packages = (
        SubscriptionPackage.objects
        .filter(
            package_type=package_type,
            is_active=True,
        )
        .order_by(
            "sort_order",
            "monthly_price",
            "id",
        )
    )

    results = [
        serialize_package(package)
        for package in packages
    ]

    return JsonResponse(
        {
            "success": True,

            "package_type": package_type,

            "count": len(results),

            "packages": results,
        },
        status=200,
    )


# ============================================================
# GET CURRENT ORGANIZATION SUBSCRIPTION
# ============================================================

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def current_subscription(request):

    organization_id = request.query_params.get(
        "organization_id"
    )

    package_type = (
        request.query_params.get(
            "package_type",
            DEFAULT_PACKAGE_TYPE,
        )
        .strip()
        .lower()
    )

    # Validate organization
    if not organization_id:
        return subscription_error(
            "organization_id is required."
        )

    # Validate package category
    if package_type not in VALID_PACKAGE_TYPES:
        return subscription_error(
            "Invalid package type."
        )

    # Validate membership and permissions
    (
        organization,
        membership,
        error_response,
    ) = get_subscription_manager(
        user=request.user,
        organization_id=organization_id,
        package_type=package_type,
    )

    if error_response is not None:
        return error_response

    # Retrieve the subscription for the requested category
    subscription = (
        OrganizationSubscription.objects
        .select_related(
            "organization",
            "package",
        )
        .filter(
            organization=organization,
            package_type=package_type,
        )
        .first()
    )

    # No subscription in this category
    if subscription is None:
        return JsonResponse(
            {
                "success": True,

                "organization_id": organization.id,

                "package_type": package_type,

                "has_subscription": False,

                "has_active_subscription": False,

                "subscription": None,

                "message": (
                    "Organization has no subscription "
                    "for this package category."
                ),
            },
            status=200,
        )

    # Existing subscription
    return JsonResponse(
        {
            "success": True,

            "organization_id": organization.id,

            "package_type": package_type,

            "has_subscription": True,

            "has_active_subscription": (
                subscription.is_active_subscription
            ),

            "subscription": serialize_subscription(
                subscription
            ),
        },
        status=200,
    )
