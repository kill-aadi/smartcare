from decimal import Decimal

import pytest
from django.db import IntegrityError

from core.exceptions import AlreadyPaid, InvalidTransition, NotAllowed
from core.factories import PatientFactory, PharmacyFactory, PrescriptionFactory
from payments.models import Payment
from payments.services import pay_pharmacy_request
from pharmacy.models import PharmacyRequest, RequestStatus
from pharmacy.services import (
    AlreadyForwarded,
    InvalidAmount,
    WrongHospital,
    accept_request,
    forward_prescription,
    mark_collected,
    mark_paid_at_counter,
    reject_request,
)


@pytest.fixture
def prescription(db):
    return PrescriptionFactory()


@pytest.fixture
def patient(prescription):
    return prescription.booking.patient


def _pharmacy_for(prescription):
    return PharmacyFactory(hospital=prescription.booking.session.doctor.hospital)


@pytest.fixture
def pharmacy(prescription):
    return _pharmacy_for(prescription)


@pytest.fixture
def request_(patient, prescription, pharmacy):
    return forward_prescription(patient, prescription, pharmacy)


def test_forward_accept_pay_collect(patient, prescription, pharmacy):
    req = forward_prescription(patient, prescription, pharmacy)
    assert req.status == RequestStatus.PENDING

    req = accept_request(pharmacy, req, Decimal("250"))
    assert (req.status, req.amount) == (RequestStatus.ACCEPTED, Decimal("250"))
    assert req.responded_at is not None

    payment = pay_pharmacy_request(patient, req)
    req.refresh_from_db()
    assert req.status == RequestStatus.PAID and req.paid_at is not None
    assert (payment.pharmacy_request, payment.booking, payment.payer) == (req, None, patient)
    assert payment.amount == Decimal("250") and payment.provider == "simulated"

    req = mark_collected(pharmacy, req)
    assert req.collected_at is not None


def test_pharmacy_at_another_hospital_is_refused(patient, prescription):
    with pytest.raises(WrongHospital):
        forward_prescription(patient, prescription, PharmacyFactory())


def test_only_the_patient_can_forward_their_prescription(prescription, pharmacy):
    with pytest.raises(NotAllowed):
        forward_prescription(PatientFactory(), prescription, pharmacy)


def test_forwarding_twice_is_refused(patient, prescription, pharmacy, request_):
    with pytest.raises(AlreadyForwarded):
        forward_prescription(patient, prescription, _pharmacy_for(prescription))


def test_after_a_rejection_the_patient_can_try_another_pharmacy(
    patient, prescription, pharmacy, request_
):
    reject_request(pharmacy, request_)
    other = _pharmacy_for(prescription)

    second = forward_prescription(patient, prescription, other)

    assert second.pharmacy == other
    assert request_.__class__.objects.get(pk=request_.pk).status == RequestStatus.REJECTED


@pytest.mark.parametrize("amount", ["0", "-5"])
def test_accepting_needs_a_positive_amount(pharmacy, request_, amount):
    with pytest.raises(InvalidAmount):
        accept_request(pharmacy, request_, Decimal(amount))


def test_only_pending_requests_can_be_accepted_or_rejected(pharmacy, request_):
    reject_request(pharmacy, request_)

    with pytest.raises(InvalidTransition):
        accept_request(pharmacy, request_, Decimal("100"))
    with pytest.raises(InvalidTransition):
        reject_request(pharmacy, request_)


def test_another_pharmacy_cannot_act_on_the_request(prescription, request_):
    with pytest.raises(NotAllowed):
        accept_request(_pharmacy_for(prescription), request_, Decimal("100"))


def test_paying_twice_is_refused(patient, pharmacy, request_):
    accept_request(pharmacy, request_, Decimal("250"))
    pay_pharmacy_request(patient, request_)

    with pytest.raises(AlreadyPaid):
        pay_pharmacy_request(patient, request_)
    assert Payment.objects.filter(pharmacy_request=request_).count() == 1


def test_cannot_pay_before_the_pharmacy_accepts(patient, request_):
    with pytest.raises(InvalidTransition):
        pay_pharmacy_request(patient, request_)


def test_paid_at_the_counter_records_a_payment_from_the_patient(patient, pharmacy, request_):
    accept_request(pharmacy, request_, Decimal("120.50"))

    payment = mark_paid_at_counter(pharmacy, request_)

    request_.refresh_from_db()
    assert request_.status == RequestStatus.PAID
    assert (payment.payer, payment.amount, payment.provider) == (
        patient,
        Decimal("120.50"),
        "counter",
    )


def test_collected_only_after_payment_and_only_once(pharmacy, request_):
    with pytest.raises(InvalidTransition):
        mark_collected(pharmacy, request_)
    accept_request(pharmacy, request_, Decimal("80"))
    mark_paid_at_counter(pharmacy, request_)
    mark_collected(pharmacy, request_)

    with pytest.raises(InvalidTransition):
        mark_collected(pharmacy, request_)


def test_database_allows_one_open_request_per_prescription(prescription, pharmacy, request_):
    with pytest.raises(IntegrityError):
        PharmacyRequest.objects.create(prescription=prescription, pharmacy=pharmacy)


def test_payment_must_have_exactly_one_target(patient, request_):
    with pytest.raises(IntegrityError):
        Payment.objects.create(
            booking=request_.prescription.booking,
            pharmacy_request=request_,
            payer=patient,
            amount=Decimal("1"),
        )


def test_payment_without_a_target_is_refused(patient):
    with pytest.raises(IntegrityError):
        Payment.objects.create(payer=patient, amount=Decimal("1"))
