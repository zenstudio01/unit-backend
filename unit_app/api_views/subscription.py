import hashlib
import hmac
import json
import logging
import uuid
from calendar import monthrange
from decimal import Decimal
from urllib.parse import quote

import requests
from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.shortcuts import render
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes, authentication_classes
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework.response import Response
from unit_app.models import (Organization, OrganizationMembership, SubscriptionPackage,
                             OrganizationSubscription, SubscriptionPayment)

logger = logging.getLogger(__name__)
TYPES = {'property_management', 'project_management'}
CYCLES = {'monthly', 'yearly'}
BASE = 'https://api.paystack.co/transaction'

class PaymentError(Exception):
    def __init__(self, message, status=400):
        super().__init__(message)
        self.status = status


def fail(message, status=400):
    return Response({'success': False, 'message': str(message)}, status=status)


def category(value):
    if value not in TYPES:
        raise PaymentError('Invalid package type.')
    return value


def positive_id(value):
    try:
        if isinstance(value, bool) or not str(value).isdigit() or int(value) < 1:
            raise ValueError
        return int(value)
    except (ValueError, TypeError):
        raise PaymentError('A valid organization or package ID is required.')


def membership(user, organization_id):
    member = OrganizationMembership.objects.select_related('organization', 'primary_role').filter(
        user=user, organization_id=organization_id, is_active=True).first()
    if not member:
        raise PaymentError('You do not have access to this organization.', 403)
    return member


def require_manager(member, package_type):
    allowed = {'organization_owner', 'organization_admin',
               'project_manager' if package_type == 'project_management' else 'property_manager'}
    roles = set(member.roles.filter(organization_id=member.organization_id).values_list('name', flat=True))
    if member.primary_role and member.primary_role.organization_id == member.organization_id:
        roles.add(member.primary_role.name)
    if not roles.intersection(allowed):
        raise PaymentError('You cannot manage this subscription.', 403)


def iso(value):
    return value.isoformat() if value else None


def serialize_package(package):
    return {
        "id": package.id,
        "code": package.code,
        "name": package.name,
        "description": package.description,
        "package_type": package.package_type,

        # Pricing
        "monthly_price": str(package.monthly_price),
        "yearly_price": str(package.yearly_price),
        "yearly_savings": str(package.yearly_savings),
        "yearly_discount_percentage": str(
            package.yearly_discount_percentage
        ),

        "is_custom_pricing": package.is_custom_pricing,
        "is_recommended": package.is_recommended,

        # Shared limits
        "max_users": package.max_users,

        # Property management limits
        "max_properties": package.max_properties,
        "max_units": package.max_units,
        "max_portfolios": package.max_portfolios,

        # Project management limits
        "max_projects": package.max_projects,
        "max_workforce": package.max_workforce,

        # Property management features
        "has_maintenance": package.has_maintenance,
        "has_kaskazi_integration": package.has_kaskazi_integration,
        "has_owner_portal": package.has_owner_portal,
        "has_tenant_portal": package.has_tenant_portal,

        # Project management features
        "has_project_planning": package.has_project_planning,
        "has_task_management": package.has_task_management,
        "has_milestones": package.has_milestones,
        "has_site_diary": package.has_site_diary,
        "has_project_schedules": package.has_project_schedules,
        "has_boq": package.has_boq,
        "has_expense_management": package.has_expense_management,
        "has_procurement": package.has_procurement,
        "has_workforce_management": package.has_workforce_management,
        "has_risk_management": package.has_risk_management,
        "has_stakeholder_management": package.has_stakeholder_management,
        "has_quality_control": package.has_quality_control,
        "has_document_management": package.has_document_management,
        "has_project_closeout": package.has_project_closeout,
        "has_off_plan_sales": package.has_off_plan_sales,
        "has_project_reports": package.has_project_reports,

        # Shared features
        "has_financial_reports": package.has_financial_reports,
        "has_advanced_reports": package.has_advanced_reports,
        "has_api_access": package.has_api_access,
        "has_priority_support": package.has_priority_support,

        # Configuration
        "is_active": package.is_active,
        "sort_order": package.sort_order,
    }


