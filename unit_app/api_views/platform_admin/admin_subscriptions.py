
from decimal import Decimal, InvalidOperation

from django.db import transaction
from django.db.models import Count, Q, Sum
from django.shortcuts import get_object_or_404
from django.utils import timezone

from rest_framework.decorators import api_view, permission_classes
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

from unit_app.models import (
    SubscriptionPackage,
    OrganizationSubscription,
    SubscriptionPayment,
)


import logging
from datetime import timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Case, CharField, Count, Q, Sum, Value, When
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import BasePermission
from rest_framework.response import Response

from unit_app.models import (
    Organization,
    OrganizationSubscription,
    SubscriptionPackage,
    SubscriptionPayment,
)

logger = logging.getLogger(__name__)


class IsPlatformAdmin(BasePermission):
    message = "Platform administrator access required."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and user.is_active
            and (user.is_staff or user.is_superuser)
        )


class AdminPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 100


def has_field(model, name):
    return any(
        field.name == name
        for field in model._meta.concrete_fields
    )


def value(obj, name, default=None):
    return getattr(obj, name, default)


def money(obj, name):
    amount = value(obj, name)
    return str(amount) if amount is not None else "0"


def iso(obj, name):
    date = value(obj, name)
    return date.isoformat() if date else None


def get_choices(model, name):
    if not has_field(model, name):
        return []

    field = model._meta.get_field(name)

    return [
        {"value": str(key), "label": str(label)}
        for key, label in field.flatchoices
        if key not in ("", None)
    ]


def organization_data(subscription):
    organization = subscription.organization

    return {
        "id": organization.id,
        "name": organization.name,
        "email": value(organization, "email"),
        "phone_number": value(
            organization, "phone_number"
        ),
    }


def serialize_package(package):
    return {
        "id": package.pk,
        "code": value(package, "code"),
        "name": value(package, "name"),
        "description": value(package, "description"),
        "monthly_price": money(package, "monthly_price"),
        "yearly_price": money(package, "yearly_price"),
        "is_active": value(package, "is_active"),
        "trial_days": value(package, "trial_days"),
        "max_properties": value(package, "max_properties"),
        "max_units": value(package, "max_units"),
        "max_users": value(package, "max_users"),
        "max_projects": value(package, "max_projects"),
        "created_at": iso(package, "created_at"),
        "updated_at": iso(package, "updated_at"),
    }


def serialize_subscription(subscription):
    package = subscription.package

    return {
        "id": subscription.pk,
        "organization": organization_data(subscription),
        "package": (
            serialize_package(package) if package else None
        ),
        "status": subscription.status,
        "billing_cycle": value(
            subscription, "billing_cycle"
        ),
        "trial_end": iso(subscription, "trial_end"),
        "current_period_start": iso(
            subscription, "current_period_start"
        ),
        "current_period_end": iso(
            subscription, "current_period_end"
        ),
        "cancel_at_period_end": value(
            subscription, "cancel_at_period_end"
        ),
        "created_at": iso(subscription, "created_at"),
        "updated_at": iso(subscription, "updated_at"),
        "is_active_subscription": (
            subscription.is_active_subscription
            if isinstance(
                getattr(
                    type(subscription),
                    "is_active_subscription",
                    None,
                ),
                property,
            )
            else None
        ),
    }


def serialize_payment(payment):
    subscription = value(payment, "subscription")
    organization = value(payment, "organization")
    package = value(payment, "package")

    return {
        "id": payment.pk,
        "organization": (
            {
                "id": organization.pk,
                "name": organization.name,
            }
            if organization else None
        ),
        "subscription_id": (
            subscription.pk if subscription else None
        ),
        "package": (
            {
                "id": package.pk,
                "name": package.name,
            }
            if package else None
        ),
        "amount": money(payment, "amount"),
        "currency": value(payment, "currency", "KES"),
        "status": value(payment, "status"),
        "reference": (
            value(payment, "reference")
            or value(payment, "transaction_reference")
            or value(payment, "payment_reference")
        ),
        "paid_at": iso(payment, "paid_at"),
        "created_at": iso(payment, "created_at"),
    }


def subscription_queryset():
    return OrganizationSubscription.objects.select_related(
        "organization",
        "package",
    )


