import datetime as dt

import pytest
from django.utils import timezone

from accounts.models import Role
from bookings.models import BookingStatus
from complaints.services import file_complaint, reply_to_complaint
from core.factories import (
    BookingFactory,
    DoctorFactory,
    HospitalFactory,
    PatientFactory,
    PharmacyFactory,
    SessionFactory,
    UserFactory,
)
from dashboards.stats import bookings_per_day, system_stats
from hospitals.models import ApprovalStatus

TODAY = dt.date(2030, 3, 20)


def test_bookings_per_day_is_zero_filled_oldest_first(db):
    two_ago = SessionFactory(date=TODAY - dt.timedelta(days=2))
    today = SessionFactory(date=TODAY)
    BookingFactory.create_batch(3, session=two_ago)
    BookingFactory(session=today)
    BookingFactory(session=SessionFactory(date=TODAY - dt.timedelta(days=14)))  # outside window
    BookingFactory(session=SessionFactory(date=TODAY + dt.timedelta(days=1)))  # future

    series = bookings_per_day(days=14, today=TODAY)

    assert len(series) == 14
    assert series[0][0] == TODAY - dt.timedelta(days=13)
    assert series[-1] == (TODAY, 1)
    assert series[-3] == (TODAY - dt.timedelta(days=2), 3)
    assert [count for _, count in series].count(0) == 12


def test_bookings_per_day_leaves_out_cancelled(db):
    session = SessionFactory(date=TODAY)
    BookingFactory(session=session)
    BookingFactory(session=session, status=BookingStatus.CANCELLED)
    BookingFactory(session=session, status=BookingStatus.NO_SHOW)

    assert bookings_per_day(days=1, today=TODAY) == [(TODAY, 2)]


def test_system_stats_counts(db, admin_user):
    HospitalFactory(approval_status=ApprovalStatus.PENDING)
    HospitalFactory(approval_status=ApprovalStatus.REJECTED)
    doctor = DoctorFactory()  # its hospital is approved
    PharmacyFactory(hospital=doctor.hospital)
    today_session = SessionFactory(doctor=doctor, date=timezone.localdate())
    BookingFactory(session=today_session)
    BookingFactory(session=today_session, status=BookingStatus.CANCELLED)
    PatientFactory()
    open_one = file_complaint(doctor.user, "Help")
    reply_to_complaint(admin_user, file_complaint(doctor.user, "Done"), "Sorted")

    stats = system_stats()

    assert stats == {
        "hospitals_approved": 1,  # the doctor's; the pharmacy shares it
        "hospitals_pending": 1,
        "doctors": 1,
        "pharmacies": 1,
        "patients": 3,  # two booking patients + one more
        "bookings_today": 1,
        "open_complaints": 1,
    }
    assert open_one.replied_at is None


@pytest.fixture
def admin_user(db):
    return UserFactory(role=Role.ADMIN)


def test_admin_home_shows_cards_and_chart_data(client, admin_user):
    client.force_login(admin_user)

    response = client.get("/dashboard/admin/")

    html = response.content.decode()
    assert response.status_code == 200
    assert 'id="bookings-per-day"' in html  # json_script payload for the chart
    assert "chart-4.6.1.umd.min.js" in html
    assert "Open complaints" in html
