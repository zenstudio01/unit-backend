
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from rest_framework.decorators import (
    api_view,
    permission_classes,
)

from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from unit_app.models import KaskaziMaintenanceBooking

from unit_app.services.kaskazi_service import (
    KaskaziService,
    KaskaziServiceError,
)

from .kaskazi_integration import payment_roles


READ_ROLES = {
    "organization_owner",
    "property_manager",
}


class CompletionError(Exception):

    def __init__(self, message, status_code=409):

        super().__init__(message)
        self.status_code = status_code


def error_response(exc):

    return Response({
        "success": False,
        "message": str(exc),
    }, status=exc.status_code)


def get_booking(booking_id, user, roles):

    booking = (
        KaskaziMaintenanceBooking.objects
        .filter(pk=booking_id)
        .first()
    )

    if not booking:

        raise CompletionError(
            "Booking not found.", 404
        )

    user_roles = payment_roles(
        user,
        booking.organization_id,
    )

    if not set(user_roles).intersection(roles):

        raise CompletionError(
            "You cannot access this booking.",
            403,
        )

    return booking


def read_timestamp(value):

    try:

        parsed = parse_datetime(str(value or ""))

    except (ValueError, TypeError):

        parsed = None

    if not parsed or timezone.is_naive(parsed):

        raise CompletionError(
            "Invalid remote completion timestamp.",
            502,
        )

    return parsed


def serialize_completion(booking):

    return {
        "booking_id": booking.pk,
        "external_booking_id": (
            booking.external_booking_id
        ),
        "worker_name": booking.worker_name,
        "status": booking.status,
        "payment_status": booking.payment_status,
        "worker_completed_at": (
            booking.worker_completed_at
        ),
        "completion_confirmed_at": (
            booking.completion_confirmed_at
        ),
        "completed_at": booking.completed_at,
        "completion_note": booking.completion_note,
        "can_confirm_completion": (
            booking.can_confirm_completion
        ),
    }


# =====================================================
# VALIDATE REMOTE COMPLETION RESPONSE
# =====================================================

def validate_remote(booking, data):

    if not isinstance(data, dict):

        raise CompletionError(
            "Invalid Kaskazi completion response.",
            502,
        )

    if (
        str(data.get("organization_id"))
        != str(booking.organization_id)
        or str(data.get("worker_id"))
        != str(booking.external_worker_id)
        or str(data.get("pricing_reference"))
        != str(booking.external_pricing_reference)
        or data.get("payment_status") != "paid"
    ):

        raise CompletionError(
            "Remote completion does not match booking."
        )


# =====================================================
# SYNCHRONIZE COMPLETION
# =====================================================

@transaction.atomic
def synchronize_completion(
    booking_id,
    data,
    confirmed_by=None,
):

    booking = (
        KaskaziMaintenanceBooking.objects
        .select_for_update()
        .get(pk=booking_id)
    )

    validate_remote(booking, data)

    if not booking.is_paid:

        raise CompletionError(
            "Payment must be synchronized first."
        )

    if booking.status == "completed":

        return booking

    if booking.status in ["cancelled", "failed"]:

        raise CompletionError(
            "Booking requires reconciliation."
        )

    remote_status = data.get("status")

    if remote_status == "ongoing":

        if booking.status in ["accepted", "assigned"]:

            booking.status = "in_progress"

    elif remote_status == "awaiting_confirmation":

        booking.status = "awaiting_confirmation"

        booking.worker_completed_at = read_timestamp(
            data.get("worker_completed_at")
        )

    elif remote_status == "completed":

        if data.get("earnings_released") is not True:

            raise CompletionError(
                "Worker earnings release not confirmed."
            )

        booking.worker_completed_at = read_timestamp(
            data.get("worker_completed_at")
        )

        confirmed_at = read_timestamp(
            data.get("completion_confirmed_at")
        )

        if confirmed_at < booking.worker_completed_at:

            raise CompletionError(
                "Invalid completion timestamps."
            )

        booking.status = "completed"
        booking.completed_at = confirmed_at
        booking.completion_confirmed_at = confirmed_at

        if confirmed_by is not None:

            booking.completion_confirmed_by = (
                confirmed_by
            )

        booking.completion_note = (
            data.get("completion_note") or ""
        )

    booking.last_synced_at = timezone.now()

    booking.save(
        update_fields=[
            "status",
            "worker_completed_at",
            "completed_at",
            "completion_confirmed_at",
            "completion_confirmed_by",
            "completion_note",
            "last_synced_at",
            "updated_at",
        ]
    )

    return booking


# =====================================================
# GET AND SYNCHRONIZE COMPLETION STATUS
# =====================================================

@api_view(["GET"])
@permission_classes([IsAuthenticated])
def kaskazi_completion_status(request, booking_id):

    try:

        booking = get_booking(
            booking_id,
            request.user,
            READ_ROLES,
        )

        if booking.status == "completed":

            return Response({
                "success": True,
                "completion": serialize_completion(
                    booking
                ),
            })

        if not booking.is_paid:

            return Response({
                "success": True,
                "completion": serialize_completion(
                    booking
                ),
            })

        response = (
            KaskaziService().get_completion_status(
                booking.external_booking_id
            )
        )

        booking = synchronize_completion(
            booking.pk,
            response.get("completion"),
        )

        return Response({
            "success": True,
            "completion": serialize_completion(
                booking
            ),
        })

    except (
        CompletionError,
        KaskaziServiceError,
    ) as exc:

        return error_response(exc)


# =====================================================
# PROPERTY MANAGER CONFIRMS COMPLETION
# =====================================================

@api_view(["POST"])
@permission_classes([IsAuthenticated])
def confirm_kaskazi_completion(request, booking_id):

    note = request.data.get("note", "")

    if not isinstance(note, str) or len(note) > 2000:

        return Response({
            "success": False,
            "message": "Invalid completion note.",
        }, status=400)

    try:

        booking = get_booking(
            booking_id,
            request.user,
            {"property_manager"},
        )

        if booking.status == "completed":

            return Response({
                "success": True,
                "message": "Booking already completed.",
                "completion": serialize_completion(
                    booking
                ),
            })

        if not booking.is_paid:

            raise CompletionError(
                "Booking payment has not been verified."
            )

        service = KaskaziService()

        # Refresh remote state before confirmation.

        remote = service.get_completion_status(
            booking.external_booking_id
        )

        data = remote.get("completion")

        validate_remote(booking, data)

        if data.get("status") == "completed":

            booking = synchronize_completion(
                booking.pk,
                data,
            )

            return Response({
                "success": True,
                "message": "Completion synchronized.",
                "completion": serialize_completion(
                    booking
                ),
            })

        booking = synchronize_completion(
            booking.pk,
            data,
        )

        if not booking.can_confirm_completion:

            raise CompletionError(
                "Worker has not finished the job."
            )

        response = service.confirm_completion(
            booking_id=booking.external_booking_id,
            organization_id=booking.organization_id,
            pricing_reference=(
                booking.external_pricing_reference
            ),
            note=note.strip(),
        )

        data = response.get("completion")

        validate_remote(booking, data)

        if (
            data.get("status") != "completed"
            or data.get("earnings_released") is not True
        ):

            raise CompletionError(
                "Kaskazi has not confirmed completion."
            )

        booking = synchronize_completion(
            booking.pk,
            data,
            confirmed_by=request.user,
        )

        return Response({
            "success": True,
            "message": (
                "Maintenance completed successfully."
            ),
            "completion": serialize_completion(
                booking
            ),
        })

    except (
        CompletionError,
        KaskaziServiceError,
    ) as exc:

        return error_response(exc)