def payment_queryset():
    queryset = SubscriptionPayment.objects.all()

    relations = [
        name
        for name in (
            "organization",
            "subscription",
            "package",
        )
        if has_field(SubscriptionPayment, name)
    ]

    if relations:
        queryset = queryset.select_related(*relations)

    return queryset


@api_view(["GET"])
@permission_classes([IsPlatformAdmin])
def admin_subscriptions(request):
    queryset = subscription_queryset()

    search = request.query_params.get(
        "search", ""
    ).strip()
    status_filter = request.query_params.get(
        "status", ""
    ).strip()
    package_id = request.query_params.get(
        "package_id", ""
    ).strip()
    organization_id = request.query_params.get(
        "organization_id", ""
    ).strip()

    if search:
        queryset = queryset.filter(
            Q(organization__name__icontains=search)
            | Q(package__name__icontains=search)
        )

    if status_filter:
        valid = {
            item["value"]
            for item in get_choices(
                OrganizationSubscription, "status"
            )
        }

        if valid and status_filter not in valid:
            return Response(
                {"message": "Invalid subscription status."},
                status=400,
            )

        queryset = queryset.filter(status=status_filter)

    if package_id:
        if not package_id.isdigit():
            return Response(
                {"message": "Invalid package ID."},
                status=400,
            )
        queryset = queryset.filter(
            package_id=int(package_id)
        )

    if organization_id:
        if not organization_id.isdigit():
            return Response(
                {"message": "Invalid organization ID."},
                status=400,
            )
        queryset = queryset.filter(
            organization_id=int(organization_id)
        )

    queryset = queryset.order_by("-pk")

    paginator = AdminPagination()
    page = paginator.paginate_queryset(
        queryset, request
    )

    return paginator.get_paginated_response([
        serialize_subscription(item) for item in page
    ])


@api_view(["GET"])
@permission_classes([IsPlatformAdmin])
def admin_subscription_stats(request):
    subscriptions = OrganizationSubscription.objects.all()
    payments = SubscriptionPayment.objects.all()

    completed = payments.filter(status="completed")

    revenue = completed.aggregate(
        total=Sum("amount")
    )["total"] or Decimal("0")

    today = timezone.localdate()

    period_field = OrganizationSubscription._meta.get_field(
        "current_period_end"
    )

    is_datetime = period_field.get_internal_type() == (
        "DateTimeField"
    )

    expiry_lookup = (
        "current_period_end__date__gte"
        if is_datetime else "current_period_end__gte"
    )

    expiry_end_lookup = (
        "current_period_end__date__lte"
        if is_datetime else "current_period_end__lte"
    )

    from datetime import timedelta
    upcoming = subscriptions.filter(
        status__in=["active", "trial"],
        **{
            expiry_lookup: today,
            expiry_end_lookup: today + timedelta(days=30),
        }
    ).count()

    return Response({
        "total_subscriptions": subscriptions.count(),
        "active_subscriptions": subscriptions.filter(
            status="active"
        ).count(),
        "trial_subscriptions": subscriptions.filter(
            status="trial"
        ).count(),
        "past_due_subscriptions": subscriptions.filter(
            status="past_due"
        ).count(),
        "expired_subscriptions": subscriptions.filter(
            status="expired"
        ).count(),
        "cancelled_subscriptions": subscriptions.filter(
            status="cancelled"
        ).count(),
        "suspended_subscriptions": subscriptions.filter(
            status="suspended"
        ).count(),
        "expiring_within_30_days": upcoming,
        "total_packages": SubscriptionPackage.objects.count(),
        "total_payments": payments.count(),
        "completed_payments": completed.count(),
        "total_revenue": str(revenue),
        "currency": "KES",
    })


@api_view(["GET"])
@permission_classes([IsPlatformAdmin])
def admin_subscription_detail(request, subscription_id):
    subscription = get_object_or_404(
        subscription_queryset(),
        pk=subscription_id,
    )

    payments = payment_queryset()

    if has_field(SubscriptionPayment, "subscription"):
        payments = payments.filter(
            subscription_id=subscription.pk
        )
    elif has_field(SubscriptionPayment, "organization"):
        payments = payments.filter(
            organization_id=subscription.organization_id
        )
    else:
        payments = payments.none()

    payments = payments.order_by("-pk")[:30]

    return Response({
        "subscription": serialize_subscription(subscription),
        "payments": [
            serialize_payment(payment)
            for payment in payments
        ],
    })


