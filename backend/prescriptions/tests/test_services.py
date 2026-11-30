import pytest

from bookings.models import BookingStatus
from core.exceptions import InvalidTransition, NotAllowed
from core.factories import BookingFactory, DoctorFactory
from prescriptions.models import Prescription
from prescriptions.services import AlreadyPrescribed, NoItems, write_prescription

ITEMS = [
    {
        "medicine": "Paracetamol 500 mg",
        "dosage": "1 tablet",
        "frequency": "3 times a day",
        "duration": "5 days",
    },
    {
        "medicine": "Cetirizine 10 mg",
        "dosage": "1 tablet",
        "frequency": "at night",
        "duration": "7 days",
    },
]


@pytest.fixture
def booking(db):
    return BookingFactory(session__current_token=1, token_no=1)  # the patient being seen


def _write(booking, doctor=None, items=ITEMS, **kw):
    fields = {"symptoms": "Fever and sneezing", "diagnosis": "Viral fever", **kw}
    return write_prescription(doctor or booking.session.doctor, booking, items=items, **fields)


def test_writing_a_prescription_completes_the_booking_with_its_items(booking):
    prescription = _write(booking, notes="Plenty of fluids")

    booking.refresh_from_db()
    assert booking.status == BookingStatus.COMPLETED
    assert booking.prescription == prescription
    assert [item.medicine for item in prescription.items.all()] == [
        "Paracetamol 500 mg",
        "Cetirizine 10 mg",
    ]
    assert prescription.notes == "Plenty of fluids"


def test_a_booking_gets_only_one_prescription(booking):
    _write(booking)

    with pytest.raises(AlreadyPrescribed):
        _write(booking)
    assert Prescription.objects.count() == 1


def test_another_doctor_cannot_prescribe(booking):
    with pytest.raises(NotAllowed):
        _write(booking, doctor=DoctorFactory())
    assert not Prescription.objects.exists()


@pytest.mark.parametrize(
    "status", [BookingStatus.CANCELLED, BookingStatus.NO_SHOW, BookingStatus.COMPLETED]
)
def test_only_an_active_booking_can_be_prescribed(booking, status):
    booking.status = status
    booking.save()

    with pytest.raises(InvalidTransition):
        _write(booking)


def test_a_prescription_needs_at_least_one_item(booking):
    with pytest.raises(NoItems):
        _write(booking, items=[])

    booking.refresh_from_db()
    assert booking.status == BookingStatus.BOOKED
    assert not Prescription.objects.exists()