def serialize_subscription(subscription):

    if subscription is None:
        return None

    def format_datetime(value):
        return value.isoformat() if value else None

    def format_date(value):
        return value.strftime("%d %b %Y") if value else None

    return {
        "id": subscription.id,

        "organization_id": subscription.organization_id,

        "package_type": subscription.package_type,

        "package": serialize_package(
            subscription.package
        ),

        "status": subscription.effective_status,

        "billing_cycle": subscription.billing_cycle,

        "is_active": subscription.is_active_subscription,

        "is_expired": subscription.is_expired,

        "days_remaining": subscription.days_remaining,

        "trial_start": format_datetime(
            subscription.trial_start
        ),

        "trial_end": format_datetime(
            subscription.trial_end
        ),

        "trial_end_display": format_date(
            subscription.trial_end
        ),

        "current_period_start": format_datetime(
            subscription.current_period_start
        ),

        "current_period_end": format_datetime(
            subscription.current_period_end
        ),

        "current_period_end_display": format_date(
            subscription.current_period_end
        ),

        "auto_renew": subscription.auto_renew,
    }


def paystack_headers():
    key = os.environ.get("PAYSTACK_SECRET_KEY")
    if not key:
        raise PaymentError('Paystack is not configured.', 503)
    return {'Authorization': f'Bearer {key}', 'Content-Type': 'application/json'}


def gateway(method, url, **kwargs):
    try:
        response = requests.request(method, url, headers=paystack_headers(), timeout=30, **kwargs)
        result = response.json()
    except (requests.RequestException, ValueError):
        raise PaymentError('Unable to confirm Paystack response. Please retry.', 502)
    if not isinstance(result, dict) or not response.ok or result.get('status') is not True or not isinstance(result.get('data'), dict):
        raise PaymentError('Paystack could not process the request.', 502)
    return result['data']


