import datetime as dt
from collections import Counter

import pytest
from django.db import transaction
from django.utils import timezone

from bookings.models import Booking, BookingStatus
from core.factories import (
    BookingFactory,
    DoctorFactory,
    HospitalFactory,
    PharmacyFactory,
    SessionFactory,
)
from prescriptions.models import Prescription
from simulation.engine import run
from simulation.world import SimSettings

pytestmark = pytest.mark.django_db


@pytest.fixture
def world():
    hospital = HospitalFactory()
    PharmacyFactory(hospital=hospital)
    doctor = DoctorFactory(hospital=hospital)
    day = timezone.localdate() + dt.timedelta(days=10)
    return doctor, day


def _run(doctor, day, **kwargs):
    settings = kwargs.pop("settings", SimSettings(demand=20, seats=8))
    return run(doctors=[doctor], days=[day], settings=settings, seed=3, **kwargs)


def test_tiny_scenario_uses_the_real_rules(world):
    doctor, day = world

    result = _run(doctor, day, patient_pool=12)

    kinds = Counter(e.kind for e in result.events)
    bookings = Booking.objects.filter(session__doctor=doctor)
    assert kinds["booked"] == bookings.count() > 0
    assert kinds["turned_away"] > 0
    assert bookings.exclude(status=BookingStatus.CANCELLED).count() <= 8
    prescribed = sum(1 for e in result.events if e.kind == "finished" and e.data["prescribed"])
    assert prescribed == Prescription.objects.filter(booking__session__doctor=doctor).count()
    unseen_no_shows = sum(1 for e in result.events if e.kind == "no_show" and e.data.get("unseen"))
    assert bookings.filter(status=BookingStatus.BOOKED).count() == (
        kinds["left_unseen"] + unseen_no_shows
    )
    assert len(result.sessions) == 1


def _signature(result):
    return [(e.at, e.kind, e.session_key, e.patient) for e in result.events]


def test_same_seed_same_events(world):
    doctor, day = world
    signatures = []
    for _ in range(2):
        with transaction.atomic():
            signatures.append(_signature(_run(doctor, day)))
            transaction.set_rollback(True)

    assert signatures[0] == signatures[1]


def test_small_pool_and_double_picks_do_not_crash(world):
    doctor, day = world

    result = _run(doctor, day, patient_pool=3, settings=SimSettings(demand=10))

    kinds = Counter(e.kind for e in result.events)
    assert kinds["booked"] >= 3
    # Seats were free: a patient picked twice is not someone who "found no seat".
    assert kinds["turned_away"] == 0


def test_clock_restored_after_run(world):
    _run(*world)

    assert abs(timezone.now() - dt.datetime.now(dt.UTC)) < dt.timedelta(seconds=5)


def test_slow_doctor_leaves_patients_unseen(world):
    doctor, day = world
    SessionFactory(
        doctor=doctor, date=day, start_time=dt.time(9), end_time=dt.time(13), capacity=40
    )

    result = _run(doctor, day, settings=SimSettings(demand=40, seats=40))

    unseen = [e for e in result.events if e.kind == "left_unseen"]
    arrived = {e.patient for e in result.events if e.kind == "arrived"}
    assert unseen
    # Only patients who actually came can be left unseen, and they waited until closing.
    assert all(e.patient in arrived and e.data["waited"] > 0 for e in unseen)


def test_patients_who_never_came_are_no_shows_not_left_unseen(world):
    doctor, day = world
    SessionFactory(
        doctor=doctor, date=day, start_time=dt.time(9), end_time=dt.time(10), capacity=40
    )

    result = _run(doctor, day, settings=SimSettings(demand=40, seats=40, no_show_rate=1))

    arrived = {e.patient for e in result.events if e.kind == "arrived"}
    never_came = [e for e in result.events if e.kind == "no_show" and e.data.get("unseen")]
    left_unseen = [e for e in result.events if e.kind == "left_unseen"]
    assert never_came
    assert not any(e.patient in arrived for e in never_came)
    assert all(e.patient in arrived for e in left_unseen)
    still_booked = Booking.objects.filter(session__doctor=doctor, status=BookingStatus.BOOKED)
    assert still_booked.count() == len(never_came) + len(left_unseen)


def test_open_current_token_is_finished_not_stalled(world):
    """A token called but never closed (e.g. a watch run that stopped mid-consultation)."""
    doctor, day = world
    session = SessionFactory(
        doctor=doctor, date=day, start_time=dt.time(9), end_time=dt.time(13), current_token=1
    )
    open_booking = BookingFactory(session=session, token_no=1)

    result = _run(doctor, day)

    assert not any(e.kind == "skipped" for e in result.events)
    open_booking.refresh_from_db()
    assert open_booking.status != BookingStatus.BOOKED
    assert sum(1 for e in result.events if e.kind == "finished") > 1


def test_run_stays_fast_when_table_statistics_are_stale(db):
    """After `seed_demo --flush`, Postgres may have analysed the tables while empty; its plans for
    empty tables turn a simulated week into minutes of nested-loop scans."""
    import time
    from io import StringIO

    from django.core.management import call_command
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute("ANALYZE")  # the tables are (nearly) empty here: stale, "0 rows" stats
    call_command("seed_demo", "--history", "0", stdout=StringIO())
    started = time.monotonic()

    call_command("simulate", "--days", "1", stdout=StringIO())

    assert time.monotonic() - started < 20
