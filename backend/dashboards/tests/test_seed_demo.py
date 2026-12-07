import datetime as dt
from io import StringIO

import pytest
from django.core.management import CommandError, call_command
from django.utils import timezone

from accounts.models import Role, User
from doctors.models import Doctor, Specialization
from hospitals.models import ApprovalStatus, Hospital
from pharmacy.models import Pharmacy

KNOWN_LOGINS = {
    "admin@smartcare.test": Role.ADMIN,
    "hospital@smartcare.test": Role.HOSPITAL,
    "pending-hospital@smartcare.test": Role.HOSPITAL,
    "doctor@smartcare.test": Role.DOCTOR,
    "pharmacy@smartcare.test": Role.PHARMACY,
    "patient@smartcare.test": Role.PATIENT,
}


def seed(*args, history="0") -> str:
    """Seed without simulated history unless asked: most tests check the hand-crafted demo."""
    out = StringIO()
    call_command("seed_demo", "--history", history, *args, stdout=out)
    return out.getvalue()


def counts():
    return {
        "users": User.objects.count(),
        "approved": Hospital.objects.approved().count(),
        "pending": Hospital.objects.filter(approval_status=ApprovalStatus.PENDING).count(),
        "rejected": Hospital.objects.filter(approval_status=ApprovalStatus.REJECTED).count(),
        "doctors": Doctor.objects.count(),
        "pharmacies": Pharmacy.objects.count(),
        "patients": User.objects.filter(role=Role.PATIENT).count(),
    }


def test_seed_creates_the_documented_demo_world(db):
    seed()

    c = counts()
    assert (c["approved"], c["pending"], c["rejected"]) == (5, 1, 1)
    assert c["pharmacies"] == 5 and c["patients"] == 10
    for hospital in Hospital.objects.approved():
        assert 3 <= hospital.doctors.count() <= 4
    covered = set(Doctor.objects.values_list("specialization__name", flat=True))
    assert covered == set(Specialization.objects.values_list("name", flat=True))


def test_every_hospital_name_is_marked_demo(db):
    seed()

    assert all("Demo" in name for name in Hospital.objects.values_list("name", flat=True))


def test_all_seeded_emails_use_the_reserved_test_domain(db):
    seed()

    assert not User.objects.exclude(email__endswith="@smartcare.test").exists()


@pytest.mark.parametrize("email,role", KNOWN_LOGINS.items())
def test_known_logins_work(db, client, email, role):
    seed()

    assert client.login(email=email, password="demo-pass-123")
    assert User.objects.get(email=email).role == role


def test_demo_doctor_and_pharmacy_share_a_hospital(db):
    seed()

    doctor = Doctor.objects.get(user__email="doctor@smartcare.test")
    pharmacy = Pharmacy.objects.get(user__email="pharmacy@smartcare.test")
    assert doctor.hospital == pharmacy.hospital
    assert doctor.hospital.user.email == "hospital@smartcare.test"


def test_second_run_changes_nothing_and_explains(db):
    seed()
    before = counts()

    output = seed()

    assert "Demo data already exists. Use --flush to recreate it." in output
    assert counts() == before


def test_flush_recreates_identically(db):
    seed()
    before = counts()
    names = list(Hospital.objects.values_list("name", flat=True))
    doctors = sorted(Doctor.objects.values_list("name", flat=True))

    seed("--flush")

    assert counts() == before
    assert list(Hospital.objects.values_list("name", flat=True)) == names
    assert sorted(Doctor.objects.values_list("name", flat=True)) == doctors


def test_flush_keeps_non_demo_users(db):
    User.objects.create_user("real.admin@example.test", password="x-pass-123")
    seed()

    seed("--flush")

    assert User.objects.filter(email="real.admin@example.test").exists()


