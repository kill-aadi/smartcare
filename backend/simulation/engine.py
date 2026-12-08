"""The event loop: synthetic patients and doctors act on a virtual clock through the real services.

Nothing here sets a status, a token or a payment flag by hand: every change goes through the same
service functions the app and dashboards use, so the simulation can't drift from the real rules.
SmartCare doesn't store when a patient arrived or was called, so the engine keeps its own log.
"""

import datetime as dt
import heapq
import itertools
import random
import time
from collections import defaultdict
from dataclasses import dataclass, field
from decimal import Decimal

from django.db import connection
from django.utils import timezone

from bookings.models import Booking, BookingStatus, ConsultingSession
from bookings.queue import call_next, complete_booking, mark_no_show, queue_status
from bookings.services import (
    AlreadyBooked,
    SessionFull,
    SessionInPast,
    book_session,
    cancel_booking,
    create_session,
)
from core.exceptions import DomainError
from dashboards.management.commands.seed_demo import (
    COMPLAINTS,
    DIAGNOSES,
    FEES,
    LATER_SLOTS,
    MEDICINES,
)
from doctors.models import Doctor
from payments.services import pay_booking, pay_pharmacy_request
from pharmacy.services import accept_request, forward_prescription, mark_collected, reject_request
from prescriptions.services import write_prescription
from simulation.agents import (
    GP,
    PERSONA_TRAITS,
    SPECIALITY_WEIGHT_GP,
    SimPatient,
    assign_personas,
    consult_minutes,
    doctor_pace,
    ensure_patients,
    rank_sessions,
)
from simulation.world import SimSettings, VirtualClock, patched_now

IST = timezone.get_default_timezone()
IDLE_POLL = dt.timedelta(minutes=5)  # a doctor with an empty queue checks again this often
NO_SHOW_WAIT = dt.timedelta(minutes=2)  # how long a doctor waits before marking a no-show
PATIENT_RETRIES = 10  # tries to find a patient not already booked in the wanted sessions
# Tables a run fills. Their planner statistics are refreshed as they grow: after `seed_demo --flush`
# (or in tests, where every row is rolled back) Postgres may believe they're empty and pick plans
# that make a simulated week take minutes instead of seconds.
BUSY_TABLES = (
    "accounts_user",
    "accounts_patientprofile",
    "bookings_consultingsession",
    "bookings_booking",
    "payments_payment",
    "prescriptions_prescription",
    "prescriptions_prescriptionitem",
    "pharmacy_pharmacyrequest",
)


@dataclass(frozen=True)
class Event:
    at: dt.datetime
    kind: str
    session_key: str | None
    patient: str | None
    data: dict = field(default_factory=dict)


@dataclass(frozen=True)
class SessionFacts:
    key: str
    date: dt.date
    start: dt.datetime
    end: dt.datetime
    capacity: int
    fee: Decimal
    avg_consult_minutes: int


@dataclass
class RunResult:
    settings: SimSettings
    seed: int
    first_day: dt.date
    last_day: dt.date
    events: list[Event]
    sessions: dict[str, SessionFacts]


@dataclass
class _Visit:
    """What the engine knows about one booking that SmartCare doesn't store."""

    label: str
    patient: SimPatient | None
    arrival: dt.datetime | None = None
    no_show: bool = False


def run(
    *,
    doctors: list[Doctor],
    days: list[dt.date],
    settings: SimSettings,
    seed: int,
    patient_pool: int = 200,
    start: dt.datetime | None = None,
    end: dt.datetime | None = None,
    pace: float = 0.0,
    on_event=None,
) -> RunResult:
    """Play ``days`` for ``doctors``. ``start``/``end`` limit the time played; ``pace`` is the
    number of real seconds slept per virtual minute (0 = as fast as possible); ``on_event`` is
    called with each Event as it happens (watch mode prints them)."""
    run_ = _Run(doctors, sorted(days), settings, seed, patient_pool, start, end, pace)
    run_.on_event = on_event
    return run_.go()


def refresh_planner_stats() -> None:
    """Re-count the busy tables for the Postgres planner (see BUSY_TABLES).

    Also call it after rolling a run back: the estimates ANALYZE wrote during the run are not
    rolled back with the rows, so the planner would keep believing they exist.
    """
    if connection.vendor != "postgresql":
        return
    with connection.cursor() as cursor:
        cursor.execute(f"ANALYZE {', '.join(BUSY_TABLES)}")


def _at(day: dt.date, t: dt.time) -> dt.datetime:
    return dt.datetime.combine(day, t, tzinfo=IST)


