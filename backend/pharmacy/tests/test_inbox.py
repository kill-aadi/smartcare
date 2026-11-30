from decimal import Decimal

import pytest

from core.factories import PharmacyFactory, PrescriptionFactory
from pharmacy.models import RequestStatus
from pharmacy.services import forward_prescription


@pytest.fixture
def request_(db):
    prescription = PrescriptionFactory()
    pharmacy = PharmacyFactory(hospital=prescription.booking.session.doctor.hospital)
    return forward_prescription(prescription.booking.patient, prescription, pharmacy)


@pytest.fixture
def pharmacy_client(client, request_):
    client.force_login(request_.pharmacy.user)
    return client


def test_inbox_lists_the_pharmacys_requests(pharmacy_client, request_):
    html = pharmacy_client.get("/dashboard/pharmacy/").content.decode()

    assert f"/dashboard/pharmacy/requests/{request_.pk}/" in html
    assert request_.prescription.booking.patient.patient_profile.name in html


def test_request_page_shows_the_medicines(pharmacy_client, request_):
    response = pharmacy_client.get(f"/dashboard/pharmacy/requests/{request_.pk}/")

    assert response.status_code == 200
    assert "Paracetamol 500 mg" in response.content.decode()


def test_another_pharmacy_gets_404(client, request_):
    other = PharmacyFactory(hospital=request_.pharmacy.hospital)
    client.force_login(other.user)

    assert client.get(f"/dashboard/pharmacy/requests/{request_.pk}/").status_code == 404
    assert "/requests/" not in client.get("/dashboard/pharmacy/").content.decode()
    response = client.post(f"/dashboard/pharmacy/requests/{request_.pk}/accept/", {"amount": "9"})
    assert response.status_code == 404


def test_accept_with_a_price(pharmacy_client, request_):
    url = f"/dashboard/pharmacy/requests/{request_.pk}/"

    response = pharmacy_client.post(url + "accept/", {"amount": "250.00"})

    assert response.status_code == 302
    request_.refresh_from_db()
    assert (request_.status, request_.amount) == (RequestStatus.ACCEPTED, Decimal("250.00"))


def test_accept_with_zero_shows_the_error(pharmacy_client, request_):
    url = f"/dashboard/pharmacy/requests/{request_.pk}/"

    response = pharmacy_client.post(url + "accept/", {"amount": "0"}, follow=True)

    assert "more than ₹0" in response.content.decode()
    request_.refresh_from_db()
    assert request_.status == RequestStatus.PENDING


def test_reject_then_paid_at_counter_is_refused(pharmacy_client, request_):
    url = f"/dashboard/pharmacy/requests/{request_.pk}/"
    pharmacy_client.post(url + "reject/")

    response = pharmacy_client.post(url + "paid/", follow=True)

    request_.refresh_from_db()
    assert request_.status == RequestStatus.REJECTED
    assert "alert-danger" in response.content.decode()
