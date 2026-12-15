from django.db.models import Q, Sum
from django.http import JsonResponse
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from unit_app.models import Invoice, PaymentAllocation, OrganizationMembership

ROLES = {'property_manager', 'organization_owner', 'organization_admin'}
PAGE_SIZE = 30


def fail(message, status=400):
    return JsonResponse({'success': False, 'message': message}, status=status)


def scope(request):
    try:
        org = int(request.query_params.get('organization_id', ''))
        if org <= 0:
            raise ValueError
    except (ValueError, TypeError):
        return None, fail('Valid organization_id required.')
    if not OrganizationMembership.objects.filter(
        user=request.user, organization_id=org, is_active=True,
        roles__organization_id=org, roles__is_active=True, roles__code__in=ROLES,
    ).exists():
        return None, fail('Invoice directory access denied.', 403)
    return org, None


def invoices(org):
    # Exclude inconsistent cross-organization relations, including lease units.
    return Invoice.objects.filter(organization_id=org).filter(
        Q(tenant__isnull=True) | Q(tenant__organization_id=org),
        Q(property__isnull=True) | Q(property__organization_id=org),
        Q(lease__isnull=True) | Q(lease__organization_id=org, lease__unit__property__organization_id=org),
    ).select_related('tenant', 'property', 'lease__unit__property')


def serialize(i):
    unit = i.lease.unit if i.lease_id else None
    prop = i.property or (unit.property if unit else None)
    return {
        'id': i.pk, 'invoice_number': i.invoice_number, 'invoice_type': i.invoice_type,
        'status': i.status, 'issue_date': i.issue_date.isoformat(), 'due_date': i.due_date.isoformat(),
        **{f: str(getattr(i, f)) for f in ('subtotal', 'tax_amount', 'discount_amount', 'total_amount', 'paid_amount', 'balance')},
        'tenant': {'id': i.tenant_id, 'full_name': i.tenant.full_name} if i.tenant_id else None,
        'property': {'id': prop.pk, 'name': prop.name} if prop else None,
        'unit': {'id': unit.pk, 'name': unit.name, 'unit_code': unit.unit_code} if unit else None,
        'lease': {'id': i.lease_id, 'lease_number': i.lease.lease_number} if i.lease_id else None,
    }


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def invoice_directory(request):
    org, error = scope(request)
    if error is not None:
        return error
    try:
        page = int(request.query_params.get('page', '1'))
        if not 1 <= page <= 100000:
            raise ValueError
    except (ValueError, TypeError):
        return fail('Invalid page.')
    status = request.query_params.get('status', 'all')
    if status not in {'all', *dict(Invoice.STATUS_CHOICES)}:
        return fail('Invalid invoice status.')
    qs = invoices(org)
    search = request.query_params.get('search', '').strip()[:150]
    if search:
        qs = qs.filter(Q(invoice_number__icontains=search) | Q(tenant__full_name__icontains=search) | Q(property__name__icontains=search) | Q(lease__unit__property__name__icontains=search))
    if status != 'all':
        qs = qs.filter(status=status)
    count = qs.count()
    totals = qs.exclude(status__in=['draft', 'cancelled', 'void']).aggregate(billed=Sum('total_amount'), paid=Sum('paid_amount'), balance=Sum('balance'))
    rows = qs.order_by('-issue_date', '-pk')[(page-1)*PAGE_SIZE:page*PAGE_SIZE]
    return JsonResponse({'success': True, 'organization_id': org, 'count': count, 'page': page,
                         'has_more': page*PAGE_SIZE < count, 'totals': {k: str(v if v is not None else 0) for k,v in totals.items()},
                         'invoices': [serialize(i) for i in rows]})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def invoice_directory_detail(request, invoice_id):
    org, error = scope(request)
    if error is not None:
        return error
    i = invoices(org).filter(pk=invoice_id).first()
    if not i:
        return fail('Invoice not found.', 404)
    data = serialize(i)
    data['items'] = [{'id': x.pk, 'description': x.description, 'charge_type': x.charge_type,
                      **{f: str(getattr(x,f)) for f in ('quantity','unit_price','tax_rate','line_total')}} for x in i.items.order_by('pk')]
    data['payment_allocations'] = [{'id': a.pk, 'reference': a.payment.payment_reference,
        'status': a.payment.status, 'method': a.payment.payment_method, 'currency': a.payment.currency,
        'allocated_amount': str(a.allocated_amount), 'allocated_at': a.allocated_at.isoformat(),
        'paid_at': a.payment.paid_at.isoformat() if a.payment.paid_at else None}
        for a in PaymentAllocation.objects.filter(invoice=i, payment__organization_id=org).select_related('payment').order_by('-allocated_at','-pk')]
    return JsonResponse({'success': True, 'organization_id': org, 'invoice': data})