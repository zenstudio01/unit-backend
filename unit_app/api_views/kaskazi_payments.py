"""UNIT payment endpoints. Install alongside the existing kaskazi.py API module."""
from decimal import Decimal, InvalidOperation
from urllib.parse import urlparse
from django.db import transaction, IntegrityError
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from unit_app.models import (KaskaziMaintenanceBooking, KaskaziPaymentRequest,
    KaskaziJobPayment, KaskaziMaintenanceExpense)
from unit_app.services.kaskazi_service import KaskaziService, KaskaziServiceError
from .kaskazi_integration import payment_roles

READ_ROLES = {'organization_owner', 'property_manager', 'accountant'}
ACTIVE = ['initiated', 'pending', 'completed']

class PaymentError(Exception):
    def __init__(self, message, status=409):
        super().__init__(message)
        self.status = status

def error(exc):
    return Response({'success': False, 'message': str(exc)}, status=getattr(exc, 'status', getattr(exc, 'status_code', 409)))

def serialize(p):
    return {'id': p.pk, 'reference': str(p.reference), 'payment_request_id': p.payment_request_id,
        'external_payment_id': p.external_payment_id, 'amount': str(p.amount), 'currency': p.currency,
        'status': p.status, 'paid_at': p.paid_at, 'verified_at': p.verified_at,
        'provider_reference': p.metadata.get('provider_reference'),
        'authorization_url': p.metadata.get('authorization_url') if p.status == 'pending' else None}

def locked(payment_id):
    seed = KaskaziJobPayment.objects.select_related('payment_request').get(pk=payment_id)
    b = KaskaziMaintenanceBooking.objects.select_for_update().get(pk=seed.payment_request.booking_id)
    r = KaskaziPaymentRequest.objects.select_for_update().get(pk=seed.payment_request_id)
    p = KaskaziJobPayment.objects.select_for_update().get(pk=payment_id)
    return b, r, p

def check_remote(data, b, r, p):
    if not isinstance(data, dict):
        raise PaymentError('Invalid Kaskazi payment response.', 502)
    try:
        amount = Decimal(str(data.get('amount')))
    except (InvalidOperation, ValueError, TypeError):
        raise PaymentError('Invalid remote amount.', 502)
    if (not amount.is_finite() or amount != p.amount or p.amount != r.amount
        or data.get('currency') != p.currency or p.currency != r.currency
        or str(data.get('organization_id')) != str(b.organization_id)
        or str(data.get('payment_request_id')) != str(r.pk)
        or str(data.get('pricing_reference')) != str(r.external_pricing_reference)
        or not data.get('reference') or not data.get('id')):
        raise PaymentError('Remote payment does not match approval.')
    if p.external_payment_id and str(p.external_payment_id) != str(data['id']):
        raise PaymentError('Remote payment ID changed.')
    if p.metadata.get('provider_reference') and p.metadata['provider_reference'] != data['reference']:
        raise PaymentError('Remote payment reference changed.')

@transaction.atomic
def synchronize(payment_id, data):
    b, r, p = locked(payment_id)
    check_remote(data, b, r, p)
    if p.status == 'completed':
        return p
    if r.status != 'approved' or not r.matches_booking_price:
        raise PaymentError('Approval changed; manual reconciliation required.')
    if b.status not in ('accepted', 'assigned'):
        raise PaymentError('Booking changed; manual reconciliation required.')
    meta = dict(p.metadata or {})
    meta['provider_reference'] = data['reference']
    p.external_payment_id = str(data['id'])
    remote_status = data.get('status')
    if remote_status == 'success' and data.get('is_paid') is True:
        paid = parse_datetime(str(data.get('paid_at') or ''))
        verified = parse_datetime(str(data.get('verified_at') or ''))
        if not paid or not verified or timezone.is_naive(paid) or timezone.is_naive(verified) or not data.get('provider_transaction_id'):
            raise PaymentError('Missing verified transaction evidence.', 502)
        if b.successful_payment and b.successful_payment.pk != p.pk:
            raise PaymentError('Another successful payment exists.')
        meta['provider_transaction_id'] = str(data['provider_transaction_id'])
        p.status = 'completed'
        p.paid_at = paid
        p.verified_at = verified
        b.payment_status = 'paid'
        KaskaziMaintenanceExpense.objects.get_or_create(payment=p, defaults={
            'amount': p.amount, 'currency': p.currency,
            'description': f'Kaskazi maintenance booking {b.pk}',
            'expense_date': timezone.localtime(paid).date()})
    elif remote_status in ('initializing', 'pending', 'unknown', 'failed'):
        # Failed is not retryable until Kaskazi exposes a safe terminal-failure contract.
        p.status = 'pending'
        b.payment_status = 'payment_pending'
        url = data.get('authorization_url')
        if remote_status == 'pending' and isinstance(url, str):
            parsed = urlparse(url)
            if parsed.scheme == 'https' and parsed.hostname == 'checkout.paystack.com' and not parsed.username and not parsed.password:
                meta['authorization_url'] = url
        else:
            meta.pop('authorization_url', None)
    else:
        raise PaymentError('Unrecognized remote payment status.', 502)
    p.metadata = meta
    p.save()
    b.save(update_fields=['payment_status', 'updated_at'])
    return p

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def initialize_kaskazi_payment(request, request_id):
    try:
        with transaction.atomic():
            seed = KaskaziPaymentRequest.objects.filter(pk=request_id).first()
            if not seed:
                raise PaymentError('Payment request not found.', 404)
            b = KaskaziMaintenanceBooking.objects.select_for_update().get(pk=seed.booking_id)
            r = KaskaziPaymentRequest.objects.select_for_update().get(pk=request_id)
            if 'organization_owner' not in payment_roles(request.user, b.organization_id):
                raise PaymentError('Payment request not found.', 404)
            if r.status != 'approved' or not r.matches_booking_price or r.requested_by_id == r.reviewed_by_id or not r.reviewed_by_id:
                raise PaymentError('Independent approval of the locked price is required.')
            p = r.payments.filter(status__in=ACTIVE).first()
            if p and p.status == 'completed':
                return Response({'success': True, 'payment': serialize(p)})
            if b.status not in ('accepted', 'assigned') or b.successful_payment:
                raise PaymentError('Booking is not payable.')
            email = request.user.email
            try:
                validate_email(email)
            except ValidationError:
                raise PaymentError('A valid owner email is required.', 400)
            if not p:
                if not b.can_make_payment:
                    raise PaymentError('Booking is not payable.')
                p = KaskaziJobPayment.objects.create(payment_request=r, initiated_by=request.user,
                    amount=r.amount, currency=r.currency, payment_method='mpesa', status='initiated', metadata={})
            b.payment_status = 'payment_pending'
            b.save(update_fields=['payment_status', 'updated_at'])
            payload = {'payment_request_id': str(r.pk), 'organization_id': str(b.organization_id),
                'pricing_reference': str(r.external_pricing_reference), 'amount': str(r.amount),
                'currency': r.currency, 'email': email}
        result = KaskaziService().initialize_payment(b.external_booking_id, payload)
        p = synchronize(p.pk, result.get('payment'))
        return Response({'success': True, 'payment': serialize(p)}, status=200 if p.status == 'completed' or p.metadata.get('authorization_url') else 202)
    except (PaymentError, KaskaziServiceError) as exc:
        return error(exc)
    except IntegrityError:
        return error(PaymentError('Concurrent payment update; retry the same request.'))

