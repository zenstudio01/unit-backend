import os
from urllib.parse import quote
import requests
from django.conf import settings


class KaskaziServiceError(Exception):
    def __init__(self, message, status_code=502):
        super().__init__(message)
        self.status_code = status_code


class KaskaziService:
    def __init__(self):
        def config(name):
            return getattr(settings, name, None) or os.environ.get(name)
        self.base_url = (config('KASKAZI_API_URL') or '').rstrip('/')
        self.headers = {'X-Client-ID': config('KASKAZI_CLIENT_ID'), 'X-API-Key': config('KASKAZI_API_KEY'), 'Accept': 'application/json', 'Content-Type': 'application/json'}
        if not self.base_url or not all(self.headers.values()):
            raise KaskaziServiceError('Kaskazi configuration unavailable.', 503)

    def _request(self, method, path, payload=None, params=None):
        try:
            response = requests.request(method, f'{self.base_url}/integrations/unit/{path}', headers=self.headers, json=payload, params=params, timeout=30, allow_redirects=False)
        except requests.Timeout as exc:
            raise KaskaziServiceError('Kaskazi timed out. Retry the same operation to reconcile.', 504) from exc
        except requests.RequestException as exc:
            raise KaskaziServiceError('Kaskazi unavailable.', 503) from exc
        try:
            data = response.json()
        except ValueError as exc:
            raise KaskaziServiceError('Invalid Kaskazi response.') from exc
        if not 200 <= response.status_code < 300 or (isinstance(data, dict) and data.get('success') is False and not (response.status_code == 202 and isinstance(data.get('payment'), dict))):
            raise KaskaziServiceError('Kaskazi rejected the request.', response.status_code if 400 <= response.status_code < 500 else 502)
        return data

    def _booking(self, booking_id, suffix=''):
        return f'bookings/{quote(str(booking_id), safe="")}/{suffix}'

    def get_services(self, category=None):
        return self._request('GET', 'services/', params={'category': category} if category else {})

    def create_booking(self, payload):
        return self._request('POST', 'bookings/', payload=payload)

    def get_booking(self, booking_id):
        return self._request('GET', self._booking(booking_id))

    def get_applications(self, booking_id):
        return self._request('GET', self._booking(booking_id, 'applications/'))

    def select_worker(self, booking_id, application_id):
        return self._request('POST', self._booking(booking_id, 'select-worker/'), {'application_id': application_id})

    def get_messages(self, booking_id):
        return self._request('GET', self._booking(booking_id, 'messages/'))

    def send_message(self, booking_id, text):
        return self._request('POST', self._booking(booking_id, 'messages/send/'), {'text': text})

    def verify_worker(self, booking_id, qr_value):
        return self._request('POST', self._booking(booking_id, 'verify-worker/'), {'qr_value': qr_value})

    def cancel_booking(self, booking_id):
        return self._request('POST', self._booking(booking_id, 'cancel/'))

    def initialize_payment(self, booking_id, payload):
        return self._request('POST', self._booking(booking_id, 'payments/initialize/'), payload=payload)

    def verify_payment(self, booking_id, reference):
        return self._request('GET', self._booking(booking_id, f'payments/{quote(str(reference), safe="")}/verify/'))

    def get_payments(self, booking_id):
        return self._request('GET', self._booking(booking_id, 'payments/'))

    
    # =====================================================
    # GET COMPLETION STATUS
    # =====================================================

    def get_completion_status(self, booking_id):

        return self._request(
            "GET",
            self._booking(
                booking_id,
                "completion/",
            ),
        )

    # =====================================================
    # CONFIRM COMPLETION
    # =====================================================

    def confirm_completion(
        self,
        booking_id,
        organization_id,
        pricing_reference,
        note="",
    ):

        return self._request(
            "POST",
            self._booking(
                booking_id,
                "confirm-completion/",
            ),
            payload={
                "organization_id": str(
                    organization_id
                ),
                "pricing_reference": str(
                    pricing_reference
                ),
                "note": note,
            },
        )





def confirm_completion(
    self,
    booking_id,
    organization_id,
    note="",
):
    return self._request(
        "POST",
        self._booking(
            booking_id,
            "confirm-completion/",
        ),
        {
            "organization_id": organization_id,
            "inspection_confirmed": True,
            "note": note,
        },
    )
