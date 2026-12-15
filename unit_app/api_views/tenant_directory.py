from django.db.models import Q, Exists, OuterRef, Sum
from django.http import JsonResponse
from django.utils import timezone
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from unit_app.models import Tenant, TenantUnitAssignment, LeaseTenant, Invoice, OrganizationMembership

ROLES = {'property_manager', 'organization_owner', 'organization_admin'}
PAGE_SIZE = 30


def scope(request):
    try:
        org = int(request.query_params.get('organization_id', ''))
        if org <= 0:
            raise ValueError
    except (ValueError, TypeError):
        return None, JsonResponse({'success': False, 'message': 'Valid organization_id required.'}, status=400)
    allowed = OrganizationMembership.objects.filter(
        user=request.user, organization_id=org, is_active=True,
        roles__organization_id=org, roles__is_active=True, roles__code__in=ROLES,
    ).exists()
    if not allowed:
        return None, JsonResponse({'success': False, 'message': 'Tenant directory access denied.'}, status=403)
    return org, None


def leases(org):
    return LeaseTenant.objects.filter(tenant__organization_id=org, lease__organization_id=org,
                                     lease__unit__property__organization_id=org)


def tenant_data(t):
    return {'id': t.pk, 'full_name': t.full_name, 'email': t.email,
            'phone_number': t.phone_number, 'tenant_type': t.tenant_type,
            'status': t.status, 'created_at': t.created_at.isoformat()}


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def tenant_directory(request):
    org, error = scope(request)
    if error is not None:
        return error
    try:
        page = int(request.query_params.get('page', '1'))
        if not 1 <= page <= 100000:
            raise ValueError
    except (ValueError, TypeError):
        return JsonResponse({'success': False, 'message': 'Invalid page.'}, status=400)
    status = request.query_params.get('status', 'all')
    if status not in {'all', 'active', 'inactive', 'blocked'}:
        return JsonResponse({'success': False, 'message': 'Invalid status.'}, status=400)
    base = Tenant.objects.filter(organization_id=org)
    stats = {s: base.filter(status=s).count() for s in ('active', 'inactive', 'blocked')}
    stats['total'] = base.count()
    today = timezone.localdate()
    qs = base.annotate(has_active_lease=Exists(leases(org).filter(
        tenant_id=OuterRef('pk'), lease__status='active', lease__start_date__lte=today,
        lease__end_date__gte=today, joined_at__lte=today,
    ).filter(Q(left_at__isnull=True) | Q(left_at__gt=today))))
    search = request.query_params.get('search', '').strip()[:150]
    if search:
        qs = qs.filter(Q(full_name__icontains=search) | Q(email__icontains=search) | Q(phone_number__icontains=search))
    if status != 'all':
        qs = qs.filter(status=status)
    count = qs.count()
    rows = qs.order_by('full_name', 'pk')[(page-1)*PAGE_SIZE:page*PAGE_SIZE]
    return JsonResponse({'success': True, 'organization_id': org, 'stats': stats,
                         'count': count, 'page': page, 'has_more': page*PAGE_SIZE < count,
                         'tenants': [{**tenant_data(t), 'has_active_lease': t.has_active_lease} for t in rows]})


@api_view(['GET'])
@permission_classes([IsAuthenticated])
def tenant_directory_detail(request, tenant_id):
    org, error = scope(request)
    if error is not None:
        return error
    t = Tenant.objects.filter(pk=tenant_id, organization_id=org).first()
    if t is None:
        return JsonResponse({'success': False, 'message': 'Tenant not found.'}, status=404)
    links = leases(org).filter(tenant=t).select_related('lease__unit__property').order_by('-lease__start_date', '-pk')
    assignments = TenantUnitAssignment.objects.filter(tenant=t, organization_id=org,
        property__organization_id=org, unit__property__organization_id=org, is_active=True,
    ).select_related('property', 'unit').order_by('-assigned_at', '-pk')
    invoices = Invoice.objects.filter(organization_id=org, tenant=t).exclude(status__in=['draft', 'cancelled', 'void'])
    totals = invoices.aggregate(billed=Sum('total_amount'), paid=Sum('paid_amount'), balance=Sum('balance'))
    return JsonResponse({'success': True, 'organization_id': org, 'tenant': {
        **tenant_data(t), 'occupation': t.occupation, 'employer': t.employer,
        'emergency_contacts': list(t.emergency_contacts.order_by('pk').values('id','name','relationship','phone_number','email')),
        'lease_count': links.count(), 'leases': [{
            'id': x.lease_id, 'membership_id': x.pk, 'lease_number': x.lease.lease_number,
            'status': x.lease.status, 'start_date': x.lease.start_date.isoformat(), 'end_date': x.lease.end_date.isoformat(),
            'monthly_rent': str(x.lease.monthly_rent), 'deposit_amount': str(x.lease.deposit_amount),
            'tenant_role': x.tenant_role, 'left_at': x.left_at.isoformat() if x.left_at else None,
            'property_name': x.lease.unit.property.name, 'unit_name': x.lease.unit.name, 'unit_code': x.lease.unit.unit_code,
        } for x in links[:50]],
        'assignment_count': assignments.count(), 'assignments': [{
            'id': a.pk, 'property_name': a.property.name, 'unit_name': a.unit.name, 'unit_code': a.unit.unit_code,
            'move_in_date': a.move_in_date.isoformat() if a.move_in_date else None,
        } for a in assignments[:50]],
        'financial_summary': {k: str(v if v is not None else '0.00') for k,v in totals.items()},
        'invoice_count': invoices.count(), 'recent_invoices': [{
            'id': i.pk, 'invoice_number': i.invoice_number, 'status': i.status,
            'due_date': i.due_date.isoformat(), 'total_amount': str(i.total_amount), 'balance': str(i.balance),
        } for i in invoices.order_by('-issue_date','-pk')[:10]],
    }})