def _minutes(delta: dt.timedelta) -> int:
    return round(delta.total_seconds() / 60)


class _Run:
    def __init__(self, doctors, days, settings, seed, patient_pool, start, end, pace):
        self.doctors = sorted(doctors, key=lambda d: d.pk)
        self.days = days
        self.settings = settings
        self.seed = seed
        self.rng = random.Random(seed)
        self.patient_pool = patient_pool
        self.start = start or _at(days[0] - dt.timedelta(days=3), dt.time(7))
        self.end = end or _at(days[-1] + dt.timedelta(days=1), dt.time(0))
        self.pace = pace
        self.on_event = None
        self.clock = VirtualClock(self.start)
        self.queue: list = []
        self.seq = itertools.count()
        self.events: list[Event] = []
        self.facts: dict[str, SessionFacts] = {}
        self.keys: dict[int, str] = {}
        self.visits: dict[int, _Visit] = {}
        self.pending_bookings: dict[dt.date, int] = defaultdict(int)
        self.pharmacies: dict[int, object] = {}

    # ---- plumbing -----------------------------------------------------------------------------

    def at(self, when: dt.datetime, fn, *args) -> None:
        heapq.heappush(self.queue, (when, next(self.seq), fn, args))

    def log(self, kind, session=None, label=None, **data) -> None:
        key = self.keys.get(session.pk) if session is not None else None
        event = Event(self.clock.now(), kind, key, label, data)
        self.events.append(event)
        if self.on_event:
            self.on_event(event)

    def go(self) -> RunResult:
        with patched_now(self.clock):
            self.paces = {d.pk: doctor_pace(self.rng) for d in self.doctors}
            sessions = self._sessions()
            self._patients()
            for day in self.days:
                self._plan_demand(day, [s for s in sessions if s.date == day])
            self._refresh_stats()
            for day in self.days:
                self.at(_at(day, dt.time(0)), self._refresh_stats)
            for session in sessions:
                self._register_existing(session)
                if session.ends_at() > self.start:
                    self.at(max(session.starts_at(), self.start), self._doctor_step, session)
            while self.queue:
                when, _, fn, args = heapq.heappop(self.queue)
                if when > self.end:
                    continue
                if self.pace and when > self.clock.now():
                    time.sleep(_minutes(when - self.clock.now()) * self.pace)
                self.clock.advance_to(when)
                try:
                    fn(*args)
                except DomainError as exc:
                    self.log("skipped", data_code=exc.code)
        return RunResult(
            self.settings, self.seed, self.days[0], self.days[-1], self.events, self.facts
        )

    @staticmethod
    def _refresh_stats() -> None:
        refresh_planner_stats()

    # ---- the world ----------------------------------------------------------------------------

    def _sessions(self) -> list[ConsultingSession]:
        sessions = []
        for doctor in self.doctors:
            for day in self.days:
                existing = list(doctor.sessions.filter(date=day))
                if not existing:
                    start, end = LATER_SLOTS[day.toordinal() % 2]
                    existing = [
                        create_session(
                            doctor,
                            date=day,
                            start_time=start,
                            end_time=end,
                            fee=self.rng.choice(FEES),
                            capacity=self.settings.seats,
                            avg_consult_minutes=self.settings.consult_minutes,
                            now=self.clock.now(),
                        )
                    ]
                for s in existing:
                    s.doctor = doctor  # share the loaded doctor (hospital, speciality)
                    key = f"{doctor.name} {s.date} {s.start_time:%H:%M}"
                    self.keys[s.pk] = key
                    self.facts[key] = SessionFacts(
                        key,
                        s.date,
                        s.starts_at(),
                        s.ends_at(),
                        s.capacity,
                        s.fee,
                        s.avg_consult_minutes,
                    )
                sessions.extend(existing)
        return sessions

    def _patients(self) -> None:
        hospitals = {d.hospital for d in self.doctors}
        self.place_coords = {
            h.place: (float(h.latitude), float(h.longitude))
            for h in sorted(hospitals, key=lambda h: h.pk)
        }
        users = ensure_patients(self.patient_pool, sorted(self.place_coords))
        self.patients = assign_personas(users, self.rng, self.settings)

    def _register_existing(self, session) -> None:
        """Bookings made before the run (demo data) are patients who turn up on time."""
        for booking in session.bookings.filter(status=BookingStatus.BOOKED):
            self.visits[booking.pk] = _Visit("demo", None, arrival=session.starts_at())

    # ---- patients -----------------------------------------------------------------------------

    def _plan_demand(self, day, sessions) -> None:
        if not sessions:
            return
        demand = self.settings.demand
        wanted = round(max(0.0, self.rng.gauss(demand, demand * 0.3))) * len(sessions)
        by_speciality = defaultdict(list)
        for s in sessions:
            by_speciality[s.doctor.specialization.name].append(s)
        others = sorted(name for name in by_speciality if name != GP)
        first_start = min(s.starts_at() for s in sessions)
        for _ in range(wanted):
            if GP in by_speciality and (not others or self.rng.random() < SPECIALITY_WEIGHT_GP):
                speciality = GP
            else:
                speciality = self.rng.choice(others)
            patient = self.rng.choice(self.patients)
            low, high = PERSONA_TRAITS[patient.persona].days_ahead
            ahead = self.rng.randint(low, high)
            if ahead:
                when = _at(day - dt.timedelta(days=ahead), dt.time(9))
                when += dt.timedelta(minutes=self.rng.randint(0, 11 * 60))
            else:
                window = max(1, _minutes(first_start - _at(day, dt.time(7))) - 1)
                when = _at(day, dt.time(7)) + dt.timedelta(minutes=self.rng.randint(0, window))
            if when < self.start:
                when = self.start + dt.timedelta(minutes=self.rng.randint(0, 30))
            self.pending_bookings[day] += 1
            self.at(when, self._book, patient, by_speciality[speciality], day)

    def _book(self, patient: SimPatient, candidates, day) -> None:
        self.pending_bookings[day] -= 1
        # Someone already booked in these sessions doesn't book again: pick another patient, so
        # "turned away" only ever means "no seat".
        candidate_ids = [s.pk for s in candidates]
        for _ in range(PATIENT_RETRIES):
            already = (
                Booking.objects.filter(session_id__in=candidate_ids, patient=patient.user)
                .exclude(status=BookingStatus.CANCELLED)
                .exists()
            )
            if not already:
                break
            patient = self.rng.choice(self.patients)
        else:
            self.log("no_free_patient", candidates[0])
            return
        label = patient.user.email.split("@")[0]
        ranked = rank_sessions(patient, candidates, self.rng, self.place_coords)
        for session in ranked:
            try:
                booking = book_session(
                    patient.user,
                    session.pk,
                    self.rng.choice(COMPLAINTS),
                    now=self.clock.now(),
                )
            except (SessionFull, SessionInPast, AlreadyBooked):
                continue
            break
        else:
            self.log("turned_away", ranked[0], label, fee=ranked[0].fee)
            return
        self.log("booked", session, label, token=booking.token_no)
        if self.rng.random() < self.settings.pay_upfront_rate:
            pay_booking(patient.user, booking)
        traits = PERSONA_TRAITS[patient.persona]
        now, starts = self.clock.now(), session.starts_at()
        visit = _Visit(label, patient)
        visit.no_show = self.rng.random() < self.settings.no_show_rate * traits.no_show_mult
        cancels = self.rng.random() < self.settings.late_cancel_rate * traits.cancel_mult
        self.visits[booking.pk] = visit
        if cancels and now < starts:
            delay = (starts - now) * self.rng.random()
            self.at(now + max(delay, dt.timedelta(minutes=1)), self._cancel, visit, booking)
        elif not visit.no_show:
            visit.arrival = max(starts + dt.timedelta(minutes=self.rng.randint(0, 20)), now)
            self.at(visit.arrival, self._arrive, visit, booking)

    def _cancel(self, visit, booking) -> None:
        cancel_booking(visit.patient.user, booking, now=self.clock.now())
        self.log("cancelled", booking.session, visit.label)

    def _arrive(self, visit, booking) -> None:
        booking = Booking.objects.select_related("session").get(pk=booking.pk)
        if booking.status != BookingStatus.BOOKED:
            return
        status = queue_status(booking, now=self.clock.now())
        self.log("arrived", booking.session, visit.label, eta=status.eta_minutes)

    # ---- doctors ------------------------------------------------------------------------------

    def _doctor_step(self, session) -> None:
        now = self.clock.now()
        if now >= session.ends_at():
            self._close(session, now)
            return
        session.refresh_from_db(fields=["current_token"])
        in_progress = session.bookings.filter(
            token_no=session.current_token, status=BookingStatus.BOOKED
        ).exists()
        if in_progress:  # called before this run (e.g. a watch run stopped mid-consultation)
            token = session.current_token
        else:
            token = call_next(session.doctor, session, today=session.date)
        if token is None:
            if self.pending_bookings[session.date] > 0 or now < session.starts_at():
                self.at(now + IDLE_POLL, self._doctor_step, session)
            else:
                self.at(session.ends_at(), self._doctor_step, session)
            return
        booking = session.bookings.get(token_no=token)
        visit = self.visits.get(booking.pk) or _Visit("demo", None, arrival=session.starts_at())
        self.log("called", session, visit.label, token=token)
        if visit.no_show:
            self.at(now + NO_SHOW_WAIT, self._no_show, session, booking, visit)
            return
        seen_at = max(now, visit.arrival or now)
        minutes = consult_minutes(
            self.rng, session.avg_consult_minutes, self.paces[session.doctor_id]
        )
        waited = _minutes(now - visit.arrival) if visit.arrival and visit.arrival < now else 0
        self.at(
            seen_at + dt.timedelta(minutes=minutes),
            self._finish,
            session,
            booking,
            visit,
            waited,
            minutes,
        )

    def _close(self, session, now) -> None:
        """Closing time: patients who came but weren't called leave unseen (and their wait
        counts); patients who never came are no-shows the doctor didn't get to."""
        for booking in session.bookings.filter(status=BookingStatus.BOOKED):
            visit = self.visits.get(booking.pk) or _Visit("demo", None, arrival=session.starts_at())
            if visit.no_show or visit.arrival is None or visit.arrival > now:
                self.log("no_show", session, visit.label, paid=self._paid(booking), unseen=True)
            else:
                self.log("left_unseen", session, visit.label, waited=_minutes(now - visit.arrival))

    def _no_show(self, session, booking, visit) -> None:
        mark_no_show(session.doctor, booking)
        self.log("no_show", session, visit.label, paid=self._paid(booking))
        self._doctor_step(session)

    @staticmethod
    def _paid(booking) -> bool:
        booking.refresh_from_db(fields=["payment_status"])
        return booking.payment_status == "paid"

    def _finish(self, session, booking, visit, waited, minutes) -> None:
        prescribed = self.rng.random() < self.settings.prescribe_rate
        if prescribed:
            symptoms, diagnosis = self.rng.choice(DIAGNOSES)
            items = [
                dict(zip(("medicine", "dosage", "frequency", "duration"), m, strict=True))
                for m in self.rng.sample(MEDICINES, self.rng.randint(1, 3))
            ]
            prescription = write_prescription(
                session.doctor, booking, symptoms=symptoms, diagnosis=diagnosis, items=items
            )
        else:
            complete_booking(session.doctor, booking)
        self.log(
            "finished", session, visit.label, waited=waited, consult=minutes, prescribed=prescribed
        )
        if prescribed and visit.patient and self.rng.random() < self.settings.forward_rate:
            delay = dt.timedelta(minutes=self.rng.randint(0, 120))
            self.at(self.clock.now() + delay, self._forward, session, visit, prescription)
        self._doctor_step(session)

    # ---- pharmacy -----------------------------------------------------------------------------

    def _pharmacy(self, hospital):
        if hospital.pk not in self.pharmacies:
            self.pharmacies[hospital.pk] = hospital.pharmacies.order_by("pk").first()
        return self.pharmacies[hospital.pk]

    def _later(self, low, high) -> dt.datetime:
        return self.clock.now() + dt.timedelta(minutes=self.rng.randint(low, high))

    def _forward(self, session, visit, prescription) -> None:
        pharmacy = self._pharmacy(session.doctor.hospital)
        if pharmacy is None:
            return
        req = forward_prescription(visit.patient.user, prescription, pharmacy)
        self.log("forwarded", session, visit.label)
        self.at(self._later(10, 90), self._respond, session, visit, pharmacy, req)

    def _respond(self, session, visit, pharmacy, req) -> None:
        if self.rng.random() >= self.settings.pharmacy_accept_rate:
            reject_request(pharmacy, req)
            self.log("rejected", session, visit.label)
            return
        accept_request(pharmacy, req, Decimal(self.rng.choice([180, 250, 420])))
        self.log("accepted", session, visit.label)
        if self.rng.random() < self.settings.pharmacy_pay_rate:
            self.at(self._later(0, 360), self._pay, session, visit, pharmacy, req)

    def _pay(self, session, visit, pharmacy, req) -> None:
        pay_pharmacy_request(visit.patient.user, req)
        self.log("pharmacy_paid", session, visit.label)
        if self.rng.random() < self.settings.collect_rate:
            self.at(self._later(0, 1440), self._collect, session, visit, pharmacy, req)

    def _collect(self, session, visit, pharmacy, req) -> None:
        mark_collected(pharmacy, req)
        self.log("collected", session, visit.label)
