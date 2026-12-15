from .common_imports import *
from unit_app.models import KaskaziPaymentRequest, KaskaziJobPayment, Notification
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from unit_app.services.kaskazi_service import KaskaziService, KaskaziServiceError
from decimal import Decimal, InvalidOperation
from django.utils.dateparse import parse_datetime
from uuid import UUID

# Append to unit_kaskazi_apis.py (uses its existing helpers/imports).
from unit_app.models import MaintenanceStatusHistory



def get_manager_organization(
    user,
    organization_id,
):
    try:
        organization = (
            Organization.objects.get(
                id=organization_id
            )
        )

    except Organization.DoesNotExist:
        return (
            None,
            JsonResponse(
                {
                    "message":
                        "Organization not found."
                },
                status=404,
            ),
        )

    try:
        membership = (
            OrganizationMembership.objects
            .prefetch_related(
                "roles"
            )
            .get(
                organization=organization,
                user=user,
                is_active=True,
            )
        )

    except OrganizationMembership.DoesNotExist:
        return (
            None,
            JsonResponse(
                {
                    "message":
                        "You do not belong to this organization."
                },
                status=403,
            ),
        )

    roles = set(
        membership.roles
        .filter(
            is_active=True
        )
        .values_list(
            "code",
            flat=True,
        )
    )

    allowed_roles = {
        "organization_owner",
        "organization_admin",
        "property_manager",
    }

    if not roles.intersection(
        allowed_roles
    ):
        return (
            None,
            JsonResponse(
                {
                    "message":
                        "Property manager access is required."
                },
                status=403,
            ),
        )

    return (
        organization,
        None,
    )


# retrieve kaskazi services
@api_view(["GET"])
@permission_classes([IsAuthenticated])
def kaskazi_services(
    request
):
    organization_id = (
        request.GET.get(
            "organization_id"
        )
    )

    category = (
        request.GET.get(
            "category"
        )
    )

    if not organization_id:
        return JsonResponse(
            {
                "message":
                    "organization_id is required."
            },
            status=400,
        )

    (
        organization,
        error_response,
    ) = get_manager_organization(
        request.user,
        organization_id,
    )

    if error_response:
        return error_response

    try:
        service = (
            KaskaziService()
        )

        result = (
            service.get_services(
                category=category
            )
        )

        return JsonResponse(
            result,
            status=200,
            safe=False,
        )

    except Exception as error:
        pass

        return JsonResponse(
            {
                "message":
                    "Unable to load Kaskazi services."
            },
            status=502,
        )



