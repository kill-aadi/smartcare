from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from accounts.models import User
from bookings.models import Booking
from simulation.report import DISCLAIMER

pytestmark = pytest.mark.django_db


@pytest.fixture
def demo():
    call_command("seed_demo", "--history", "0", stdout=StringIO())


def simulate(*args) -> str:
    out = StringIO()
    call_command("simulate", *args, stdout=out)
    return out.getvalue()


def sim_patients() -> int:
    return User.objects.filter(email__startswith="sim-patient-").count()


def test_simulate_prints_report_and_rolls_back(demo):
    before = (Booking.objects.count(), sim_patients())

    output = simulate("--days", "1")

    assert DISCLAIMER in output and "Findings" in output
    assert (Booking.objects.count(), sim_patients()) == before


def test_keep_keeps_and_second_keep_reuses_patients(demo):
    start = Booking.objects.count()

    simulate("--days", "1", "--keep")
    after_first = Booking.objects.count()
    simulate("--days", "1", "--keep", "--start", "2099-01-05")

    assert start < after_first < Booking.objects.count()
    assert sim_patients() == 200


def test_fast_run_starting_today_never_touches_the_demo_doctor(demo):
    from django.utils import timezone

    from bookings.models import ConsultingSession

    sessions = ConsultingSession.objects.filter(doctor__user__email="doctor@smartcare.test")
    snapshot = lambda: (  # noqa: E731
        sorted(sessions.values_list("pk", "current_token")),
        sorted(Booking.objects.filter(session__in=sessions).values_list("pk", "status")),
    )
    before = snapshot()

    simulate("--days", "1", "--start", str(timezone.localdate()), "--keep")

    assert snapshot() == before


def test_keep_warns_that_synthetic_bookings_hold_real_seats(demo):
    output = simulate("--days", "1", "--start", "2099-01-05", "--keep")

    assert "2099-01-05" in output
    assert "hold seats" in output
    assert "seed_demo --flush" in output


def test_keep_help_mentions_the_seats(demo):
    from django.core.management import load_command_class

    parser = load_command_class("simulation", "simulate").create_parser("manage.py", "simulate")

    assert "hold seats" in " ".join(parser.format_help().split())


def test_compare_shows_both_columns(demo):
    output = simulate("--days", "1", "--set", "seats=30", "--compare")

    assert "Baseline" in output and "Variant" in output
    assert "seats: 20 → 30" in output


def test_out_writes_markdown(demo, tmp_path):
    path = tmp_path / "report.md"

    simulate("--days", "1", "--out", str(path))

    text = path.read_text()
    assert text.startswith("# ") and "| " in text


def test_same_seed_same_report(demo):
    assert simulate("--days", "1") == simulate("--days", "1")


def test_empty_database_says_to_seed_first(db):
    with pytest.raises(CommandError, match="seed_demo"):
        simulate()


@pytest.mark.parametrize(
    "args,message",
    [
        (["--set", "sets=3"], "Unknown setting"),
        (["--set", "seats=abc"], "seats must be"),
        (["--compare"], "--compare needs"),
        (["--compare", "--keep", "--set", "seats=3"], "--keep"),
        (["--days", "0"], "--days"),
        (["--days", "15"], "--days"),
    ],
)
def test_bad_arguments_are_friendly(demo, args, message):
    with pytest.raises(CommandError, match=message):
        simulate(*args)


# ---- --watch -------------------------------------------------------------------------------------


def _at_today(hour):
    import datetime as dt

    from django.utils import timezone

    from simulation.world import VirtualClock

    return VirtualClock(
        dt.datetime.combine(
            timezone.localdate(), dt.time(hour), tzinfo=timezone.get_default_timezone()
        )
    )


def test_watch_moves_other_doctors_queues_and_keeps_results(demo):
    from bookings.models import ConsultingSession
    from simulation.world import patched_now

    today = _at_today(10).now().date()
    todays = ConsultingSession.objects.filter(date=today)
    demo_doctor = list(
        todays.filter(doctor__user__email="doctor@smartcare.test").values_list(
            "pk", "current_token"
        )
    )

    with patched_now(_at_today(10)):
        output = simulate("--watch", "--minutes", "30", "--pace", "0")

    assert "called token" in output and DISCLAIMER in output
    moved = todays.exclude(doctor__user__email="doctor@smartcare.test").filter(current_token__gt=0)
    assert moved.exists()
    assert (
        list(
            todays.filter(doctor__user__email="doctor@smartcare.test").values_list(
                "pk", "current_token"
            )
        )
        == demo_doctor
    )


@pytest.mark.parametrize(
    "extra",
    [["--set", "seats=3"], ["--compare"], ["--keep"], ["--days", "2"], ["--start", "2099-01-05"]],
)
def test_watch_refuses_other_flags(demo, extra):
    with pytest.raises(CommandError, match="isn.t used with --watch"):
        simulate("--watch", *extra)


def test_watch_outside_hours(demo):
    from simulation.world import patched_now

    with patched_now(_at_today(23)), pytest.raises(CommandError, match="No session is open"):
        simulate("--watch", "--pace", "0")


def test_watch_on_an_empty_database_says_to_seed_first(db):
    with pytest.raises(CommandError, match="seed_demo"):
        simulate("--watch", "--pace", "0")


def test_rolled_back_run_leaves_planner_estimates_matching_the_data(demo):
    """ANALYZE's row estimates aren't rolled back with the data; the command refreshes them."""
    from django.db import connection

    simulate("--days", "1")

    with connection.cursor() as cursor:
        cursor.execute("SELECT reltuples FROM pg_class WHERE relname = 'bookings_booking'")
        estimate = cursor.fetchone()[0]
    actual = Booking.objects.count()
    assert abs(estimate - actual) <= max(5, actual * 0.02), (estimate, actual)
