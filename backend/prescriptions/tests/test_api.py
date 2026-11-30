import pytest
from rest_framework.test import APIClient

from core.factories import PatientFactory, PharmacyFactory, PrescriptionFactory
from pharmacy.services import forward_prescription


def _api(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def prescription(db):
    return PrescriptionFactory(notes="Rest well")


@pytest.fixture
def api(prescription):
    return _api(prescription.booking.patient)


def test_list_shows_own_prescriptions_with_items_and_requests(api, prescription):
    pharmacy = PharmacyFactory(hospital=prescription.booking.session.doctor.hospital)
    forward_prescription(prescription.booking.patient, prescription, pharmacy)
    PrescriptionFactory()  # someone else's

    response = api.get("/api/prescriptions/")

    assert response.status_code == 200
    rows = response.json()
    assert [row["id"] for row in rows] == [prescription.pk]
    row = rows[0]
    doctor = prescription.booking.session.doctor
    assert row["booking_id"] == prescription.booking_id
    assert row["doctor"] == {
        "id": doctor.pk,
        "name": doctor.name,
        "specialization": {"id": doctor.specialization_id, "name": doctor.specialization.name},
    }
    assert row["hospital"] == {"id": doctor.hospital_id, "name": doctor.hospital.name}
    assert (row["diagnosis"], row["notes"]) == ("Viral fever", "Rest well")
    assert row["items"] == [
        {
            "medicine": "Paracetamol 500 mg",
            "dosage": "1 tablet",
            "frequency": "3 times a day",
            "duration": "5 days",
        }
    ]
    assert row["requests"] == [
        {
            "id": prescription.pharmacy_requests.get().pk,
            "pharmacy": {"id": pharmacy.pk, "name": pharmacy.name},
            "status": "pending",
            "amount": None,
        }
    ]


def test_detail_of_own_prescription(api, prescription):
    response = api.get(f"/api/prescriptions/{prescription.pk}/")

    assert response.status_code == 200
    assert response.json()["symptoms"] == "Fever and body ache"


def test_another_patients_prescription_is_404(prescription):
    response = _api(PatientFactory()).get(f"/api/prescriptions/{prescription.pk}/")

    assert response.status_code == 404


def test_booking_says_it_has_a_prescription(api, prescription):
    response = api.get(f"/api/bookings/{prescription.booking_id}/")

    assert response.json()["has_prescription"] is True


def test_staff_cannot_use_the_prescription_api(prescription):
    doctor_user = prescription.booking.session.doctor.user

    assert _api(doctor_user).get("/api/prescriptions/").status_code == 403