@api_view(["POST"])
@permission_classes([IsAuthenticated])
def book_kaskazi_worker(
    request,
    ticket_id,
):
    # =====================================================
    # REQUEST DATA
    # =====================================================

    organization_id = (
        request.data.get(
            "organization_id"
        )
    )

    pass

    service_code = str(
        request.data.get(
            "service_code",
            ""
        )
        or ""
    ).strip()

    budget_raw = (
        request.data.get(
            "budget"
        )
    )

    scheduled_date = str(
        request.data.get(
            "scheduled_date",
            ""
        )
        or ""
    ).strip()

    scheduled_time = str(
        request.data.get(
            "scheduled_time",
            ""
        )
        or ""
    ).strip()

    notes = str(
        request.data.get(
            "notes",
            ""
        )
        or ""
    ).strip()

    # =====================================================
    # VALIDATION
    # =====================================================

    if not organization_id:
        pass
        return JsonResponse(
            {
                "message":
                    "organization_id is required."
            },
            status=400,
        )

    if not service_code:
        pass
        return JsonResponse(
            {
                "message":
                    "service_code is required."
            },
            status=400,
        )

    experience_level = str(request.data.get("experience_level") or "").strip()
    if experience_level not in {"", "beginner", "medium", "pro"}:
        return payment_error("Invalid experience level.")

    if not scheduled_date:
        pass
        return JsonResponse(
            {
                "message":
                    "scheduled_date is required."
            },
            status=400,
        )

    parsed_date = (
        parse_date(
            scheduled_date
        )
    )

    if not parsed_date:
        pass
        return JsonResponse(
            {
                "message":
                    "scheduled_date must use YYYY-MM-DD."
            },
            status=400,
        )

    if not scheduled_time:
        pass
        return JsonResponse(
            {
                "message":
                    "scheduled_time is required."
            },
            status=400,
        )

    parsed_time = (
        parse_time(
            scheduled_time
        )
    )

    if not parsed_time:
        pass
        return JsonResponse(
            {
                "message":
                    "scheduled_time must use HH:MM."
            },
            status=400,
        )

    # Optional but recommended:
    # prevent booking jobs in the past.

    scheduled_datetime = (
        timezone.make_aware(
            datetime.combine(
                parsed_date,
                parsed_time,
            )
        )
    )

    if (
        scheduled_datetime <
        timezone.now()
    ):
        pass
        return JsonResponse(
            {
                "message":
                    "Scheduled date and time cannot be in the past."
            },
            status=400,
        )

    # =====================================================
    # ORGANIZATION ACCESS
    # =====================================================

    (
        organization,
        error_response,
    ) = get_manager_organization(
        request.user,
        organization_id,
    )

    if error_response:
        return error_response

    # =====================================================
    # MAINTENANCE TICKET
    # =====================================================

    try:
        ticket = (
            MaintenanceTicket.objects
            .select_related(
                "property",
                "building",
                "unit",
            )
            .get(
                id=ticket_id,
                organization=organization,
            )
        )

    except MaintenanceTicket.DoesNotExist:
        return JsonResponse(
            {
                "message":
                    "Maintenance request not found."
            },
            status=404,
        )

    # =====================================================
    # PREVENT DUPLICATE KASKAZI BOOKING
    # =====================================================

    try:
        existing_booking = (
            ticket.kaskazi_booking
        )

    except KaskaziMaintenanceBooking.DoesNotExist:
        existing_booking = None

    if existing_booking:
        pass
        return JsonResponse(
            {
                "message":
                    "This maintenance request already has a Kaskazi booking.",

                "booking": {
                    "id":
                        existing_booking.id,

                    "external_booking_id":
                        existing_booking
                        .external_booking_id,

                    "status":
                        existing_booking.status,
                },
            },
            status=400,
        )

    # =====================================================
    # PROPERTY DETAILS
    # =====================================================

    property_obj = (
        ticket.property
    )

    building = (
        ticket.building
    )

    unit = (
        ticket.unit
    )

    # =====================================================
    # LOCATION STRING
    #
    # Kaskazi Job.location is a text/string field,
    # so do NOT send an object here.
    # =====================================================

    location_parts = []

    # Use actual property address/location first
    # if your Property model has one.

    property_address = (
        getattr(
            property_obj,
            "address",
            None
        )
        or
        getattr(
            property_obj,
            "location",
            None
        )
    )

    if property_address:
        location_parts.append(
            str(
                property_address
            ).strip()
        )

    elif property_obj.name:
        location_parts.append(
            property_obj.name
        )

    if building:
        location_parts.append(
            building.name
        )

    if unit:
        location_parts.append(
            unit.name
        )

    property_location = (
        ", ".join(
            [
                part
                for part
                in location_parts
                if part
            ]
        )
    )

    if not property_location:
        pass
        return JsonResponse(
            {
                "message":
                    "This property does not have a valid location."
            },
            status=400,
        )

    # =====================================================
    # COORDINATES
    # =====================================================

    latitude = (
        getattr(
            property_obj,
            "latitude",
            None
        )
    )

    longitude = (
        getattr(
            property_obj,
            "longitude",
            None
        )
    )

    # =====================================================
    # KASKAZI PAYLOAD
    # =====================================================

    payload = {
        "external_reference":
            ticket.ticket_number,

        "ticket_id":
            str(
                ticket.id
            ),

        "service_code":
            service_code,

        "category":
            ticket.category,

        "title":
            ticket.title,

        "description":
            ticket.description,

        "priority":
            ticket.priority,

        "experience_level": experience_level,

        "scheduled_date":
            scheduled_date,

        "scheduled_time":
            scheduled_time,

        "location":
            property_location,

        "latitude": (
            str(
                latitude
            )
            if latitude
            is not None
            else None
        ),

        "longitude": (
            str(
                longitude
            )
            if longitude
            is not None
            else None
        ),

        "organization": {
            "id":
                organization.id,

            "name":
                organization.name,
        },

        "property": {
            "id":
                property_obj.id,

            "name":
                property_obj.name,
        },

        # Optional additional information.
        # Kaskazi can ignore this if its
        # endpoint does not use it yet.

        "building": (
            {
                "id":
                    building.id,

                "name":
                    building.name,
            }
            if building
            else None
        ),

        "unit": (
            {
                "id":
                    unit.id,

                "name":
                    unit.name,

                "unit_code":
                    getattr(
                        unit,
                        "unit_code",
                        None
                    ),
            }
            if unit
            else None
        ),

        "notes":
            notes,
    }

    pass

    pass

    pass

    pass

    # =====================================================
    # CREATE KASKAZI BOOKING
    # =====================================================

    try:
        kaskazi = (
            KaskaziService()
        )

        result = (
            kaskazi.create_booking(
                payload
            )
        )

    except Exception as error:

        pass

        return JsonResponse(
            {
                "message":
                    str(error)
                    or
                    "Unable to create booking on Kaskazi."
            },
            status=502,
        )

    # =====================================================
    # KASKAZI RESPONSE
    # =====================================================

    booking_data = (
        result.get(
            "booking",
            result,
        )
        or {}
    )

    pass

    # =====================================================
    # EXTERNAL BOOKING ID
    # =====================================================

    external_booking_id = (
        booking_data.get(
            "booking_id"
        )
        or
        booking_data.get(
            "id"
        )
        or
        booking_data.get(
            "job_id"
        )
    )

    if not external_booking_id:
        return JsonResponse(
            {
                "message":
                    "Kaskazi created the job but did not return a booking ID.",

                "kaskazi_response":
                    booking_data,
            },
            status=502,
        )

    # =====================================================
    # WORKER DATA
    # =====================================================

    worker_data = (
        booking_data.get(
            "worker"
        )
        or {}
    )

    external_worker_id = (
        worker_data.get(
            "id"
        )
        or
        booking_data.get(
            "worker_id"
        )
    )

    worker_name = (
        worker_data.get(
            "name"
        )
        or
        booking_data.get(
            "worker_name"
        )
    )

    worker_phone = (
        worker_data.get(
            "phone_number"
        )
        or
        worker_data.get(
            "phone"
        )
        or
        booking_data.get(
            "worker_phone"
        )
    )

    # =====================================================
    # SCHEDULE
    # =====================================================

    scheduled_at = (
        booking_data.get(
            "scheduled_at"
        )
    )

    # Kaskazi may return separate
    # scheduled_date/scheduled_time instead.

    if isinstance(scheduled_at, str):
        scheduled_at = parse_datetime(scheduled_at)
        if scheduled_at and timezone.is_naive(scheduled_at):
            scheduled_at = timezone.make_aware(scheduled_at)

    if not scheduled_at:

        response_date = (
            booking_data.get(
                "scheduled_date"
            )
        )

        response_time = (
            booking_data.get(
                "scheduled_time"
            )
        )

        if (
            response_date
            and
            response_time
        ):
            try:
                parsed_response_date = (
                    parse_date(
                        str(
                            response_date
                        )
                    )
                )

                parsed_response_time = (
                    parse_time(
                        str(
                            response_time
                        )
                )

                )

                if (
                    parsed_response_date
                    and
                    parsed_response_time
                ):
                    scheduled_at = (
                        timezone.make_aware(
                            datetime.combine(
                                parsed_response_date,
                                parsed_response_time,
                            )
                        )
                    )

            except Exception:
                scheduled_at = None

    # =====================================================
    # PRICE
    # =====================================================

    quoted_amount = (
        booking_data.get(
            "quoted_amount"
        )
        or
        booking_data.get(
            "budget"
        )
    )

    # =====================================================
    # SERVICE NAME
    # =====================================================

    service_name = (
        booking_data.get(
            "service_name"
        )
        or
        service_code
        .replace(
            "_",
            " "
        )
        .title()
    )

    # =====================================================
    # SAVE UNIT INTEGRATION RECORD
    # =====================================================

    try:
        with transaction.atomic():

            booking = (
                KaskaziMaintenanceBooking.objects.create(
                    maintenance_ticket=
                        ticket,

                    organization=
                        organization,
                    requested_by=request.user,
                    payment_status="unpaid",

                    external_booking_id=
                        str(
                            external_booking_id
                        ),

                    external_worker_id=(
                        str(
                            external_worker_id
                        )
                        if external_worker_id
                        is not None
                        else None
                    ),

                    worker_name=
                        worker_name,

                    worker_phone=
                        worker_phone,

                    service_code=
                        service_code,

                    service_name=
                        service_name,

                    status=map_booking_status(booking_data.get("status", "pending")),
                    experience_level=experience_level,

                    scheduled_at=
                        scheduled_at,

                    quoted_amount=
                        quoted_amount,

                    external_reference=
                        ticket.ticket_number,

                    metadata=
                        booking_data,
                )
            )

            # =================================================
            # UPDATE UNIT MAINTENANCE STATUS
            # =================================================

            previous_status = (
                ticket.status
            )

            ticket.status = (
                "published_to_kaskazi"
            )

            ticket.save(
                update_fields=[
                    "status",
                    "updated_at",
                ]
            )

            # =================================================
            # STATUS HISTORY
            # =================================================

            MaintenanceStatusHistory.objects.create(
                maintenance_ticket=
                    ticket,

                previous_status=
                    previous_status,

                new_status=
                    "published_to_kaskazi",

                changed_by=
                    request.user,

                notes=(
                    "Maintenance request submitted "
                    "to Kaskazi. "
                    f"Booking reference: "
                    f"{external_booking_id}"
                ),
            )

        # =====================================================
        # RESPONSE
        # =====================================================

        return JsonResponse(
            {
                "message":
                    "Kaskazi booking created successfully.",

                "booking": {
                    **booking_payment_fields(booking),
                    "id":
                        booking.id,

                    "external_booking_id":
                        booking.external_booking_id,

                    "external_reference":
                        booking.external_reference,

                    "status":
                        booking.status,

                    "service_code":
                        booking.service_code,

                    "service_name":
                        booking.service_name,

                    "worker_name":
                        booking.worker_name,

                    "worker_phone":
                        booking.worker_phone,

                    "scheduled_at": (
                        booking.scheduled_at
                        .isoformat()
                        if booking.scheduled_at
                        else None
                    ),

                    "quoted_amount": (
                        str(
                            booking.quoted_amount
                        )
                        if booking.quoted_amount
                        is not None
                        else None
                    ),
                },
            },
            status=201,
        )

    except Exception as error:

        pass

        return JsonResponse(
            {
                "message":
                    (
                        "Kaskazi created the booking "
                        "but UNIT could not save it."
                    ),

                "external_booking_id":
                    str(
                        external_booking_id
                    ),

                "error":
                    str(
                        error
                    ),
            },
            status=500,
        )




