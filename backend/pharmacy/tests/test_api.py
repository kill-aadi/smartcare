from decimal import Decimal

import pytest
from rest_framework.test import APIClient

from core.factories import PatientFactory, PharmacyFactory, PrescriptionFactory
from pharmacy.models import PharmacyRequest
from pharmacy.services import accept_request, forward_prescription


def _api(user):
    client = APIClient()
    client.force_authenticate(user)
    return client


@pytest.fixture
def prescription(db):
    return PrescriptionFactory()


@pytest.fixture
def patient(prescription):
    return prescription.booking.patient


@pytest.fixture
def api(patient):
    return _api(patient)


@pytest.fixture
def pharmacy(prescription):
    return PharmacyFactory(hospital=prescription.booking.session.doctor.hospital)


@pytest.fixture
def request_(patient, prescription, pharmacy):
    return forward_prescription(patient, prescription, pharmacy)


def test_forward_creates_a_pending_request(api, prescription, pharmacy):
    response = api.post(
        "/api/pharmacy-requests/", {"prescription": prescription.pk, "pharmacy": pharmacy.pk}
    )

    assert response.status_code == 201
    body = response.json()
    req = PharmacyRequest.objects.get()
    assert body["id"] == req.pk
    assert body["prescription_id"] == prescription.pk
    assert body["pharmacy"] == {"id": pharmacy.pk, "name": pharmacy.name, "phone": pharmacy.phone}
    assert (body["status"], body["amount"]) == ("pending", None)
    assert set(body) >= {"created_at", "responded_at", "paid_at", "collected_at"}


def test_forward_to_another_hospitals_pharmacy_is_400(api, prescription):
    response = api.post(
        "/api/pharmacy-requests/",
        {"prescription": prescription.pk, "pharmacy": PharmacyFactory().pk},
    )

    assert response.status_code == 400
    assert response.json()["code"] == "wrong_hospital"


def test_forward_twice_is_409(api, prescription, pharmacy, request_):
    response = api.post(
        "/api/pharmacy-requests/", {"prescription": prescription.pk, "pharmacy": pharmacy.pk}
    )

    assert response.status_code == 409
    assert response.json()["code"] == "already_forwarded"


def test_forward_someone_elses_prescription_is_404(prescription, pharmacy):
    response = _api(PatientFactory()).post(
        "/api/pharmacy-requests/", {"prescription": prescription.pk, "pharmacy": pharmacy.pk}
    )

    assert response.status_code == 404
    assert not PharmacyRequest.objects.exists()


def test_forward_to_a_missing_pharmacy_is_404(api, prescription):
    response = api.post(
        "/api/pharmacy-requests/", {"prescription": prescription.pk, "pharmacy": 999999}
    )

    assert response.status_code == 404


def test_list_and_detail_show_only_own_requests(api, request_):
    other = PrescriptionFactory()
    forward_prescription(
        other.booking.patient,
        other,
        PharmacyFactory(hospital=other.booking.session.doctor.hospital),
    )

    rows = api.get("/api/pharmacy-requests/").json()

    assert [row["id"] for row in rows] == [request_.pk]
    assert api.get(f"/api/pharmacy-requests/{request_.pk}/").status_code == 200


def test_another_patients_request_is_404(request_):
    stranger = _api(PatientFactory())

    assert stranger.get(f"/api/pharmacy-requests/{request_.pk}/").status_code == 404
    assert stranger.post(f"/api/pharmacy-requests/{request_.pk}/pay/").status_code == 404


def test_pay_before_the_pharmacy_accepts_is_400(api, request_):
    response = api.post(f"/api/pharmacy-requests/{request_.pk}/pay/")

    assert response.status_code == 400
    assert response.json()["code"] == "invalid_transition"


def test_pay_an_accepted_request(api, pharmacy, request_):
    accept_request(pharmacy, request_, Decimal("250"))

    response = api.post(f"/api/pharmacy-requests/{request_.pk}/pay/")

    assert response.status_code == 200
    body = response.json()
    assert body["reference"].startswith("SIM-")
    assert (body["amount"], body["provider"]) == ("250.00", "simulated")
    assert api.post(f"/api/pharmacy-requests/{request_.pk}/pay/").status_code == 409
