
import os
import requests

from urllib.parse import quote
from django.conf import settings


class KaskaziServiceError(Exception):

    def __init__(
        self,
        message,
        status_code=None,
        data=None,
    ):
        super().__init__(message)

        self.status_code = status_code
        self.data = data or {}


class KaskaziService:

    def __init__(self):

        base_url = (
            getattr(settings, "KASKAZI_API_URL", None)
            or os.environ.get("KASKAZI_API_URL")
        )

        client_id = (
            getattr(settings, "KASKAZI_CLIENT_ID", None)
            or os.environ.get("KASKAZI_CLIENT_ID")
        )

        api_key = (
            getattr(settings, "KASKAZI_API_KEY", None)
            or os.environ.get("KASKAZI_API_KEY")
        )

        if not base_url:
            raise KaskaziServiceError(
                "Kaskazi API URL is not configured."
            )

        if not client_id or not api_key:
            raise KaskaziServiceError(
                "Kaskazi API credentials are not configured."
            )

        self.base_url = base_url.rstrip("/")

        self.headers = {
            "X-Client-ID": client_id,
            "X-API-Key": api_key,
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

        self.timeout = 30

    # =====================================================
    # RESPONSE HANDLER
    # =====================================================

    def _handle_response(self, response):

        try:
            data = response.json()

        except ValueError:

            raise KaskaziServiceError(
                "Kaskazi returned an invalid response.",
                status_code=response.status_code,
            )

        if not response.ok:

            message = (
                data.get("error")
                or data.get("message")
                or data.get("detail")
                or f"Kaskazi returned HTTP {response.status_code}"
            ) if isinstance(data, dict) else (
                f"Kaskazi returned HTTP {response.status_code}"
            )

            raise KaskaziServiceError(
                str(message),
                status_code=response.status_code,
                data=data,
            )

        if isinstance(data, dict):

            if data.get("success") is False:

                raise KaskaziServiceError(
                    data.get("message")
                    or data.get("error")
                    or "Kaskazi could not complete the request.",
                    status_code=response.status_code,
                    data=data,
                )

        return data

    # =====================================================
    # SHARED HTTP REQUEST
    # =====================================================

    def _request(
        self,
        method,
        endpoint,
        params=None,
        payload=None,
        idempotency_key=None,
    ):

        url = (
            f"{self.base_url}/"
            f"{endpoint.lstrip('/')}"
        )

        headers = self.headers.copy()

        if idempotency_key:
            headers["Idempotency-Key"] = str(
                idempotency_key
            )

        try:

            response = requests.request(
                method=method,
                url=url,
                headers=headers,
                params=params,
                json=payload,
                timeout=self.timeout,
                allow_redirects=False,
            )

        except requests.exceptions.Timeout as error:

            raise KaskaziServiceError(
                "Kaskazi request timed out. "
                "The operation may still be processing.",
                status_code=504,
            ) from error

        except requests.exceptions.ConnectionError as error:

            raise KaskaziServiceError(
                "Unable to connect to Kaskazi.",
                status_code=503,
            ) from error

        except requests.exceptions.RequestException as error:

            raise KaskaziServiceError(
                "Unable to communicate with Kaskazi.",
                status_code=502,
            ) from error

        if 300 <= response.status_code < 400:

            raise KaskaziServiceError(
                "Unexpected redirect from Kaskazi.",
                status_code=502,
            )

        return self._handle_response(response)

    def _booking_path(self, booking_id):

        if booking_id is None or not str(booking_id).strip():

            raise KaskaziServiceError(
                "A valid Kaskazi booking ID is required."
            )

        booking_id = quote(
            str(booking_id),
            safe="",
        )

        return (
            f"/integrations/unit/bookings/"
            f"{booking_id}/"
        )

    # =====================================================
    # SERVICES
    # =====================================================

    def get_services(self, category=None):

        params = {}

        if category:
            params["category"] = category

        return self._request(
            method="GET",
            endpoint="/integrations/unit/services/",
            params=params,
        )

    # =====================================================
    # CREATE BOOKING
    # =====================================================

    def create_booking(self, payload):

        return self._request(
            method="POST",
            endpoint="/integrations/unit/bookings/",
            payload=payload,
        )

    # =====================================================
    # BOOKING DETAILS
    # =====================================================

    def get_booking(self, booking_id):

        return self._request(
            method="GET",
            endpoint=self._booking_path(booking_id),
        )

    # =====================================================
    # WORKER APPLICATIONS
    # =====================================================

    def get_applications(self, booking_id):

        return self._request(
            method="GET",
            endpoint=(
                f"{self._booking_path(booking_id)}"
                "applications/"
            ),
        )

    # =====================================================
    # SELECT WORKER
    # =====================================================

    def select_worker(
        self,
        booking_id,
        application_id,
    ):

        if application_id is None or not str(
            application_id
        ).strip():

            raise KaskaziServiceError(
                "Application ID is required."
            )

        return self._request(
            method="POST",
            endpoint=(
                f"{self._booking_path(booking_id)}"
                "select-worker/"
            ),
            payload={
                "application_id": application_id,
            },
        )

    # =====================================================
    # MESSAGES
    # =====================================================

    def get_messages(self, booking_id):

        return self._request(
            method="GET",
            endpoint=(
                f"{self._booking_path(booking_id)}"
                "messages/"
            ),
        )

    def send_message(
        self,
        booking_id,
        text,
    ):

        text = str(text or "").strip()

        if not text:
            raise KaskaziServiceError(
                "Message cannot be empty."
            )

        return self._request(
            method="POST",
            endpoint=(
                f"{self._booking_path(booking_id)}"
                "messages/send/"
            ),
            payload={
                "text": text,
            },
        )

    # =====================================================
    # VERIFY WORKER
    # =====================================================

    def verify_worker(
        self,
        booking_id,
        qr_value,
    ):

        return self._request(
            method="POST",
            endpoint=(
                f"{self._booking_path(booking_id)}"
                "verify-worker/"
            ),
            payload={
                "qr_value": qr_value,
            },
        )

    # =====================================================
    # CANCEL BOOKING
    # =====================================================

    def cancel_booking(self, booking_id):

        return self._request(
            method="POST",
            endpoint=(
                f"{self._booking_path(booking_id)}"
                "cancel/"
            ),
        )

    # =====================================================
    # INITIALIZE JOB PAYMENT
    #
    # Proposed endpoint.
    # Must be implemented on Kaskazi backend.
    # =====================================================

    def initialize_payment(
        self,
        booking_id,
        payment_reference,
        payment_request_id,
        organization_id,
        external_quote_id,
        amount,
        phone_number,
        currency="KES",
    ):

        payload = {
            "reference": str(payment_reference),
            "payment_request_id": payment_request_id,
            "organization_id": organization_id,
            "quote_id": str(external_quote_id),
            "amount": str(amount),
            "currency": currency,
            "phone_number": phone_number,
            "payment_method": "mpesa",
        }

        return self._request(
            method="POST",
            endpoint=(
                f"{self._booking_path(booking_id)}"
                "payments/initialize/"
            ),
            payload=payload,
            idempotency_key=payment_reference,
        )

    # =====================================================
    # VERIFY JOB PAYMENT
    #
    # Proposed endpoint.
    # Must be implemented on Kaskazi backend.
    # =====================================================

    def verify_payment(
        self,
        booking_id,
        payment_reference,
    ):

        reference = quote(
            str(payment_reference),
            safe="",
        )

        return self._request(
            method="GET",
            endpoint=(
                f"{self._booking_path(booking_id)}"
                f"payments/{reference}/verify/"
            ),
        )

    # =====================================================
    # CONFIRM COMPLETED WORK
    #
    # Proposed endpoint.
    # Must be implemented on Kaskazi backend.
    # =====================================================

    def confirm_completion(
        self,
        booking_id,
        confirmation_reference,
        note="",
    ):

        return self._request(
            method="POST",
            endpoint=(
                f"{self._booking_path(booking_id)}"
                "confirm-completion/"
            ),
            payload={
                "note": note,
                "reference": str(
                    confirmation_reference
                ),
            },
            idempotency_key=confirmation_reference,
        )