@api_view(["GET"])
@permission_classes([IsAuthenticated])
def maintenance_kaskazi_booking(
    request,
    ticket_id,
):
    organization_id = (
        request.GET.get(
            "organization_id"
        )
    )

    if not organization_id:
        return JsonResponse(
            {
                "message":
                    "organization_id is required."
            },
            status=400,
        )

    (
        organization,
        error_response,
    ) = get_manager_organization(
        request.user,
        organization_id,
    )

    if error_response:
        return error_response

    try:
        ticket = (
            MaintenanceTicket.objects.get(
                id=ticket_id,
                organization=organization,
            )
        )

    except MaintenanceTicket.DoesNotExist:
        return JsonResponse(
            {
                "message":
                    "Maintenance request not found."
            },
            status=404,
        )

    try:
        booking = (
            ticket.kaskazi_booking
        )

    except KaskaziMaintenanceBooking.DoesNotExist:
        booking = None

    if not booking:
        return JsonResponse(
            {
                "booking":
                    None,
            },
            status=200,
        )

    return JsonResponse(
        {
            "booking": {
                **booking_payment_fields(booking),
                "id":
                    booking.id,

                "external_booking_id":
                    booking.external_booking_id,

                "external_worker_id":
                    booking.external_worker_id,

                "worker_name":
                    booking.worker_name,

                "worker_phone":
                    booking.worker_phone,

                "service_code":
                    booking.service_code,

                "service_name":
                    booking.service_name,

                "status":
                    booking.status,

                "scheduled_at": (
                    booking.scheduled_at
                    .isoformat()
                    if booking.scheduled_at
                    else None
                ),

                "quoted_amount": (
                    str(
                        booking.quoted_amount
                    )
                    if booking.quoted_amount
                    is not None
                    else None
                ),

                "final_amount": (
                    str(
                        booking.final_amount
                    )
                    if booking.final_amount
                    is not None
                    else None
                ),
            },
        },
        status=200,
    )


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def maintenance_kaskazi_applications(
    request,
    ticket_id,
):
    organization_id = (
        request.GET.get(
            "organization_id"
        )
    )

    if not organization_id:
        return JsonResponse(
            {
                "message":
                    "organization_id is required."
            },
            status=400,
        )

    (
        organization,
        error_response,
    ) = get_manager_organization(
        request.user,
        organization_id,
    )

    if error_response:
        return error_response

    try:
        ticket = (
            MaintenanceTicket.objects
            .select_related(
                "organization"
            )
            .get(
                id=ticket_id,
                organization=organization,
            )
        )

    except MaintenanceTicket.DoesNotExist:
        return JsonResponse(
            {
                "message":
                    "Maintenance request not found."
            },
            status=404,
        )

    try:
        booking = (
            KaskaziMaintenanceBooking.objects.get(
                maintenance_ticket=ticket
            )
        )

    except KaskaziMaintenanceBooking.DoesNotExist:
        return JsonResponse(
            {
                "message":
                    "This maintenance request has not been sent to Kaskazi."
            },
            status=404,
        )

    try:
        kaskazi = (
            KaskaziService()
        )

        result = (
            kaskazi.get_applications(
                booking.external_booking_id
            )
        )

    except Exception as error:
        pass

        return JsonResponse(
            {
                "message":
                    str(error)
                    or
                    "Unable to load Kaskazi worker applications."
            },
            status=502,
        )

    return JsonResponse(
        {
            "count":
                result.get(
                    "count",
                    0
                ),

            "applications":
                result.get(
                    "applications",
                    []
                ),
        },
        status=200,
    )