def test_flush_removes_staff_added_to_demo_hospitals(db):
    from doctors.services import create_doctor

    seed()
    hospital = Hospital.objects.get(user__email="hospital@smartcare.test")
    create_doctor(
        hospital,
        email="me@example.test",
        password="a-long-pass-123",
        name="Dr Added",
        specialization=Specialization.objects.first(),
        qualification="MBBS",
        experience_years=1,
        gender="female",
    )

    seed("--flush")

    assert not User.objects.filter(email="me@example.test").exists()
    assert not User.objects.filter(role=Role.DOCTOR, doctor__isnull=True).exists()


# ---- Sessions and bookings (milestone 3) -------------------------------------------------------


def _demo_booking():
    from bookings.models import Booking

    return Booking.objects.select_related("session").get(
        patient__email="patient@smartcare.test", session__date=timezone.localdate()
    )


def test_demo_patient_is_waiting_in_the_demo_doctors_queue(db):
    from bookings.queue import queue_status

    seed()

    booking = _demo_booking()
    # As seen during the session: seeded after 22:00 IST the live session has already ended,
    # and an ended session correctly reports "done" (M3 review fix).
    status = queue_status(booking, now=booking.session.starts_at())
    assert booking.session.doctor.user.email == "doctor@smartcare.test"
    assert booking.session.bookings.count() == 6
    assert (status.token_no, status.current_token, status.state) == (5, 2, "waiting")
    assert status.ahead >= 1


def test_demo_queue_session_has_not_ended_yet_when_possible(db):
    seed()

    session = _demo_booking().session
    last_today = session.doctor.sessions.filter(date=session.date).last()
    assert not session.is_past() or session == last_today


def test_every_doctor_has_sessions_today_and_the_next_two_days(db):
    from bookings.models import ConsultingSession

    seed()

    today = timezone.localdate()
    for doctor in Doctor.objects.all():
        dates = set(doctor.sessions.filter(date__gte=today).values_list("date", flat=True))
        assert dates == {today + dt.timedelta(days=n) for n in range(3)}, doctor
    assert not ConsultingSession.objects.filter(
        date=today, start_time__gt=dt.time(8), end_time__lt=dt.time(22)
    ).exists()  # today's two sessions cover 08:00–22:00 between them


def test_todays_bookings_mix_paid_and_pending_with_matching_payments(db):
    from bookings.models import Booking, PaymentStatus
    from payments.models import Payment

    seed()

    today = Booking.objects.filter(session__date=timezone.localdate())
    paid = today.filter(payment_status=PaymentStatus.PAID)
    assert paid.exists()
    assert today.filter(payment_status=PaymentStatus.PENDING).exists()
    assert (
        Payment.objects.filter(booking__isnull=False).count()
        == Booking.objects.filter(payment_status=PaymentStatus.PAID).count()
    )


def test_flush_recreates_bookings(db):
    from bookings.models import Booking

    seed()
    before = Booking.objects.count()

    seed("--flush")

    assert Booking.objects.count() == before
    assert _demo_booking().token_no == 5


# ---- milestone 4: prescriptions, pharmacy requests, complaints ---------------------------------


def test_demo_patient_has_prescriptions_from_past_consultations(db):
    from prescriptions.models import Prescription

    seed()

    mine = Prescription.objects.filter(booking__patient__email="patient@smartcare.test")
    assert mine.count() >= 2
    for prescription in mine:
        assert prescription.booking.session.date < timezone.localdate()
        assert prescription.booking.status == "completed"
        assert prescription.items.exists()


def test_pharmacy_requests_cover_every_status(db):
    from pharmacy.models import PharmacyRequest, RequestStatus

    seed()

    requests = PharmacyRequest.objects.all()
    assert {r.status for r in requests} == set(RequestStatus.values)
    assert requests.filter(
        prescription__booking__patient__email="patient@smartcare.test",
        status=RequestStatus.ACCEPTED,
    ).exists()
    assert requests.filter(status=RequestStatus.PAID, collected_at__isnull=False).exists()
    for req in requests.filter(status=RequestStatus.PAID):
        assert req.payments.count() == 1