@api_view(["GET", "POST"])
@permission_classes([IsPlatformAdmin])
def admin_subscription_packages(request):
    if request.method == "GET":
        packages = SubscriptionPackage.objects.all().order_by(
            "monthly_price", "pk"
        )

        return Response({
            "results": [
                serialize_package(item)
                for item in packages
            ],
            "count": packages.count(),
        })

    return save_package(request)


EDITABLE_PACKAGE_FIELDS = {
    "code",
    "name",
    "description",
    "monthly_price",
    "yearly_price",
    "is_active",
    "trial_days",
    "max_properties",
    "max_units",
    "max_users",
    "max_projects",
}


def save_package(request, package=None):
    creating = package is None

    if not isinstance(request.data, dict):
        return Response(
            {"message": "Expected a JSON object."},
            status=400,
        )

    data = request.data

    unknown = set(data) - EDITABLE_PACKAGE_FIELDS

    if unknown:
        return Response(
            {
                "message": (
                    "Unsupported package fields: "
                    + ", ".join(sorted(unknown))
                )
            },
            status=400,
        )

    if creating:
        package = SubscriptionPackage()

    errors = {}

    for field_name in EDITABLE_PACKAGE_FIELDS:
        if field_name not in data:
            continue

        if not has_field(SubscriptionPackage, field_name):
            errors[field_name] = (
                "This field is not supported by the model."
            )
            continue

        field = SubscriptionPackage._meta.get_field(
            field_name
        )

        raw = data[field_name]
        kind = field.get_internal_type()

        try:
            if raw is None:
                if not field.null:
                    raise ValueError("This field cannot be null.")
                parsed = None

            elif kind == "BooleanField":
                if not isinstance(raw, bool):
                    raise ValueError("Expected true or false.")
                parsed = raw

            elif kind == "DecimalField":
                if isinstance(raw, bool):
                    raise ValueError("Invalid decimal value.")
                parsed = Decimal(str(raw))
                if not parsed.is_finite():
                    raise ValueError("Invalid decimal value.")
                if parsed < 0:
                    raise ValueError("Cannot be negative.")

            elif kind in (
                "IntegerField",
                "PositiveIntegerField",
                "PositiveSmallIntegerField",
                "SmallIntegerField",
            ):
                if isinstance(raw, bool):
                    raise ValueError("Invalid integer value.")
                parsed = int(raw)
                if str(parsed) != str(raw):
                    raise ValueError("Expected an integer.")
                if parsed < 0:
                    raise ValueError("Cannot be negative.")

            elif kind in ("CharField", "TextField"):
                if not isinstance(raw, str):
                    raise ValueError("Expected text.")
                parsed = raw.strip()
                if not parsed and not field.blank:
                    raise ValueError("This field is required.")

            else:
                raise ValueError("Unsupported field type.")

            setattr(package, field_name, parsed)

        except (
            ValueError,
            TypeError,
            InvalidOperation,
        ) as exc:
            errors[field_name] = str(exc)

    if errors:
        return Response(
            {"errors": errors},
            status=400,
        )

    try:
        package.full_clean()
    except Exception as exc:
        if hasattr(exc, "message_dict"):
            return Response(
                {"errors": exc.message_dict},
                status=400,
            )
        return Response(
            {"message": str(exc)},
            status=400,
        )

    with transaction.atomic():
        package.save()

    return Response(
        {"package": serialize_package(package)},
        status=201 if creating else 200,
    )


@api_view(["PATCH"])
@permission_classes([IsPlatformAdmin])
def admin_subscription_package_detail(request, package_id):
    package = get_object_or_404(
        SubscriptionPackage,
        pk=package_id,
    )

    return save_package(request, package)