# Payment approval endpoints (UNIT only).
# Accepted quote fields must be populated by a trusted Kaskazi response.

def payment_error(message, status=400):
    return JsonResponse({"success": False, "message": message}, status=status)


def payment_roles(user, organization_id):

    membership = OrganizationMembership.objects.filter(
        user=user,
        organization_id=organization_id,
        is_active=True,
    ).first()

    print("Membership:", membership)

    if not membership:
        print("No active organization membership found.")
        return set()

    print("Primary role:", membership.primary_role)

    print(
        "Assigned roles:",
        list(
            membership.roles.values(
                "id",
                "code",
                "organization_id",
                "is_active",
            )
        ),
    )

    roles = set(
        membership.roles.filter(
            organization_id=organization_id,
            is_active=True,
        ).values_list("code", flat=True)
    )

    print("Resolved roles:", roles)

    return roles


def serialize_payment_request(item):
    return {
        "id": item.pk,
        "booking_id": item.booking_id,
        "organization_id": item.booking.organization_id,
        "ticket_id": item.booking.maintenance_ticket_id,
        "external_worker_id": item.external_worker_id,
        "external_quote_id": item.external_quote_id,
        "reference": str(item.reference),
        **pricing_fields(item),
        "worker_name": item.worker_name,
        "amount": str(item.amount),
        "currency": item.currency,
        "status": item.status,
        "requested_by": item.requested_by_id,
        "reviewed_by": item.reviewed_by_id,
        "request_note": item.request_note,
        "review_note": item.review_note,
        "created_at": item.created_at.isoformat(),
        "reviewed_at": item.reviewed_at.isoformat() if item.reviewed_at else None,
        "payment_status": item.booking.payment_status,
    }


def booking_payment_fields(booking):
    item = booking.latest_payment_request
    return {
        "payment_status": booking.payment_status,
        "external_quote_id": booking.external_quote_id,
        **pricing_fields(booking),
        "is_price_locked": booking.is_price_locked,
        "currency": booking.currency,
        "payable_amount": str(booking.payable_amount) if booking.has_accepted_quote else None,
        "has_accepted_quote": booking.has_accepted_quote,
        "is_paid": booking.is_paid,
        "can_request_payment": booking.can_request_payment,
        "can_make_payment": booking.can_make_payment,
        "can_start_work": booking.can_start_work,
        "can_confirm_completion": booking.can_confirm_completion,
        "payment_request": serialize_payment_request(item) if item else None,
    }


def quote_matches(booking, item):
    return item.matches_booking_price


def payment_notification(user_id, booking, item, title, message):
    Notification.objects.create(
        user_id=user_id, organization_id=booking.organization_id,
        property_id=booking.maintenance_ticket.property_id,
        notification_type="payment", title=title, message=message,
        reference_id=item.pk,
    )


@api_view(["POST"])
@permission_classes([IsAuthenticated])
@transaction.atomic
def request_kaskazi_payment(request, booking_id):
    booking = KaskaziMaintenanceBooking.objects.select_for_update().filter(pk=booking_id).first()
    if not booking or "property_manager" not in payment_roles(request.user, booking.organization_id):
        return payment_error("Booking not found or access denied.", 404)
    existing = booking.current_payment_request
    if existing and existing.requested_by_id == request.user.pk and quote_matches(booking, existing):
        return JsonResponse({"success": True, "payment_request": serialize_payment_request(existing)})
    if not booking.can_request_payment or booking.currency != "KES":
        return payment_error("A locked KES platform price and selected worker are required, with no open payment request.", 409)
    owners = [m.user_id for m in OrganizationMembership.objects.filter(
        organization_id=booking.organization_id, is_active=True
    ).filter(roles__organization_id=booking.organization_id, roles__code="organization_owner", roles__is_active=True).distinct() if m.user_id != request.user.pk]
    if not owners:
        return payment_error("No independent organization owner is available to approve this request.", 409)
    note = request.data.get("note", "")
    if not isinstance(note, str) or len(note) > 2000:
        return payment_error("Invalid note.")
    item = KaskaziPaymentRequest.objects.create(
        booking=booking, requested_by=request.user,
        external_worker_id=booking.external_worker_id,
        external_quote_id=booking.external_quote_id,
        external_pricing_reference=booking.external_pricing_reference,
        profession_name=booking.profession_name,
        experience_level=booking.experience_level,
        experience_level_display=booking.experience_level_display,
        pricing_period=booking.pricing_period,
        base_price=booking.base_price,
        night_surcharge=booking.night_surcharge,
        pricing_snapshot=booking.pricing_snapshot,
        price_locked_at=booking.price_locked_at,
        worker_name=booking.worker_name or "", amount=booking.payable_amount,
        currency=booking.currency, request_note=note.strip(),
    )
    booking.payment_status = "awaiting_approval"
    booking.save(update_fields=["payment_status", "updated_at"])
    for user_id in owners:
        payment_notification(user_id, booking, item, "Maintenance payment approval", f"A maintenance payment of KES {item.amount} requires your approval.")
    return JsonResponse({"success": True, "payment_request": serialize_payment_request(item)}, status=201)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def kaskazi_payment_requests(request):
    try:
        organization_id = int(request.query_params.get("organization_id", ""))
        if organization_id <= 0:
            raise ValueError()
    except (ValueError, TypeError):
        return payment_error("A valid organization_id is required.")
    if not payment_roles(request.user, organization_id).intersection({"organization_owner", "property_manager"}):
        return payment_error("Access denied.", 403)
    items = KaskaziPaymentRequest.objects.filter(booking__organization_id=organization_id).select_related("booking").order_by("-created_at", "-pk")
    status = request.query_params.get("status")
    if status:
        items = items.filter(status=status)
    try:
        page = int(request.query_params.get("page", 1))
        if not 1 <= page <= 100000:
            raise ValueError()
    except (ValueError, TypeError):
        return payment_error("Invalid page.")
    count = items.count()
    return JsonResponse({"success": True, "count": count, "page": page, "page_size": 50, "payment_requests": [serialize_payment_request(x) for x in items[(page-1)*50:page*50]]})


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def kaskazi_payment_request_details(request, request_id):
    item = KaskaziPaymentRequest.objects.select_related("booking").filter(pk=request_id).first()
    if not item or not payment_roles(request.user, item.booking.organization_id).intersection({"organization_owner", "property_manager"}):
        return payment_error("Payment request not found.", 404)
    return JsonResponse({"success": True, "payment_request": serialize_payment_request(item)})


