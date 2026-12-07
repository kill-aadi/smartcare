import datetime as dt

import pytest
from django.utils import timezone

from simulation.world import SimSettings, VirtualClock, patched_now

IST = timezone.get_default_timezone()


def test_defaults_are_the_documented_table():
    assert SimSettings().seats == 20
    assert SimSettings().consult_minutes == 10


def test_overrides_parse_numbers():
    s = SimSettings().with_overrides(["seats=30", "no_show_rate=0.05"])

    assert s.seats == 30 and isinstance(s.seats, int)
    assert s.no_show_rate == 0.05


def test_unknown_key_lists_valid_keys():
    with pytest.raises(ValueError, match="seats"):
        SimSettings().with_overrides(["sets=3"])


@pytest.mark.parametrize(
    "pair",
    [
        "no_show_rate=1.5",
        "seats=abc",
        "seats=0",
        "seats",
        "demand=nan",
        "demand=inf",
        "demand=1000",
        "seats=5000",
        "no_show_rate=nan",
    ],
)
def test_rate_out_of_range_and_bad_values(pair):
    with pytest.raises(ValueError):
        SimSettings().with_overrides([pair])


def test_changed_from():
    assert SimSettings(seats=30).changed_from(SimSettings()) == {"seats": (20, 30)}


def test_clock_never_goes_back():
    t = dt.datetime(2026, 1, 5, 9, tzinfo=IST)
    clock = VirtualClock(t)

    clock.advance_to(t + dt.timedelta(hours=1))
    clock.advance_to(t)

    assert clock.now() == t + dt.timedelta(hours=1)


def test_patched_now_drives_django_and_is_restored():
    t = dt.datetime(2026, 1, 5, 23, 30, tzinfo=IST)
    clock = VirtualClock(t)

    with pytest.raises(RuntimeError), patched_now(clock):
        assert timezone.now() == t
        assert timezone.localdate() == dt.date(2026, 1, 5)
        raise RuntimeError("boom")

    assert abs(timezone.now() - dt.datetime.now(dt.UTC)) < dt.timedelta(seconds=5)