@api_view(["GET"])
@permission_classes([IsPlatformAdmin])
def admin_subscription_payments(request):
    queryset = payment_queryset()

    status_filter = request.query_params.get(
        "status", ""
    ).strip()

    search = request.query_params.get(
        "search", ""
    ).strip()

    if status_filter:
        queryset = queryset.filter(status=status_filter)

    if search:
        filters = Q()

        if has_field(SubscriptionPayment, "organization"):
            filters |= Q(
                organization__name__icontains=search
            )

        for field_name in (
            "reference",
            "transaction_reference",
            "payment_reference",
        ):
            if has_field(SubscriptionPayment, field_name):
                filters |= Q(
                    **{f"{field_name}__icontains": search}
                )

        queryset = (
            queryset.filter(filters)
            if filters.children
            else queryset.none()
        )

    queryset = queryset.order_by("-pk")

    paginator = AdminPagination()
    page = paginator.paginate_queryset(
        queryset, request
    )

    return paginator.get_paginated_response([
        serialize_payment(payment)
        for payment in page
    ])






"""UNIT platform administration. Mount the companion URLs under /api/v1/admin/."""

PACKAGE_TYPES = dict(SubscriptionPackage.PACKAGE_TYPE_CHOICES)
SUBSCRIPTION_STATUSES = dict(OrganizationSubscription.STATUS_CHOICES)
PAYMENT_STATUSES = dict(SubscriptionPayment.STATUS_CHOICES)
BILLING_CYCLES = dict(OrganizationSubscription.BILLING_CYCLE_CHOICES)

LIMIT_FIELDS = (
    "max_users", "max_properties", "max_units", "max_portfolios",
    "max_projects", "max_workforce",
)
FEATURE_FIELDS = (
    "has_maintenance", "has_kaskazi_integration", "has_owner_portal",
    "has_tenant_portal", "has_project_planning", "has_task_management",
    "has_milestones", "has_site_diary", "has_project_schedules", "has_boq",
    "has_expense_management", "has_procurement", "has_workforce_management",
    "has_risk_management", "has_stakeholder_management", "has_quality_control",
    "has_document_management", "has_project_closeout", "has_off_plan_sales",
    "has_project_reports", "has_financial_reports", "has_advanced_reports",
    "has_api_access", "has_priority_support",
)


class IsPlatformAdmin(BasePermission):
    message = "Platform administrator access required."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user and user.is_authenticated and user.is_active
            and (user.is_staff or user.is_superuser)
        )


class AdminPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 100


def paginated(request, queryset, serializer):
    paginator = AdminPagination()
    page = paginator.paginate_queryset(queryset, request)
    return paginator.get_paginated_response(serializer(page, many=True).data)


def query_choice(request, name, choices):
    value = request.query_params.get(name, "").strip()
    if value in ("", "all"):
        return None
    if value not in choices:
        raise ValidationError({name: "Invalid filter value."})
    return value


def query_id(request, name):
    value = request.query_params.get(name, "").strip()
    if not value:
        return None
    try:
        result = int(value)
        if not 0 < result <= 9223372036854775807:
            raise ValueError
        return result
    except ValueError:
        raise ValidationError({name: "Enter a valid positive ID."})


def validate_model(instance):
    try:
        instance.full_clean()
    except DjangoValidationError as exc:
        raise ValidationError(getattr(exc, "message_dict", exc.messages))


def audit(request, action, obj, reason="", **details):
    # Configure this logger for durable centralized audit logs in production.
    # Never log tokens, provider metadata, or card/payment credentials.
    logger.info(
        "unit_subscription_admin actor=%s action=%s model=%s id=%s reason=%r details=%s",
        request.user.pk, action, type(obj).__name__, obj.pk, reason, details,
    )


