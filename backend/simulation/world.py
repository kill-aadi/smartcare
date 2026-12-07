"""The simulated world's settings, its virtual clock, and the patch that makes Django use it."""

import dataclasses
import datetime as dt
import math
from contextlib import contextmanager
from unittest import mock

# Upper limits for --set: far beyond any useful what-if, low enough that a run still finishes.
MAX_VALUES = {"seats": 200, "consult_minutes": 120, "demand": 200}


@dataclasses.dataclass(frozen=True)
class SimSettings:
    """Every knob of a run, with its default. ``--set key=value`` overrides any of them.

    The numbers are deliberately rough: good enough to spot problems, not a forecast.
    """

    seats: int = 20  # capacity of each session the engine creates
    consult_minutes: int = 10  # the session's avg_consult_minutes: what the patient's ETA assumes
    demand: float = 12.0  # mean patients wanting a visit, per session per day
    no_show_rate: float = 0.08  # chance a booked patient doesn't turn up (before persona factor)
    late_cancel_rate: float = 0.06  # chance a booked patient cancels before the session
    same_day_share: float = 0.25  # share of "Same-day" patients; other personas fill the rest
    pay_upfront_rate: float = 0.6  # chance a patient pays the fee in the app right after booking
    prescribe_rate: float = 0.8  # chance a consultation ends with a prescription
    forward_rate: float = 0.6  # chance a prescription is sent to the hospital's pharmacy
    pharmacy_accept_rate: float = 0.85  # chance the pharmacy prices it (otherwise rejects)
    pharmacy_pay_rate: float = 0.8  # chance the patient pays a priced pharmacy request
    collect_rate: float = 0.9  # chance a paid request is collected

    def with_overrides(self, pairs: list[str]) -> "SimSettings":
        fields = {f.name: f for f in dataclasses.fields(self)}
        changes = {}
        for pair in pairs:
            key, sep, raw = pair.partition("=")
            key = key.strip()
            if not sep:
                raise ValueError(f"'{pair}' isn't key=value, for example seats=30.")
            if key not in fields:
                raise ValueError(f"Unknown setting '{key}'. Valid keys: {', '.join(fields)}.")
            kind = int if fields[key].type in (int, "int") else float
            try:
                value = kind(raw)
            except ValueError:
                what = "a whole number" if kind is int else "a number"
                raise ValueError(f"{key} must be {what}, not '{raw}'.") from None
            if not math.isfinite(value):
                raise ValueError(f"{key} must be a finite number, not '{raw}'.")
            if key in MAX_VALUES and value > MAX_VALUES[key]:
                raise ValueError(f"{key} can be at most {MAX_VALUES[key]}.")
            if key.endswith(("_rate", "_share")) and not 0 <= value <= 1:
                raise ValueError(f"{key} is a probability: use a number from 0 to 1.")
            if key in ("seats", "consult_minutes") and value < 1:
                raise ValueError(f"{key} must be at least 1.")
            if key == "demand" and value < 0:
                raise ValueError("demand can't be negative.")
            changes[key] = value
        return dataclasses.replace(self, **changes)

    def changed_from(self, other: "SimSettings") -> dict[str, tuple]:
        return {
            f.name: (getattr(other, f.name), getattr(self, f.name))
            for f in dataclasses.fields(self)
            if getattr(other, f.name) != getattr(self, f.name)
        }


class VirtualClock:
    """Simulated time. It only moves forward."""

    def __init__(self, start: dt.datetime):
        self._now = start

    def now(self) -> dt.datetime:
        return self._now

    def advance_to(self, t: dt.datetime) -> None:
        if t > self._now:
            self._now = t


@contextmanager
def patched_now(clock: VirtualClock):
    """Make ``django.utils.timezone.now`` (and so localdate() and auto_now_add) read the clock."""
    with mock.patch("django.utils.timezone.now", clock.now):
        yield clock
