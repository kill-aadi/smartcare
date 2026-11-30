"""Writing prescriptions. Saving one is what closes the consultation (booking -> completed)."""

from django.db import transaction

from bookings.models import Booking, BookingStatus
from core.exceptions import DomainError, InvalidTransition, NotAllowed
from doctors.models import Doctor
from prescriptions.models import Prescription, PrescriptionItem


class AlreadyPrescribed(DomainError):
    code = "already_prescribed"
    status = 409


class NoItems(DomainError):
    code = "no_items"


ITEM_FIELDS = ("medicine", "dosage", "frequency", "duration")


@transaction.atomic
def write_prescription(
    doctor: Doctor,
    booking: Booking,
    *,
    symptoms: str,
    diagnosis: str,
    notes: str = "",
    items: list[dict[str, str]],
) -> Prescription:
    """Create the prescription and its items, and mark the booking completed, all or nothing.

    The booking row is locked, so a double-submitted form gets ``AlreadyPrescribed`` the second
    time instead of a database error.
    """
    booking = Booking.objects.select_for_update().select_related("session").get(pk=booking.pk)
    if booking.session.doctor_id != doctor.pk:
        raise NotAllowed("This isn't one of your patients.")
    if Prescription.objects.filter(booking=booking).exists():
        raise AlreadyPrescribed("This consultation already has a prescription.")
    if booking.status != BookingStatus.BOOKED:
        raise InvalidTransition(
            f"This booking is {booking.get_status_display().lower()}; it can't be prescribed."
        )
    if booking.token_no > booking.session.current_token:  # same rule as complete / no-show
        raise InvalidTransition("This token hasn't been called yet.")
    if not items:
        raise NoItems("Add at least one medicine.")

    prescription = Prescription.objects.create(
        booking=booking, symptoms=symptoms, diagnosis=diagnosis, notes=notes
    )
    PrescriptionItem.objects.bulk_create(
        PrescriptionItem(prescription=prescription, **{key: item[key] for key in ITEM_FIELDS})
        for item in items
    )
    booking.status = BookingStatus.COMPLETED
    booking.save(update_fields=["status"])
    return prescription
