from .common_imports import *
from unit_app.models import KaskaziPaymentRequest, KaskaziJobPayment, Notification
from django.db import transaction
from django.db.models import Q
from django.utils import timezone

from unit_app.services.kaskazi_service import ( KaskaziService, )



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
        print(
            "KASKAZI SERVICES ERROR:",
            error
        )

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

    print(f"Organization ID: {organization_id}")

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
        print( "organization_id is required.")
        return JsonResponse(
            {
                "message":
                    "organization_id is required."
            },
            status=400,
        )

    if not service_code:
        print("service_code is required.")
        return JsonResponse(
            {
                "message":
                    "service_code is required."
            },
            status=400,
        )

    if budget_raw in [
        None,
        "",
    ]: 
        print("budget is required.")
        return JsonResponse(
            {
                "message":
                    "budget is required."
            },
            status=400,
        )

    try:
        budget = Decimal(
            str(
                budget_raw
            )
        )

        if not budget.is_finite() or budget <= 0 or budget > Decimal("9999999999.99") or budget != budget.quantize(Decimal("0.01")):
            raise ValueError()

    except Exception:
        print("Enter a valid budget greater than zero.")
        return JsonResponse(
            {
                "message":
                    "Enter a valid budget greater than zero."
            },
            status=400,
        )

    if not scheduled_date:
        print("scheduled_date is required.")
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
        print("scheduled_date must use YYYY-MM-DD.")
        return JsonResponse(
            {
                "message":
                    "scheduled_date must use YYYY-MM-DD."
            },
            status=400,
        )

    if not scheduled_time:
        print("scheduled_time is required.")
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
        print("scheduled_time must use HH:MM.")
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
        print("Scheduled date and time cannot be in the past.")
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
        print("This maintenance request already has a Kaskazi booking.")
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
        print("This property does not have a valid location.")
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

        "budget":
            str(
                budget
            ),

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

    print(
        "======================================"
    )

    print(
        "UNIT -> KASKAZI PAYLOAD:"
    )

    print(
        payload
    )

    print(
        "======================================"
    )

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

        print(
            "KASKAZI BOOKING ERROR:",
            repr(
                error
            )
        )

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

    print(
        "KASKAZI BOOKING RESPONSE:",
        booking_data
    )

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

                    status=
                        booking_data.get(
                            "status",
                            "pending",
                        ),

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

        print(
            "SAVE KASKAZI BOOKING ERROR:",
            repr(
                error
            )
        )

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
        print(
            "KASKAZI APPLICATIONS ERROR:",
            repr(error)
        )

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
        user=user, organization_id=organization_id, is_active=True
    ).first()
    if not membership:
        return set()
    return set(membership.roles.filter(
        organization_id=organization_id, is_active=True
    ).values_list("code", flat=True))


def serialize_payment_request(item):
    return {
        "id": item.pk,
        "booking_id": item.booking_id,
        "organization_id": item.booking.organization_id,
        "ticket_id": item.booking.maintenance_ticket_id,
        "external_worker_id": item.external_worker_id,
        "external_quote_id": item.external_quote_id,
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
    return (booking.has_accepted_quote and
            booking.external_quote_id == item.external_quote_id and
            booking.external_worker_id == item.external_worker_id and
            booking.payable_amount == item.amount and
            booking.currency == item.currency)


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
        return payment_error("An accepted KES quotation and selected worker are required, with no open payment request.", 409)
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
        return payment_error("The booking or quotation changed. Reconciliation is required.", 409)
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