@api_view(['POST'])
@permission_classes([IsAuthenticated])
def verify_kaskazi_payment(request, payment_id):
    p = KaskaziJobPayment.objects.select_related('payment_request__booking').filter(pk=payment_id).first()
    if not p or not READ_ROLES.intersection(payment_roles(request.user, p.payment_request.booking.organization_id)):
        return error(PaymentError('Payment not found.', 404))
    b, r = p.payment_request.booking, p.payment_request
    try:
        if p.status != 'completed':
            service = KaskaziService()
            ref = p.metadata.get('provider_reference')
            if not ref:
                history = service.get_payments(b.external_booking_id)
                matches = [x for x in history.get('payments', []) if str(x.get('payment_request_id')) == str(r.pk) and x.get('status') in ('initializing','pending','unknown','success')]
                if len(matches) != 1:
                    raise PaymentError('Payment reference not yet reconciled. Owner may retry initialization.')
                check_remote(matches[0], b, r, p)
                ref = matches[0]['reference']
            result = service.verify_payment(b.external_booking_id, ref)
            p = synchronize(p.pk, result.get('payment'))
        return Response({'success': True, 'verified': p.status == 'completed', 'payment': serialize(p)})
    except (PaymentError, KaskaziServiceError) as exc:
        return error(exc)
    except IntegrityError:
        return error(PaymentError('Concurrent payment update; retry verification.'))

def scope(request):
    try:
        org = int(request.query_params.get('organization_id', ''))
        page = int(request.query_params.get('page', '1'))
        if org <= 0 or not 1 <= page <= 100000:
            raise ValueError()
    except (TypeError, ValueError):
        raise PaymentError('Valid organization_id and page required.', 400)
    if not READ_ROLES.intersection(payment_roles(request.user, org)):
        raise PaymentError('Access denied.', 403)
    return org, page

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def kaskazi_payment_history(request):
    try:
        org, page = scope(request)
        qs = KaskaziJobPayment.objects.filter(payment_request__booking__organization_id=org).order_by('-created_at', '-pk')
        return Response({'success': True, 'count': qs.count(), 'page': page, 'payments': [serialize(p) for p in qs[(page-1)*50:page*50]]})
    except PaymentError as exc:
        return error(exc)

@api_view(['GET'])
@permission_classes([IsAuthenticated])
def kaskazi_maintenance_expenses(request):
    try:
        org, page = scope(request)
        qs = KaskaziMaintenanceExpense.objects.filter(payment__payment_request__booking__organization_id=org).select_related('payment__payment_request__booking').order_by('-expense_date', '-pk')
        return Response({'success': True, 'count': qs.count(), 'page': page, 'expenses': [
            {'id': e.pk, 'payment_id': e.payment_id, 'booking_id': e.payment.payment_request.booking_id,
             'amount': str(e.amount), 'currency': e.currency, 'description': e.description,
             'expense_date': e.expense_date, 'refunded_amount': str(e.refunded_amount),
             'net_amount': str(e.amount-e.refunded_amount)} for e in qs[(page-1)*50:page*50]]})
    except PaymentError as exc:
        return error(exc)