@transaction.atomic
def review_kaskazi_payment(request, request_id, decision):
    booking_id = KaskaziPaymentRequest.objects.filter(pk=request_id).values_list("booking_id", flat=True).first()
    booking = KaskaziMaintenanceBooking.objects.select_for_update().filter(pk=booking_id).first()
    if not booking or "organization_owner" not in payment_roles(request.user, booking.organization_id):
        return payment_error("Payment request not found or access denied.", 404)
    item = KaskaziPaymentRequest.objects.select_for_update().get(pk=request_id, booking=booking)
    if item.requested_by_id == request.user.pk:
        return payment_error("You cannot approve or reject your own request.", 403)
    if item.status != "pending" or booking.payment_status != "awaiting_approval":
        return payment_error("This request is no longer pending.", 409)
    if booking.status not in {"accepted", "assigned"} or not quote_matches(booking, item):
        return payment_error("The booking or platform price changed. Reconciliation is required.", 409)
    if item.payments.exists() or booking.successful_payment:
        return payment_error("A payment already exists.", 409)
    note = request.data.get("note", "")
    if not isinstance(note, str) or len(note) > 2000:
        return payment_error("Invalid review note.")
    if decision == "rejected" and not note.strip():
        return payment_error("A rejection reason is required.")
    item.status = decision
    item.reviewed_by = request.user
    item.reviewed_at = timezone.now()
    item.review_note = note.strip()
    item.save(update_fields=["status", "reviewed_by", "reviewed_at", "review_note", "updated_at"])
    booking.payment_status = decision
    booking.save(update_fields=["payment_status", "updated_at"])
    payment_notification(item.requested_by_id, booking, item, f"Payment request {decision}", f"Your maintenance payment request for KES {item.amount} was {decision}.")
    return JsonResponse({"success": True, "payment_request": serialize_payment_request(item)})


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def approve_kaskazi_payment(request, request_id):
    return review_kaskazi_payment(request, request_id, "approved")


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def reject_kaskazi_payment(request, request_id):
    return review_kaskazi_payment(request, request_id, "rejected")


def map_booking_status(value):
    return {'open': 'requested', 'pending': 'pending', 'accepted': 'assigned', 'ongoing': 'in_progress', 'awaiting_confirmation': 'awaiting_confirmation', 'completed': 'completed', 'cancelled': 'cancelled', 'rejected': 'failed'}.get(value, 'pending')


def pricing_fields(item):
    return {
        'external_pricing_reference': item.external_pricing_reference,
        'profession_name': item.profession_name,
        'experience_level': item.experience_level,
        'experience_level_display': item.experience_level_display,
        'pricing_period': item.pricing_period,
        'base_price': str(item.base_price) if item.base_price is not None else None,
        'night_surcharge': str(item.night_surcharge),
        'pricing': item.pricing_snapshot,
        'price_locked_at': item.price_locked_at.isoformat() if item.price_locked_at else None,
    }