def test_demo_pharmacy_inbox_has_a_new_request(db, client):
    seed()
    client.force_login(User.objects.get(email="pharmacy@smartcare.test"))

    html = client.get("/dashboard/pharmacy/").content.decode()

    assert "New</span>" in html


def test_complaints_half_answered(db):
    from complaints.models import Complaint

    seed()

    assert Complaint.objects.count() == 4
    assert Complaint.objects.filter(replied_at__isnull=False).count() == 2
    assert {c.role for c in Complaint.objects.all()} >= {Role.PATIENT, Role.DOCTOR}


def test_admin_chart_has_past_bookings(db):
    from dashboards.stats import bookings_per_day

    seed()

    series = bookings_per_day(days=14, today=timezone.localdate())
    assert sum(1 for _, count in series[:-1] if count) >= 3


def test_flush_recreates_prescriptions_and_requests(db):
    from complaints.models import Complaint
    from pharmacy.models import PharmacyRequest
    from prescriptions.models import Prescription

    seed()
    before = (Prescription.objects.count(), PharmacyRequest.objects.count())

    seed("--flush")

    assert (Prescription.objects.count(), PharmacyRequest.objects.count()) == before
    assert Complaint.objects.count() == 4


# ---- simulated history (business simulation) ---------------------------------------------------


def _sim_users():
    return User.objects.filter(email__startswith="sim-patient-")


def _hand_crafted_snapshot():
    from bookings.models import Booking, ConsultingSession

    mine = Booking.objects.filter(patient__email="patient@smartcare.test")
    sessions = ConsultingSession.objects.filter(doctor__user__email="doctor@smartcare.test")
    return (
        sorted(mine.values_list("session__date", "token_no", "status", "payment_status")),
        sorted(sessions.values_list("date", "start_time", "current_token")),
        sorted(
            Booking.objects.filter(session__in=sessions).values_list(
                "session__date", "token_no", "status"
            )
        ),
    )


def test_history_zero_is_todays_demo(db):
    seed()

    assert not _sim_users().exists()


def test_history_adds_past_days_without_touching_hand_crafted_rows(db):
    from bookings.models import Booking

    seed()
    before = _hand_crafted_snapshot()

    seed("--flush", history="2")

    assert _hand_crafted_snapshot() == before
    today = timezone.localdate()
    for days_ago in (1, 2):
        simulated = Booking.objects.filter(
            session__date=today - dt.timedelta(days=days_ago),
            patient__email__startswith="sim-patient-",
            status="completed",
        )
        assert simulated.exists(), days_ago
        assert not simulated.filter(session__doctor__user__email="doctor@smartcare.test").exists()
    booking = _demo_booking()
    assert (booking.token_no, booking.session.current_token) == (5, 2)


def test_default_seed_includes_a_week(db):
    from bookings.models import Booking
    from complaints.models import Complaint

    out = StringIO()
    call_command("seed_demo", stdout=out)

    today = timezone.localdate()
    for days_ago in range(1, 8):
        assert Booking.objects.filter(session__date=today - dt.timedelta(days=days_ago)).exists()
    assert "7 days of simulated history" in out.getvalue()
    assert not User.objects.exclude(email__endswith="@smartcare.test").exists()
    now = dt.datetime.now(dt.UTC)
    assert abs(timezone.now() - now) < dt.timedelta(seconds=5)
    for replied in Complaint.objects.exclude(replied_at=None).values_list("replied_at", flat=True):
        assert abs(replied - now) < dt.timedelta(minutes=1)


def test_flush_removes_sim_patients(db):
    seed(history="1")
    assert _sim_users().exists()

    seed("--flush")

    assert not _sim_users().exists()


@pytest.mark.parametrize("days", ["-1", "31"])
def test_history_out_of_range_is_an_error(db, days):
    with pytest.raises(CommandError, match="history"):
        seed(history=days)
