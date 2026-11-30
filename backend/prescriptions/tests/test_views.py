import pytest

from bookings.models import BookingStatus
from core.factories import BookingFactory, DoctorFactory
from prescriptions.models import Prescription


@pytest.fixture
def booking(db):
    return BookingFactory(session__current_token=1, token_no=1, description="Dry cough for a week")


@pytest.fixture
def doctor_client(client, booking):
    client.force_login(booking.session.doctor.user)
    return client


def _url(booking):
    return f"/dashboard/doctor/bookings/{booking.pk}/prescribe/"


def _post_data(rows, **fields):
    data = {
        "symptoms": "Dry cough",
        "diagnosis": "Upper respiratory infection",
        "notes": "",
        "items-TOTAL_FORMS": str(len(rows)),
        "items-INITIAL_FORMS": "0",
        "items-MIN_NUM_FORMS": "0",
        "items-MAX_NUM_FORMS": "1000",
        **fields,
    }
    for i, row in enumerate(rows):
        for key in ("medicine", "dosage", "frequency", "duration"):
            data[f"items-{i}-{key}"] = row.get(key, "")
    return data


FULL_ROW = {
    "medicine": "Cough syrup",
    "dosage": "10 ml",
    "frequency": "twice a day",
    "duration": "5 days",
}


def test_prescribe_page_shows_the_patients_complaint(doctor_client, booking):
    response = doctor_client.get(_url(booking))

    assert response.status_code == 200
    assert "Dry cough for a week" in response.content.decode()


def test_blank_extra_row_is_ignored(doctor_client, booking):
    response = doctor_client.post(_url(booking), _post_data([FULL_ROW, {}]))

    assert response.status_code == 302
    prescription = Prescription.objects.get(booking=booking)
    assert prescription.items.count() == 1
    booking.refresh_from_db()
    assert booking.status == BookingStatus.COMPLETED


def test_no_items_shows_an_error_and_saves_nothing(doctor_client, booking):
    response = doctor_client.post(_url(booking), _post_data([{}]))

    assert response.status_code == 200
    assert "at least one medicine" in response.content.decode()
    assert not Prescription.objects.exists()


def test_half_filled_row_is_an_error(doctor_client, booking):
    response = doctor_client.post(_url(booking), _post_data([{"medicine": "Cough syrup"}]))

    assert response.status_code == 200
    assert not Prescription.objects.exists()


def test_another_doctors_booking_is_404(client, booking):
    client.force_login(DoctorFactory().user)

    assert client.get(_url(booking)).status_code == 404


def test_add_item_row_returns_the_next_numbered_row(doctor_client, booking):
    response = doctor_client.get(f"{_url(booking)}item-row/?n=3")

    html = response.content.decode()
    assert response.status_code == 200
    assert 'name="items-3-medicine"' in html
    assert 'value="4"' in html  # TOTAL_FORMS bumped out of band


def test_queue_card_links_the_patient_being_seen_to_the_prescription_form(db, client):
    from django.utils import timezone

    from core.factories import SessionFactory

    session = SessionFactory(date=timezone.localdate(), current_token=1)
    serving = BookingFactory(session=session, token_no=1)
    client.force_login(session.doctor.user)

    html = client.get(f"/dashboard/doctor/sessions/{session.pk}/queue/").content.decode()

    assert f"/dashboard/doctor/bookings/{serving.pk}/prescribe/" in html