class AdminPlanSerializer(serializers.ModelSerializer):
    subscriber_count = serializers.SerializerMethodField()
    yearly_savings = serializers.DecimalField(
        max_digits=14, decimal_places=2, read_only=True,
    )
    yearly_discount_percentage = serializers.DecimalField(
        max_digits=16, decimal_places=2, read_only=True,
    )

    class Meta:
        model = SubscriptionPackage
        fields = (
            "id", "code", "package_type", "name", "description",
            "monthly_price", "yearly_price", "is_custom_pricing", "is_recommended",
            *LIMIT_FIELDS, *FEATURE_FIELDS, "is_active", "sort_order",
            "created_at", "updated_at", "subscriber_count",
            "yearly_savings", "yearly_discount_percentage",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def get_subscriber_count(self, obj):
        if hasattr(obj, "subscriber_count"):
            return obj.subscriber_count
        return obj.subscriptions.count()

    def validate(self, attrs):
        if self.instance:
            for key in ("code", "package_type"):
                if key in attrs and attrs[key] != getattr(self.instance, key):
                    raise ValidationError({key: "Cannot change after plan creation."})
        return attrs

    def create(self, validated_data):
        plan = SubscriptionPackage(**validated_data)
        validate_model(plan)
        plan.save()
        return plan

    def update(self, instance, validated_data):
        for field, value in validated_data.items():
            setattr(instance, field, value)
        validate_model(instance)
        instance.save()
        return instance


class OrganizationSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Organization
        fields = ("id", "name")


class PlanSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = SubscriptionPackage
        fields = (
            "id", "code", "name", "package_type", "is_active",
            "monthly_price", "yearly_price", "is_custom_pricing",
        )


class AdminSubscriptionSerializer(serializers.ModelSerializer):
    organization = OrganizationSummarySerializer(read_only=True)
    package = PlanSummarySerializer(read_only=True)
    effective_status = serializers.ReadOnlyField()
    is_active_subscription = serializers.BooleanField(read_only=True)
    expiration_date = serializers.DateTimeField(read_only=True)
    days_remaining = serializers.IntegerField(read_only=True)

    class Meta:
        model = OrganizationSubscription
        fields = (
            "id", "organization", "package", "package_type", "status",
            "effective_status", "billing_cycle", "trial_start", "trial_end",
            "current_period_start", "current_period_end", "cancelled_at",
            "auto_renew", "is_active_subscription", "expiration_date",
            "days_remaining", "created_at", "updated_at",
        )


class AdminPaymentSerializer(serializers.ModelSerializer):
    organization = OrganizationSummarySerializer(read_only=True)
    package = PlanSummarySerializer(read_only=True)
    subscription_id = serializers.IntegerField(read_only=True)
    is_verified = serializers.BooleanField(read_only=True)

    class Meta:
        model = SubscriptionPayment
        fields = (
            "id", "organization", "subscription_id", "package", "package_type",
            "amount", "currency", "billing_cycle", "payment_method",
            "payment_reference", "external_reference", "status", "period_start",
            "period_end", "paid_at", "verified_at", "is_verified",
            "failure_reason", "created_at", "updated_at",
        )


class CreateSubscriptionSerializer(serializers.Serializer):
    organization_id = serializers.IntegerField(min_value=1, max_value=9223372036854775807)
    package_id = serializers.IntegerField(min_value=1, max_value=9223372036854775807)
    billing_cycle = serializers.ChoiceField(choices=BILLING_CYCLES, default="monthly")
    trial_days = serializers.IntegerField(min_value=1, max_value=365, default=30)
    reason = serializers.CharField(min_length=3, max_length=500, trim_whitespace=True)


class SubscriptionActionSerializer(serializers.Serializer):
    action = serializers.ChoiceField(choices=[
        "change_plan", "extend_access", "grant_trial", "grant_access",
        "suspend", "resume", "cancel", "expire",
    ])
    reason = serializers.CharField(min_length=3, max_length=500, trim_whitespace=True)
    package_id = serializers.IntegerField(
        min_value=1, max_value=9223372036854775807, required=False,
    )
    days = serializers.IntegerField(min_value=1, max_value=365, required=False)
    billing_cycle = serializers.ChoiceField(choices=BILLING_CYCLES, required=False)
    resume_status = serializers.ChoiceField(choices=("trial", "active"), required=False)

    def validate(self, attrs):
        action = attrs["action"]
        allowed = {
            "change_plan": {"package_id", "billing_cycle"},
            "extend_access": {"days"},
            "grant_trial": {"days"},
            "grant_access": {"days", "billing_cycle"},
            "resume": {"resume_status"},
        }.get(action, set())
        extras = set(attrs) - allowed - {"action", "reason"}
        if extras:
            raise ValidationError({field: "Not valid for this action." for field in extras})
        if action == "change_plan" and "package_id" not in attrs:
            raise ValidationError({"package_id": "Select a package."})
        if action in {"extend_access", "grant_trial", "grant_access"} and "days" not in attrs:
            raise ValidationError({"days": "Specify the number of days."})
        if action == "resume" and "resume_status" not in attrs:
            raise ValidationError({"resume_status": "Choose the entitlement to restore."})
        return attrs


def plan_queryset():
    return SubscriptionPackage.objects.annotate(
        subscriber_count=Count("subscriptions"),
    )


def subscription_queryset():
    return OrganizationSubscription.objects.select_related("organization", "package")


def payment_queryset():
    return SubscriptionPayment.objects.select_related("organization", "package")


def with_effective_status(queryset, now):
    # Mirrors OrganizationSubscription.effective_status, including the model's
    # priority for cancelled/suspended/past_due over expired end dates.
    return queryset.annotate(
        admin_effective_status=Case(
            When(status__in=("cancelled", "suspended", "past_due"), then="status"),
            When(status="expired", then=Value("expired")),
            When(status="trial", trial_end__lte=now, then=Value("expired")),
            When(~Q(status="trial"), current_period_end__lte=now, then=Value("expired")),
            default="status",
            output_field=CharField(),
        ),
    )


def usable_access(now):
    return (
        Q(status="trial", trial_end__gt=now)
        & (Q(trial_start__isnull=True) | Q(trial_start__lte=now))
    ) | (
        Q(status="active", current_period_end__gt=now)
        & (Q(current_period_start__isnull=True) | Q(current_period_start__lte=now))
    )


@api_view(["GET"])
@permission_classes([IsPlatformAdmin])
def admin_subscription_stats(request):
    now = timezone.now()
    subscriptions = OrganizationSubscription.objects.all()
    groups = with_effective_status(subscriptions, now).values("admin_effective_status").annotate(
        total=Count("pk"),
    ).order_by()
    counts = {key: 0 for key in SUBSCRIPTION_STATUSES}
    counts.update({row["admin_effective_status"]: row["total"] for row in groups})
    # Report recorded payments, not projected recurring revenue. Never mix currencies.
    amounts = (
        SubscriptionPayment.objects.filter(status="completed")
        .values("currency").annotate(total=Sum("amount")).order_by("currency")
    )
    return Response({
        "total_subscriptions": subscriptions.count(),
        "usable_subscriptions": subscriptions.filter(usable_access(now)).count(),
        "status_counts": counts,
        "total_plans": SubscriptionPackage.objects.count(),
        "active_plans": SubscriptionPackage.objects.filter(is_active=True).count(),
        "completed_payments": SubscriptionPayment.objects.filter(status="completed").count(),
        "pending_payments": SubscriptionPayment.objects.filter(status="pending").count(),
        "completed_amounts": [
            {"currency": row["currency"], "amount": str(row["total"] or Decimal("0"))}
            for row in amounts
        ],
    })


@api_view(["GET", "POST"])
@permission_classes([IsPlatformAdmin])
def admin_plans(request):
    if request.method == "POST":
        serializer = AdminPlanSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            with transaction.atomic():
                plan = serializer.save()
                transaction.on_commit(lambda: audit(request, "create_plan", plan))
        except IntegrityError:
            raise ValidationError({"code": "A plan with this code may already exist."})
        return Response(AdminPlanSerializer(plan).data, status=status.HTTP_201_CREATED)

    qs = plan_queryset()
    search = request.query_params.get("search", "").strip()
    package_type = query_choice(request, "package_type", PACKAGE_TYPES)
    active = query_choice(request, "active", ("true", "false"))
    if search:
        qs = qs.filter(Q(name__icontains=search) | Q(code__icontains=search))
    if package_type:
        qs = qs.filter(package_type=package_type)
    if active:
        qs = qs.filter(is_active=(active == "true"))
    return paginated(request, qs.order_by("package_type", "sort_order", "monthly_price", "id"), AdminPlanSerializer)


@api_view(["GET", "PATCH"])
@permission_classes([IsPlatformAdmin])
def admin_plan_detail(request, plan_id):
    if request.method == "GET":
        return Response(AdminPlanSerializer(get_object_or_404(plan_queryset(), pk=plan_id)).data)

    with transaction.atomic():
        plan = get_object_or_404(SubscriptionPackage.objects.select_for_update(), pk=plan_id)
        serializer = AdminPlanSerializer(plan, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        plan = serializer.save()
        changed_fields = sorted(serializer.validated_data)
        transaction.on_commit(lambda: audit(request, "update_plan", plan, fields=changed_fields))
    return Response(AdminPlanSerializer(plan).data)


@api_view(["GET"])
@permission_classes([IsPlatformAdmin])
def admin_subscription_organizations(request):
    search = request.query_params.get("search", "").strip()
    qs = Organization.objects.all()
    if search:
        qs = qs.filter(name__icontains=search)
    return paginated(request, qs.order_by("name", "id"), OrganizationSummarySerializer)


@api_view(["GET", "POST"])
@permission_classes([IsPlatformAdmin])
def admin_subscriptions(request):
    if request.method == "POST":
        serializer = CreateSubscriptionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        now = timezone.now()
        try:
            with transaction.atomic():
                plan = get_object_or_404(SubscriptionPackage.objects.select_for_update(), pk=data["package_id"], is_active=True)
                org = get_object_or_404(Organization.objects.select_for_update(), pk=data["organization_id"])
                if OrganizationSubscription.objects.filter(organization=org, package_type=plan.package_type).exists():
                    raise ValidationError({"organization_id": "This organization already has a subscription in this category. Manage the existing record instead."})
                sub = OrganizationSubscription(
                    organization=org, package=plan, package_type=plan.package_type,
                    status="trial", billing_cycle=data["billing_cycle"],
                    trial_start=now, trial_end=now + timedelta(days=data["trial_days"]),
                    auto_renew=False,
                )
                validate_model(sub)
                sub.save()
                transaction.on_commit(lambda: audit(request, "create_trial", sub, data["reason"], days=data["trial_days"]))
        except IntegrityError:
            raise ValidationError({"organization_id": "A subscription already exists for this category."})
        return Response(AdminSubscriptionSerializer(sub).data, status=status.HTTP_201_CREATED)

    qs = with_effective_status(subscription_queryset(), timezone.now())
    search = request.query_params.get("search", "").strip()
    package_type = query_choice(request, "package_type", PACKAGE_TYPES)
    selected_status = query_choice(request, "status", SUBSCRIPTION_STATUSES)
    cycle = query_choice(request, "billing_cycle", BILLING_CYCLES)
    plan_id = query_id(request, "package_id")
    org_id = query_id(request, "organization_id")
    if search:
        qs = qs.filter(Q(organization__name__icontains=search) | Q(package__name__icontains=search) | Q(package__code__icontains=search))
    if package_type:
        qs = qs.filter(package_type=package_type)
    if selected_status:
        qs = qs.filter(admin_effective_status=selected_status)
    if cycle:
        qs = qs.filter(billing_cycle=cycle)
    if plan_id:
        qs = qs.filter(package_id=plan_id)
    if org_id:
        qs = qs.filter(organization_id=org_id)
    return paginated(request, qs.order_by("-created_at", "-id"), AdminSubscriptionSerializer)


@api_view(["GET"])
@permission_classes([IsPlatformAdmin])
def admin_subscription_detail(request, subscription_id):
    sub = get_object_or_404(subscription_queryset(), pk=subscription_id)
    payments = payment_queryset().filter(subscription_id=sub.pk).order_by("-created_at", "-id")[:10]
    return Response({
        "subscription": AdminSubscriptionSerializer(sub).data,
        "recent_payments": AdminPaymentSerializer(payments, many=True).data,
    })


def block_pending_payments(sub):
    if sub.payments.filter(status="pending").exists():
        raise ValidationError({"action": "Resolve pending subscription payments before changing plan or granting access."})


@api_view(["POST"])
@permission_classes([IsPlatformAdmin])
def admin_subscription_action(request, subscription_id):
    serializer = SubscriptionActionSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    data = serializer.validated_data
    action = data["action"]
    now = timezone.now()

    with transaction.atomic():
        # Lock only the subscription record, not organization/package joins.
        sub = get_object_or_404(OrganizationSubscription.objects.select_for_update(), pk=subscription_id)
        before = {
            "status": sub.status, "package_id": sub.package_id,
            "trial_end": str(sub.trial_end), "current_period_end": str(sub.current_period_end),
        }
        if action in {"change_plan", "extend_access", "grant_trial", "grant_access"}:
            block_pending_payments(sub)

        if action == "change_plan":
            plan = get_object_or_404(SubscriptionPackage.objects.select_for_update(), pk=data["package_id"], is_active=True)
            if plan.package_type != sub.package_type:
                raise ValidationError({"package_id": "Choose a plan in the same category."})
            sub.package = plan
            sub.billing_cycle = data.get("billing_cycle", sub.billing_cycle)
            # No billing or proration. Preserve existing entitlement dates.
            sub.auto_renew = False
        elif action == "extend_access":
            if not sub.is_active_subscription:
                raise ValidationError({"action": "Only a currently usable trial or active subscription can be extended. Use Grant access otherwise."})
            if sub.status == "trial":
                sub.trial_end += timedelta(days=data["days"])
            else:
                sub.current_period_end += timedelta(days=data["days"])
        elif action == "grant_trial":
            if sub.is_active_subscription:
                raise ValidationError({"action": "Existing usable access must not be replaced by a trial. Use Extend access instead."})
            if not sub.package.is_active:
                raise ValidationError({"action": "Choose an active package before granting access."})
            sub.status = "trial"
            sub.trial_start = now
            sub.trial_end = now + timedelta(days=data["days"])
            sub.current_period_start = None
            sub.current_period_end = None
            sub.cancelled_at = None
            sub.auto_renew = False
        elif action == "grant_access":
            if sub.is_active_subscription:
                raise ValidationError({"action": "Use Extend access for an existing usable subscription."})
            if not sub.package.is_active:
                raise ValidationError({"action": "Choose an active package before granting access."})
            sub.status = "active"
            sub.current_period_start = now
            sub.current_period_end = now + timedelta(days=data["days"])
            sub.billing_cycle = data.get("billing_cycle", sub.billing_cycle)
            sub.cancelled_at = None
            sub.auto_renew = False
            # An administrative complimentary entitlement; not a payment.
        elif action == "suspend":
            if sub.status not in {"active", "trial", "past_due"}:
                raise ValidationError({"action": "Only active, trial or past-due subscriptions can be suspended."})
            sub.status = "suspended"
            sub.auto_renew = False
        elif action == "resume":
            if sub.status != "suspended":
                raise ValidationError({"action": "Only suspended subscriptions can be resumed."})
            # The model does not retain pre-suspension status. Require an explicit
            # administrator decision and validate the selected existing period.
            target = data["resume_status"]
            start, end = (
                (sub.trial_start, sub.trial_end) if target == "trial"
                else (sub.current_period_start, sub.current_period_end)
            )
            if not end or end <= now or (start and start > now):
                raise ValidationError({"resume_status": "No usable period remains for this status. Grant access explicitly."})
            sub.status = target
            sub.cancelled_at = None
        elif action == "cancel":
            sub.status = "cancelled"
            sub.cancelled_at = sub.cancelled_at or now
            sub.auto_renew = False
        elif action == "expire":
            sub.status = "expired"
            sub.auto_renew = False

        validate_model(sub)
        sub.save()
        after = {
            "status": sub.status, "package_id": sub.package_id,
            "trial_end": str(sub.trial_end), "current_period_end": str(sub.current_period_end),
        }
        transaction.on_commit(lambda: audit(request, action, sub, data["reason"], before=before, after=after))

    return Response(AdminSubscriptionSerializer(sub).data)


@api_view(["GET"])
@permission_classes([IsPlatformAdmin])
def admin_subscription_payments(request):
    qs = payment_queryset()
    selected_status = query_choice(request, "status", PAYMENT_STATUSES)
    package_type = query_choice(request, "package_type", PACKAGE_TYPES)
    method = query_choice(request, "payment_method", dict(SubscriptionPayment.PAYMENT_METHOD_CHOICES))
    search = request.query_params.get("search", "").strip()
    org_id = query_id(request, "organization_id")
    sub_id = query_id(request, "subscription_id")
    if selected_status:
        qs = qs.filter(status=selected_status)
    if package_type:
        qs = qs.filter(package_type=package_type)
    if method:
        qs = qs.filter(payment_method=method)
    if search:
        qs = qs.filter(Q(organization__name__icontains=search) | Q(payment_reference__icontains=search) | Q(external_reference__icontains=search))
    if org_id:
        qs = qs.filter(organization_id=org_id)
    if sub_id:
        qs = qs.filter(subscription_id=sub_id)
    return paginated(request, qs.order_by("-created_at", "-id"), AdminPaymentSerializer)


@api_view(["GET"])
@permission_classes([IsPlatformAdmin])
def admin_subscription_payment_detail(request, payment_id):
    payment = get_object_or_404(payment_queryset(), pk=payment_id)
    return Response(AdminPaymentSerializer(payment).data)