def parse_money(value):
    amount = Decimal(str(value))
    if not amount.is_finite() or abs(amount) > Decimal('9999999999.99') or amount != amount.quantize(Decimal('0.01')):
        raise ValueError('Invalid money value.')
    return amount


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def maintenance_kaskazi_select_worker(request, ticket_id):
    organization_id = request.data.get('organization_id')
    try:
        organization_id = int(organization_id)
        application_id = int(request.data.get('application_id'))
        if min(organization_id, application_id) <= 0:
            raise ValueError()
    except (ValueError, TypeError):
        return payment_error('Valid organization_id and application_id are required.')
    if 'property_manager' not in payment_roles(request.user, organization_id):
        return payment_error('Access denied.', 403)
    booking = KaskaziMaintenanceBooking.objects.filter(maintenance_ticket_id=ticket_id, organization_id=organization_id, maintenance_ticket__organization_id=organization_id).first()
    if not booking:
        return payment_error('Booking not found.', 404)
    if booking.is_price_locked:
        if booking.external_application_id == str(application_id):
            return JsonResponse({'success': True, 'booking': selection_response(booking)})
        return payment_error('A worker and price are already locked.', 409)
    if booking.status not in {'pending', 'requested'} or booking.payment_status != 'unpaid' or booking.payment_requests.exists():
        return payment_error('Worker selection is unavailable.', 409)
    try:
        result = KaskaziService().select_worker(booking.external_booking_id, application_id)
        data = result['booking']
        pricing = data['pricing']
        worker = data['worker']
        if str(data['booking_id']) != booking.external_booking_id or data['is_price_locked'] is not True or data['status'] != 'accepted' or data['payment_status'] != 'pending':
            raise ValueError('Unexpected booking state.')
        reference = str(UUID(str(data['external_pricing_reference'])))
        locked_at = parse_datetime(data['price_locked_at'])
        amount = parse_money(pricing['total_amount'])
        base = parse_money(pricing['base_price'])
        surcharge = parse_money(pricing['night_surcharge'])
        if not locked_at or timezone.is_naive(locked_at) or amount <= 0 or base <= 0 or base + surcharge != amount or parse_money(data['final_amount']) != amount or pricing['currency'] != 'KES' or data['currency'] != 'KES' or str(pricing['worker_id']) != str(worker['id']) or pricing['pricing_period'] not in {'day','night'} or pricing['experience_level'] not in {'beginner','medium','pro'}:
            raise ValueError('Invalid locked price.')
    except KaskaziServiceError as exc:
        return payment_error(str(exc), exc.status_code)
    except (KeyError, TypeError, ValueError, InvalidOperation, AttributeError):
        return payment_error('Invalid Kaskazi pricing response. Retry the same application to reconcile.', 502)
    with transaction.atomic():
        booking = KaskaziMaintenanceBooking.objects.select_for_update().get(pk=booking.pk)
        if not 'property_manager' in payment_roles(request.user, organization_id):
            return payment_error('Access denied.', 403)
        if booking.is_price_locked:
            if booking.external_pricing_reference == reference and booking.external_application_id == str(application_id):
                return JsonResponse({'success': True, 'booking': selection_response(booking)})
            return payment_error('Conflicting pricing snapshot. Reconciliation required.', 409)
        if booking.status not in {'pending','requested'} or booking.payment_status != 'unpaid' or booking.payment_requests.exists():
            return payment_error('Booking changed during selection. Reconciliation required.', 409)
        booking.external_worker_id = str(worker['id'])
        booking.external_application_id = str(application_id)
        booking.worker_name = worker.get('name') or ''
        booking.worker_phone = worker.get('phone_number') or ''
        booking.worker_selected_by = request.user
        booking.worker_selected_at = timezone.now()
        booking.external_pricing_reference = reference
        booking.external_pricing_id = str(pricing['pricing_id'])
        booking.external_profession_id = str(pricing['profession_id'])
        booking.profession_name = pricing['profession_name']
        booking.experience_level = pricing['experience_level']
        booking.experience_level_display = pricing['experience_level_display']
        booking.pricing_period = pricing['pricing_period']
        booking.base_price = base
        booking.night_surcharge = surcharge
        booking.quoted_amount = amount
        booking.final_amount = amount
        booking.currency = 'KES'
        booking.pricing_snapshot = pricing
        booking.price_locked_at = locked_at
        booking.status = 'assigned'
        booking.last_synced_at = timezone.now()
        booking.save()
        return JsonResponse({'success': True, 'booking': selection_response(booking)})


def selection_response(booking):
    return {**booking_payment_fields(booking), 'id': booking.pk, 'external_booking_id': booking.external_booking_id, 'external_worker_id': booking.external_worker_id, 'external_application_id': booking.external_application_id, 'worker_name': booking.worker_name, 'worker_phone': booking.worker_phone, 'status': booking.status, 'final_amount': str(booking.final_amount) if booking.final_amount is not None else None}


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def maintenance_kaskazi_verify_worker(request, ticket_id):
    try:
        org_id = int(request.data.get('organization_id'))
        if org_id <= 0:
            raise ValueError()
        qr = str(UUID(str(request.data.get('qr_value', '')).strip()))
    except (ValueError, TypeError, AttributeError):
        return payment_error('Valid organization and booking QR token are required.')
    if 'property_manager' not in payment_roles(request.user, org_id):
        return payment_error('Access denied.', 403)
    # Serialize arrival updates locally; remote call has a bounded timeout.
    with transaction.atomic():
        b = KaskaziMaintenanceBooking.objects.select_for_update().filter(
            maintenance_ticket_id=ticket_id, organization_id=org_id,
            maintenance_ticket__organization_id=org_id).first()
        if not b:
            return payment_error('Booking not found.', 404)
        ticket = MaintenanceTicket.objects.select_for_update().get(pk=ticket_id)
        if ticket.status not in {'published_to_kaskazi', 'assigned', 'in_progress'}:
            return payment_error('Maintenance ticket cannot start work.', 409)
        if not b.can_start_work and not (b.status == 'in_progress' and b.is_paid and b.is_price_locked):
            return payment_error('Verified payment and eligible booking required.', 409)
        try:
            result = KaskaziService().verify_worker(b.external_booking_id, qr)
            if result.get('qr_verified') is not True or result.get('job_status') != 'ongoing' or str(result['worker']['id']) != str(b.external_worker_id):
                raise ValueError()
            started = parse_datetime(result['qr_verified_at'])
            if not started or timezone.is_naive(started):
                raise ValueError()
        except KaskaziServiceError as exc:
            return payment_error(str(exc), exc.status_code)
        except (ValueError, TypeError, KeyError, AttributeError):
            return payment_error('Unexpected Kaskazi response. Retry the same QR to reconcile.', 502)
        b.status = 'in_progress'
        b.started_at = b.started_at or started
        b.last_synced_at = timezone.now()
        b.save(update_fields=['status','started_at','last_synced_at','updated_at'])
        if ticket.status != 'in_progress':
            previous = ticket.status
            ticket.status = 'in_progress'
            ticket.save(update_fields=['status','updated_at'])
            MaintenanceStatusHistory.objects.create(maintenance_ticket=ticket, previous_status=previous, new_status='in_progress', changed_by=request.user, notes='Kaskazi worker arrival verified.')
        return JsonResponse({'success': True, 'qr_verified': True, 'qr_verified_at': started.isoformat(), 'booking': selection_response(b)})






from django.utils.dateparse import parse_datetime


