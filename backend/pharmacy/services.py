from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from accounts.models import Role, User
from core.exceptions import DomainError, InvalidTransition, NotAllowed
from hospitals.models import Hospital
from hospitals.services import require_approved
from payments.models import Payment
from pharmacy.models import OPEN_STATUSES, Pharmacy, PharmacyRequest, RequestStatus
from prescriptions.models import Prescription


@transaction.atomic
def create_pharmacy(
    hospital: Hospital, *, email: str, password: str, name: str, phone: str
) -> Pharmacy:
    """Create a pharmacy and its login at an approved hospital (both or neither)."""
    require_approved(hospital)
    user = User.objects.create_user(email, password=password, role=Role.PHARMACY)
    return Pharmacy.objects.create(
        user=user, hospital=hospital, name=name, phone=phone, email=user.email
    )


# ---- Prescription forwarding and the pharmacy's side of a request ------------------------------


class WrongHospital(DomainError):
    code = "wrong_hospital"


class AlreadyForwarded(DomainError):
    code = "already_forwarded"
    status = 409


class InvalidAmount(DomainError):
    code = "invalid_amount"


@transaction.atomic
def forward_prescription(
    patient: User, prescription: Prescription, pharmacy: Pharmacy
) -> PharmacyRequest:
    """Send a prescription to a pharmacy at the prescribing doctor's hospital.

    Only one request per prescription may be open (pending, accepted or paid); after a rejection
    the patient can try another pharmacy. The prescription row is locked so a double tap can't
    open two requests.
    """
    prescription = (
        Prescription.objects.select_for_update()
        .select_related("booking__session__doctor")
        .get(pk=prescription.pk)
    )
    if prescription.booking.patient_id != patient.pk:
        raise NotAllowed("This isn't your prescription.")
    if pharmacy.hospital_id != prescription.booking.session.doctor.hospital_id:
        raise WrongHospital("Choose a pharmacy at the hospital where you were prescribed.")
    if prescription.pharmacy_requests.filter(status__in=OPEN_STATUSES).exists():
        raise AlreadyForwarded("This prescription is already with a pharmacy.")
    return PharmacyRequest.objects.create(prescription=prescription, pharmacy=pharmacy)


def _lock_own(pharmacy: Pharmacy, req: PharmacyRequest) -> PharmacyRequest:
    req = PharmacyRequest.objects.select_for_update().get(pk=req.pk)
    if req.pharmacy_id != pharmacy.pk:
        raise NotAllowed("This request was sent to another pharmacy.")
    return req


def _require(req: PharmacyRequest, status: str, action: str) -> None:
    if req.status != status:
        raise InvalidTransition(
            f"Only a {status} request can be {action}; this one is {req.status}."
        )


@transaction.atomic
def accept_request(pharmacy: Pharmacy, req: PharmacyRequest, amount: Decimal) -> PharmacyRequest:
    req = _lock_own(pharmacy, req)
    _require(req, RequestStatus.PENDING, "accepted")
    if amount is None or amount <= 0:
        raise InvalidAmount("The price must be more than ₹0.")
    req.status, req.amount, req.responded_at = RequestStatus.ACCEPTED, amount, timezone.now()
    req.save(update_fields=["status", "amount", "responded_at"])
    return req


@transaction.atomic
def reject_request(pharmacy: Pharmacy, req: PharmacyRequest) -> PharmacyRequest:
    req = _lock_own(pharmacy, req)
    _require(req, RequestStatus.PENDING, "rejected")
    req.status, req.responded_at = RequestStatus.REJECTED, timezone.now()
    req.save(update_fields=["status", "responded_at"])
    return req


@transaction.atomic
def mark_paid_at_counter(pharmacy: Pharmacy, req: PharmacyRequest) -> Payment:
    """The patient paid in person; record it like an app payment, with provider "counter"."""
    req = _lock_own(pharmacy, req)
    _require(req, RequestStatus.ACCEPTED, "marked paid")
    return settle_pharmacy_request(req, provider="counter")


@transaction.atomic
def mark_collected(pharmacy: Pharmacy, req: PharmacyRequest) -> PharmacyRequest:
    req = _lock_own(pharmacy, req)
    _require(req, RequestStatus.PAID, "marked collected")
    if req.collected_at:
        raise InvalidTransition("These medicines were already collected.")
    req.collected_at = timezone.now()
    req.save(update_fields=["collected_at"])
    return req


def settle_pharmacy_request(req: PharmacyRequest, *, provider: str) -> Payment:
    """Record the payment and mark the (already locked, accepted) request paid."""
    payment = Payment.objects.create(
        pharmacy_request=req,
        payer=req.prescription.booking.patient,
        amount=req.amount,
        provider=provider,
    )
    req.status, req.paid_at = RequestStatus.PAID, timezone.now()
    req.save(update_fields=["status", "paid_at"])
    return payment
