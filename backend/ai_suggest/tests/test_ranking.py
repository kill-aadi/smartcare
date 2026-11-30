import datetime as dt
from decimal import Decimal

import pytest
from django.utils import timezone

from ai_suggest.ranking import RANKING_WEIGHTS, rank_doctors
from bookings.models import BookingStatus
from core.factories import (
    BookingFactory,
    DoctorFactory,
    HospitalFactory,
    SessionFactory,
    SpecializationFactory,
)
from hospitals.models import ApprovalStatus

NOW = timezone.make_aware(dt.datetime(2030, 6, 10, 8, 0))  # IST
TOMORROW = dt.date(2030, 6, 11)
HERE = (10.5276, 76.2144)  # the patient


@pytest.fixture
def derm(db):
    return SpecializationFactory(name="Dermatology")


def _doctor(spec, name, *, km_north=0.0, fee="300", date=TOMORROW, start=9, session=True, **hosp):
    hospital = HospitalFactory(
        latitude=Decimal(str(round(HERE[0] + km_north / 111.0, 6))),
        longitude=Decimal(str(HERE[1])),
        **hosp,
    )
    doctor = DoctorFactory(name=name, specialization=spec, hospital=hospital)
    if session:
        SessionFactory(
            doctor=doctor,
            date=date,
            start_time=dt.time(start),
            end_time=dt.time(start + 2),
            fee=Decimal(fee),
        )
    return doctor


def _rank(**kw):
    kw.setdefault("lat", HERE[0])
    kw.setdefault("lng", HERE[1])
    return rank_doctors(["Dermatology"], now=NOW, **kw)


def test_weights_are_documented_values():
    assert RANKING_WEIGHTS == {"distance": 0.5, "soonest": 0.3, "fee": 0.2}


def test_closer_doctor_ranks_first_when_all_else_is_equal(derm):
    _doctor(derm, "Dr Far", km_north=20)
    _doctor(derm, "Dr Near", km_north=2)

    ranked = _rank()

    assert [r.doctor.name for r in ranked] == ["Dr Near", "Dr Far"]
    assert ranked[0].distance_km == pytest.approx(2, abs=0.1)
    assert ranked[0].score > ranked[1].score


def test_without_a_location_distance_is_ignored_and_weights_renormalise(derm):
    soon_cheap = _doctor(derm, "Dr A", km_north=0, fee="200", start=9)
    later_dear = _doctor(derm, "Dr B", km_north=50, fee="400", start=11)

    ranked = _rank(lat=None, lng=None)

    assert [r.doctor for r in ranked] == [soon_cheap, later_dear]
    assert ranked[0].score == pytest.approx(1.0)  # best on both remaining factors (0.6 + 0.4)
    assert ranked[1].score == pytest.approx(0.0)
    assert ranked[0].distance_km is None


def test_soonest_and_fee_split_by_their_weights(derm):
    soon_dear = _doctor(derm, "Dr Soon", fee="400", start=9)
    late_cheap = _doctor(derm, "Dr Cheap", fee="200", start=11)

    scores = {r.doctor: r.score for r in _rank(lat=None, lng=None)}

    assert scores[soon_dear] == pytest.approx(0.6)
    assert scores[late_cheap] == pytest.approx(0.4)


def test_doctor_with_no_bookable_session_ranks_last_but_appears(derm):
    _doctor(derm, "Dr Aardvark", session=False)  # alphabetically first, nearest
    full = _doctor(derm, "Dr Full", km_north=5)
    full_session = full.sessions.get()
    full_session.capacity = 1
    full_session.save()
    BookingFactory(session=full_session)
    _doctor(derm, "Dr Open", km_north=10)

    ranked = _rank()

    assert [r.doctor.name for r in ranked][0] == "Dr Open"
    no_session = {r.doctor.name: r for r in ranked if r.next_session is None}
    assert set(no_session) == {"Dr Aardvark", "Dr Full"}


def test_cancelled_bookings_free_the_seat(derm):
    doctor = _doctor(derm, "Dr Freed")
    session = doctor.sessions.get()
    session.capacity = 1
    session.save()
    BookingFactory(session=session, status=BookingStatus.CANCELLED)

    assert _rank()[0].next_session == session


def test_ended_sessions_are_not_bookable(derm):
    _doctor(derm, "Dr Yesterday", date=TOMORROW - dt.timedelta(days=2))

    assert _rank()[0].next_session is None


def test_pending_hospitals_doctors_are_excluded(derm):
    _doctor(derm, "Dr Pending", approval_status=ApprovalStatus.PENDING)
    _doctor(derm, "Dr Approved")

    assert [r.doctor.name for r in _rank()] == ["Dr Approved"]


def test_other_specialisations_are_excluded(derm):
    _doctor(SpecializationFactory(name="Neurology"), "Dr Neuro")

    assert _rank() == []


def test_limit_and_name_tiebreak(derm):
    for name in ["Dr C", "Dr A", "Dr B"]:
        _doctor(derm, name)

    assert [r.doctor.name for r in _rank(limit=2)] == ["Dr A", "Dr B"]