def serialize_kaskazi_progress(booking):
    return {
        **selection_response(booking),

        "service_name": booking.service_name,

        "scheduled_at": (
            booking.scheduled_at.isoformat()
            if booking.scheduled_at
            else None
        ),

        "started_at": (
            booking.started_at.isoformat()
            if booking.started_at
            else None
        ),

        "worker_completed_at": (
            booking.worker_completed_at.isoformat()
            if booking.worker_completed_at
            else None
        ),

        "completion_confirmed_at": (
            booking.completion_confirmed_at.isoformat()
            if booking.completion_confirmed_at
            else None
        ),

        "last_synced_at": (
            booking.last_synced_at.isoformat()
            if booking.last_synced_at
            else None
        ),
    }


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def maintenance_kaskazi_sync_progress(
    request,
    ticket_id,
):
    try:
        organization_id = int(
            request.data.get("organization_id")
        )

        if organization_id <= 0:
            raise ValueError()

    except (ValueError, TypeError):
        return payment_error(
            "Valid organization_id is required."
        )

    if "property_manager" not in payment_roles(
        request.user,
        organization_id,
    ):
        return payment_error(
            "Access denied.",
            403,
        )

    booking = (
        KaskaziMaintenanceBooking.objects
        .filter(
            maintenance_ticket_id=ticket_id,
            organization_id=organization_id,
            maintenance_ticket__organization_id=organization_id,
        )
        .first()
    )

    if not booking:
        return payment_error(
            "Kaskazi booking not found.",
            404,
        )

    if not booking.external_booking_id:
        return payment_error(
            "External booking reference is missing.",
            409,
        )

    if booking.status in [
        "completed",
        "cancelled",
        "failed",
    ]:
        return payment_error(
            "This booking is already closed.",
            409,
        )

    # Save the current identity before the remote call.
    local_booking_id = booking.id
    external_booking_id = booking.external_booking_id
    previous_updated_at = booking.updated_at

    # Retrieve remote status outside the transaction.
    try:
        result = KaskaziService().get_booking(
            external_booking_id
        )

    except KaskaziServiceError as exc:
        return payment_error(
            str(exc),
            exc.status_code,
        )

    remote = result.get("booking") if isinstance(
        result, dict
    ) else None

    if not isinstance(remote, dict):
        return payment_error(
            "Invalid Kaskazi booking response.",
            502,
        )

    if str(remote.get("booking_id")) != str(
        external_booking_id
    ):
        return payment_error(
            "Kaskazi booking reference mismatch.",
            409,
        )

    remote_status = remote.get("status")

    if remote_status not in {
        "open",
        "pending",
        "accepted",
        "paid",
        "ongoing",
        "awaiting_confirmation",
        "completed",
        "cancelled",
        "rejected",
    }:
        return payment_error(
            "Unsupported Kaskazi job status.",
            502,
        )

    with transaction.atomic():

        booking = (
            KaskaziMaintenanceBooking.objects
            .select_for_update()
            .filter(
                id=local_booking_id,
                organization_id=organization_id,
                maintenance_ticket_id=ticket_id,
            )
            .first()
        )

        if not booking:
            return payment_error(
                "Booking not found.",
                404,
            )

        if "property_manager" not in payment_roles(
            request.user,
            organization_id,
        ):
            return payment_error(
                "Access denied.",
                403,
            )

        if (
            booking.updated_at != previous_updated_at
            or str(booking.external_booking_id)
            != str(external_booking_id)
        ):
            return payment_error(
                "Booking changed during synchronization. "
                "Refresh and try again.",
                409,
            )

        if booking.status in {
            "completed",
            "cancelled",
            "failed",
        }:
            return payment_error(
                "Booking is already closed.",
                409,
            )

        remote_worker = remote.get("worker") or {}

        if not isinstance(remote_worker, dict):
            return payment_error(
                "Invalid worker information.",
                502,
            )

        if booking.external_worker_id:

            if str(remote_worker.get("id")) != str(
                booking.external_worker_id
            ):
                return payment_error(
                    "Assigned worker mismatch.",
                    409,
                )

        if booking.is_price_locked:

            if (
                remote.get("is_price_locked") is not True
                or str(
                    remote.get(
                        "external_pricing_reference"
                    )
                ) != str(
                    booking.external_pricing_reference
                )
            ):
                return payment_error(
                    "Locked pricing reference mismatch.",
                    409,
                )

            try:
                amount_matches = (
                    parse_money(
                        remote.get("final_amount")
                    ) == booking.final_amount
                )

            except (
                ValueError,
                TypeError,
                InvalidOperation,
            ):
                amount_matches = False

            if (
                not amount_matches
                or remote.get("currency")
                != booking.currency
            ):
                return payment_error(
                    "Locked payment amount mismatch.",
                    409,
                )

        # A remote paid flag is not sufficient to
        # create a verified UNIT payment.
        if remote_status in {
            "paid",
            "ongoing",
            "awaiting_confirmation",
            "completed",
        }:

            if (
                not booking.is_paid
                or not booking.is_price_locked
                or not booking.external_worker_id
                or remote.get("payment_status") != "paid"
            ):
                return payment_error(
                    "Verified payment and locked pricing "
                    "are required.",
                    409,
                )

        # Do not bypass arrival verification.
        if remote_status == "ongoing":

            if (
                booking.status != "in_progress"
                or not booking.started_at
            ):
                return payment_error(
                    "Worker arrival must be verified "
                    "or reconciled before tracking work.",
                    409,
                )

        elif remote_status == "awaiting_confirmation":

            if booking.status not in {
                "in_progress",
                "awaiting_confirmation",
            } or not booking.started_at:
                return payment_error(
                    "Invalid completion transition.",
                    409,
                )

            raw_completed_at = remote.get(
                "worker_completed_at"
            )

            try:
                completed_at = (
                    parse_datetime(raw_completed_at)
                    if isinstance(raw_completed_at, str)
                    else None
                )

            except (ValueError, TypeError):
                completed_at = None

            if (
                not completed_at
                or timezone.is_naive(completed_at)
                or completed_at < booking.started_at
            ):
                return payment_error(
                    "Valid worker completion timestamp "
                    "is required.",
                    409,
                )

            booking.status = "awaiting_confirmation"

            booking.worker_completed_at = (
                booking.worker_completed_at
                or completed_at
            )

        elif remote_status in {
            "completed",
            "cancelled",
            "rejected",
        }:
            # These transitions require their own
            # completion/cancellation workflows.
            return payment_error(
                "Remote job requires completion or "
                "cancellation reconciliation.",
                409,
            )

        elif booking.status in {
            "in_progress",
            "awaiting_confirmation",
        }:
            return payment_error(
                "Remote status conflicts with saved "
                "maintenance progress.",
                409,
            )

        booking.last_synced_at = timezone.now()

        booking.save(
            update_fields=[
                "status",
                "worker_completed_at",
                "last_synced_at",
                "updated_at",
            ]
        )

        return JsonResponse({
            "success": True,
            "remote_status": remote_status,
            "booking": serialize_kaskazi_progress(
                booking
            ),
        })