def period_end(start, cycle):
    months = 1 if cycle == 'monthly' else 12
    year, month = divmod(start.year * 12 + start.month - 1 + months, 12)
    month += 1
    return start.replace(year=year, month=month, day=min(start.day, monthrange(year, month)[1]))


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_packages(request):

    package_type = request.query_params.get(
        "package_type",
        "property_management",
    )

    valid_package_types = [
        "property_management",
        "project_management",
    ]

    if package_type not in valid_package_types:
        return Response(
            {
                "success": False,
                "message": "Invalid package type.",
            },
            status=400,
        )

    packages = SubscriptionPackage.objects.filter(
        package_type=package_type,
        is_active=True,
    ).order_by(
        "sort_order",
        "monthly_price",
    )

    packages_data = [
        serialize_package(package)
        for package in packages
    ]

    return Response(
        {
            "success": True,
            "package_type": package_type,
            "count": len(packages_data),
            "packages": packages_data,
        },
        status=200,
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def get_company_subscription(request):

    organization_id = request.query_params.get(
        "organization_id"
    )

    package_type = request.query_params.get(
        "package_type",
        "property_management",
    )

    if not organization_id:
        return Response(
            {
                "success": False,
                "message": "Organization ID is required.",
            },
            status=400,
        )

    try:
        organization_id = int(organization_id)

        if organization_id <= 0:
            raise ValueError

    except (TypeError, ValueError):
        return Response(
            {
                "success": False,
                "message": "Invalid organization ID.",
            },
            status=400,
        )

    if package_type not in [
        "property_management",
        "project_management",
    ]:
        return Response(
            {
                "success": False,
                "message": "Invalid package type.",
            },
            status=400,
        )

    # Verify organization membership
    membership = OrganizationMembership.objects.filter(
        organization_id=organization_id,
        user=request.user,
        is_active=True,
    ).first()

    if not membership:
        return Response(
            {
                "success": False,
                "message": "You do not have access to this organization.",
            },
            status=403,
        )

    subscription = (
        OrganizationSubscription.objects
        .select_related("package", "organization")
        .filter(
            organization_id=organization_id,
            package_type=package_type,
        )
        .first()
    )

    return Response(
        {
            "success": True,
            "package_type": package_type,
            "has_subscription": subscription is not None,
            "subscription": serialize_subscription(
                subscription
            ),
        },
        status=200,
    )


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def property_manager_subscribe_plan(request):
    try:
        org_id = positive_id(request.data.get('organization_id'))
        package_id = positive_id(request.data.get('package_id'))
        kind = category(request.data.get('package_type', 'property_management'))
        cycle = request.data.get('billing_cycle', 'monthly')
        if cycle not in CYCLES:
            raise PaymentError('Invalid billing cycle.')
        member = membership(request.user, org_id)
        require_manager(member, kind)
        email = str(request.data.get('email') or request.user.email or '').strip()
        try:
            validate_email(email)
        except ValidationError:
            raise PaymentError('A valid payment email is required.')
        paystack_headers()
        callback = os.environ.get("PAYSTACK_SUBSCRIPTION_CALLBACK_URL")
        if not callback.startswith('https://'):
            raise PaymentError('HTTPS payment callback is not configured.', 503)
        with transaction.atomic():
            Organization.objects.select_for_update().get(pk=org_id)
            package = SubscriptionPackage.objects.filter(pk=package_id, package_type=kind, is_active=True).first()
            if not package:
                raise PaymentError('Package not found.', 404)
            if package.is_custom_pricing or package.code in {'enterprise', 'project_enterprise'}:
                raise PaymentError('Contact sales for custom pricing.')
            amount = package.get_price(cycle)
            if amount <= Decimal('0'):
                raise PaymentError('Invalid package price.')
            sub, _ = OrganizationSubscription.objects.get_or_create(organization_id=org_id, package_type=kind,
                defaults={'package': package, 'status': 'expired', 'billing_cycle': cycle, 'auto_renew': False})
            if sub.status == 'suspended':
                raise PaymentError('Contact support about your suspended subscription.', 403)
            reference = f'SUB-{org_id}-{uuid.uuid4().hex}'
            metadata = {'payment_type': 'organization_subscription', 'organization_id': org_id,
                        'package_id': package.id, 'package_type': kind, 'billing_cycle': cycle,
                        'user_id': request.user.id}
            payment = SubscriptionPayment.objects.create(organization_id=org_id, subscription=sub,
                package=package, package_type=kind, amount=amount, currency='KES', billing_cycle=cycle,
                payment_method='paystack', payment_reference=reference, status='pending',
                package_snapshot=serialize_package(package), metadata=metadata)
        data = gateway('POST', f'{BASE}/initialize', json={'email': email, 'amount': int(amount * 100),
            'currency': 'KES', 'reference': reference, 'callback_url': callback, 'metadata': metadata})
        if data.get('reference') != reference or not str(data.get('authorization_url', '')).startswith('https://checkout.paystack.com/'):
            raise PaymentError('Invalid checkout response.', 502)
        return Response({'success': True, 'reference': reference, 'authorization_url': data['authorization_url'],
                         'access_code': data.get('access_code'), 'payment': {'id': payment.id,
                         'amount': str(amount), 'currency': 'KES', 'status': 'pending', 'package_type': kind}}, status=201)
    except PaymentError as exc:
        return fail(exc, exc.status)


def get_payment(reference):
    payment = SubscriptionPayment.objects.filter(payment_reference=reference, payment_method='paystack').first()
    if not payment:
        raise PaymentError('Payment not found.', 404)
    return payment


def verify_and_activate(reference):
    payment = get_payment(reference)
    if payment.status == 'completed':
        return payment.subscription
    if payment.status == 'refunded':
        raise PaymentError('Payment has been refunded.')
    data = gateway('GET', f'{BASE}/verify/{quote(reference, safe="")}')
    if data.get('status') != 'success':
        raise PaymentError('Payment is not confirmed yet.', 409)
    with transaction.atomic():
        Organization.objects.select_for_update().get(pk=payment.organization_id)
        payment = SubscriptionPayment.objects.select_for_update().get(pk=payment.pk)
        sub = OrganizationSubscription.objects.select_for_update().get(pk=payment.subscription_id)
        if payment.status == 'completed':
            return sub
        if payment.status == 'refunded':
            raise PaymentError('Payment has been refunded.')
        meta = data.get('metadata')
        if isinstance(meta, str):
            try:
                meta = json.loads(meta)
            except ValueError:
                meta = None
        expected = {'payment_type': 'organization_subscription', 'organization_id': payment.organization_id,
                    'package_id': payment.package_id, 'package_type': payment.package_type,
                    'billing_cycle': payment.billing_cycle}
        if (data.get('reference') != reference or data.get('amount') != int(payment.amount * 100)
                or data.get('currency') != payment.currency or not isinstance(meta, dict)
                or any(str(meta.get(k)) != str(v) for k, v in expected.items())
                or sub.organization_id != payment.organization_id or sub.package_type != payment.package_type
                or payment.package.package_type != payment.package_type):
            raise PaymentError('Payment details do not match the subscription.')
        if sub.status == 'suspended':
            raise PaymentError('Payment requires support review.', 409)
        now = timezone.now()
        start = now
        if sub.status == 'active' and sub.current_period_end and sub.current_period_end > now and sub.package_id == payment.package_id and sub.billing_cycle == payment.billing_cycle:
            start = sub.current_period_end
        end = period_end(start, payment.billing_cycle)
        # Preserve the original start on an early renewal, so access remains continuous.
        sub.current_period_start = (sub.current_period_start or now) if start > now else now
        sub.current_period_end = end
        sub.package = payment.package
        sub.billing_cycle = payment.billing_cycle
        sub.status = 'active'
        sub.cancelled_at = None
        sub.auto_renew = False
        sub.full_clean()
        sub.save()
        payment.status = 'completed'
        payment.period_start = start
        payment.period_end = end
        payment.paid_at = now
        payment.verified_at = now
        payment.external_reference = str(data.get('id') or reference)
        payment.metadata = {**payment.metadata, 'channel': data.get('channel'), 'gateway_response': data.get('gateway_response')}
        payment.failure_reason = ''
        payment.full_clean()
        payment.save()
        return sub


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def property_manager_verify_subscription(request, reference):
    try:
        payment = get_payment(reference)
        membership(request.user, payment.organization_id)
        sub = verify_and_activate(reference)
        return Response({'success': True, 'payment_status': 'completed', 'subscription': serialize_subscription(sub)})
    except PaymentError as exc:
        return fail(exc, exc.status)


@api_view(['GET'])
@authentication_classes([])
@permission_classes([AllowAny])
def property_manager_subscription_callback(request):
    reference = request.query_params.get('reference', '')
    try:
        verify_and_activate(reference)
        # Do not expose organization or billing details on a public callback.
        return render(request, 'subscription/payment_success.html', {'reference': reference, 'message': 'Payment confirmed. Return to UNIT.'})
    except PaymentError as exc:
        return render(request, 'subscription/payment_failed.html', {'message': 'Payment could not be confirmed. Return to UNIT and retry verification.'}, status=exc.status)


@api_view(['POST'])
@authentication_classes([])
@permission_classes([AllowAny])
def subscription_paystack_webhook(request):
    key = os.environ.get("PAYSTACK_SECRET_KEY")
    if not key:
        return fail('Paystack is not configured.', 503)
    raw = request.body
    signature = request.headers.get('x-paystack-signature', '')
    expected = hmac.new(key.encode(), raw, hashlib.sha512).hexdigest()
    if not hmac.compare_digest(signature, expected):
        return fail('Invalid signature.', 401)
    try:
        event = json.loads(raw)
        if not isinstance(event, dict):
            raise ValueError
    except ValueError:
        return fail('Invalid event.')
    if event.get('event') != 'charge.success':
        return Response({'success': True})
    data = event.get('data') or {}
    if not isinstance(data, dict):
        return fail('Invalid event data.')
    reference = data.get('reference')
    if not reference or not SubscriptionPayment.objects.filter(payment_reference=reference, payment_method='paystack').exists():
        return Response({'success': True, 'ignored': True})
    try:
        verify_and_activate(reference)
        return Response({'success': True})
    except PaymentError as exc:
        logger.warning('Subscription webhook verification failed: %s', exc)
        return fail('Payment requires verification.', 503)