from django.utils.dateparse import parse_datetime


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def maintenance_kaskazi_confirm_completion(
    request,
    ticket_id,
):

    try:
        organization_id = int(
            request.data.get("organization_id")
        )

        if organization_id <= 0:
            raise ValueError()

    except (TypeError, ValueError):
        return payment_error(
            "Invalid organization_id."
        )

    if "property_manager" not in payment_roles(
        request.user,
        organization_id,
    ):
        return payment_error(
            "Property manager access required.",
            403,
        )

    if request.data.get("inspection_confirmed") is not True:
        return payment_error(
            "Maintenance inspection must be confirmed."
        )

    note = request.data.get("note", "")

    if not isinstance(note, str) or len(note) > 2000:
        return payment_error(
            "Invalid completion note."
        )

    booking = (
        KaskaziMaintenanceBooking.objects
        .filter(
            maintenance_ticket_id=ticket_id,
            organization_id=organization_id,
            maintenance_ticket__organization_id=organization_id,
        )
        .first()
    )

    if not booking:
        return payment_error(
            "Kaskazi booking not found.",
            404,
        )

    if booking.status == "completed":

        return JsonResponse({
            "success": True,
            "message": "Maintenance already completed.",
            "booking": serialize_kaskazi_progress(
                booking
            ),
        })

    if (
        booking.status != "awaiting_confirmation"
        or not booking.can_confirm_completion
        or not booking.is_paid
        or not booking.is_price_locked
        or not booking.started_at
        or not booking.worker_completed_at
        or not booking.external_booking_id
    ):
        return payment_error(
            "Booking is not eligible for completion.",
            409,
        )

    local_booking_id = booking.id
    external_booking_id = booking.external_booking_id
    previous_updated_at = booking.updated_at

    # Remote confirmation is idempotent.
    # Do not hold a database lock during HTTP calls.
    try:

        result = KaskaziService().confirm_completion(
            booking_id=external_booking_id,
            organization_id=organization_id,
            note=note.strip(),
        )

    except KaskaziServiceError as exc:

        return payment_error(
            str(exc),
            exc.status_code,
        )

    if (
        not isinstance(result, dict)
        or result.get("success") is not True
        or result.get("status") != "completed"
        or result.get("payment_status") != "paid"
        or result.get("earnings_released") is not True
        or str(result.get("booking_id"))
        != str(external_booking_id)
        or str(result.get("organization_id"))
        != str(organization_id)
    ):
        return payment_error(
            "Remote completion could not be verified.",
            502,
        )

    try:

        completed_at = parse_datetime(
            result["completion_confirmed_at"]
        )

        worker_completed_at = parse_datetime(
            result["worker_completed_at"]
        )

        released_at = parse_datetime(
            result["earnings_released_at"]
        )

        remote_amount = parse_money(
            result["amount"]
        )

    except (
        KeyError,
        ValueError,
        TypeError,
        InvalidOperation,
    ):
        return payment_error(
            "Invalid remote completion response.",
            502,
        )

    if (
        not completed_at
        or not worker_completed_at
        or not released_at
        or timezone.is_naive(completed_at)
        or timezone.is_naive(worker_completed_at)
        or timezone.is_naive(released_at)
        or completed_at < worker_completed_at
        or released_at < completed_at
    ):
        return payment_error(
            "Invalid completion timestamps.",
            502,
        )

    with transaction.atomic():

        booking = (
            KaskaziMaintenanceBooking.objects
            .select_for_update()
            .filter(
                pk=local_booking_id,
                organization_id=organization_id,
                maintenance_ticket_id=ticket_id,
            )
            .first()
        )

        if not booking:
            return payment_error(
                "Booking not found.",
                404,
            )

        if "property_manager" not in payment_roles(
            request.user,
            organization_id,
        ):
            return payment_error(
                "Access denied.",
                403,
            )

        if (
            str(booking.external_booking_id)
            != str(external_booking_id)
            or str(result.get("worker_id"))
            != str(booking.external_worker_id)
            or str(result.get("pricing_reference"))
            != str(booking.external_pricing_reference)
            or remote_amount != booking.final_amount
            or result.get("currency") != booking.currency
        ):
            return payment_error(
                "Remote booking identity or pricing mismatch.",
                409,
            )

        if booking.status == "completed":

            return JsonResponse({
                "success": True,
                "booking": serialize_kaskazi_progress(
                    booking
                ),
            })

        if (
            booking.updated_at != previous_updated_at
            or booking.status != "awaiting_confirmation"
            or not booking.is_paid
            or not booking.can_confirm_completion
            or worker_completed_at
            != booking.worker_completed_at
        ):
            return payment_error(
                "Booking changed during confirmation. "
                "Refresh and retry to reconcile.",
                409,
            )

        ticket = (
            MaintenanceTicket.objects
            .select_for_update()
            .get(
                pk=ticket_id,
                organization_id=organization_id,
            )
        )

        booking.status = "completed"
        booking.completed_at = completed_at
        booking.completion_confirmed_at = completed_at
        booking.last_synced_at = timezone.now()

        metadata = dict(booking.metadata or {})

        metadata["completion"] = {
            "confirmed_by": request.user.id,
            "note": result.get("completion_note", ""),
            "confirmed_at": completed_at.isoformat(),
            "earnings_released": True,
            "earnings_released_at": released_at.isoformat(),
        }

        booking.metadata = metadata

        booking.save(
            update_fields=[
                "status",
                "completed_at",
                "completion_confirmed_at",
                "last_synced_at",
                "metadata",
                "updated_at",
            ]
        )

        ticket.status = "completed"

        ticket.save(
            update_fields=[
                "status",
                "updated_at",
            ]
        )

        return JsonResponse({
            "success": True,
            "message": (
                "Maintenance completion confirmed."
            ),
            "booking": serialize_kaskazi_progress(
                booking
            ),
        })
