"""Rule-based personas (no AI): who the synthetic patients are and how they choose a session."""

import random
from dataclasses import dataclass
from enum import StrEnum

from faker import Faker

from accounts.models import Gender, PatientProfile, Role, User
from bookings.models import ConsultingSession
from core.geo import haversine_km

SIM_EMAIL = "sim-patient-{:03d}@smartcare.test"


class Persona(StrEnum):
    PLANNER = "planner"  # books 1-3 days ahead, arrives on time, almost never misses
    SAME_DAY = "same_day"  # books the same morning, takes any seat left
    PRICE = "price"  # prefers the cheapest doctor in the speciality
    DISTANCE = "distance"  # prefers the nearest hospital
    FLAKY = "flaky"  # more likely to cancel late or not turn up


@dataclass(frozen=True)
class Traits:
    no_show_mult: float  # times the no-show rate
    cancel_mult: float  # times the late-cancel rate
    days_ahead: tuple[int, int]  # how many days before the visit they book (inclusive range)


PERSONA_TRAITS = {
    Persona.PLANNER: Traits(0.2, 0.3, (1, 3)),
    Persona.SAME_DAY: Traits(1, 1, (0, 0)),
    Persona.PRICE: Traits(1, 1, (0, 2)),
    Persona.DISTANCE: Traits(1, 1, (0, 2)),
    Persona.FLAKY: Traits(3, 3, (0, 3)),
}
BASE_MIX = {
    Persona.PLANNER: 0.35,
    Persona.SAME_DAY: 0.25,
    Persona.PRICE: 0.15,
    Persona.DISTANCE: 0.15,
    Persona.FLAKY: 0.10,
}
SPECIALITY_WEIGHT_GP = 0.4  # chance a patient needs a General Physician; else any other speciality
GP = "General Physician"


@dataclass
class SimPatient:
    user: User
    persona: Persona
    place: str


def persona_weights(settings) -> dict[Persona, float]:
    share = settings.same_day_share
    others = {p: w for p, w in BASE_MIX.items() if p != Persona.SAME_DAY}
    scale = (1 - share) / sum(others.values())
    return {Persona.SAME_DAY: share, **{p: w * scale for p, w in others.items()}}


def ensure_patients(n: int, places: list[str]) -> list[User]:
    """Synthetic patients sim-patient-001..n: created once, reused by every later run."""
    genders = [Gender.FEMALE, Gender.MALE]
    fake = Faker("en_IN")  # fictional names, so demo screens read like a real clinic's
    users = []
    for i in range(1, n + 1):
        user, created = User.objects.get_or_create(
            email=SIM_EMAIL.format(i), defaults={"role": Role.PATIENT}
        )
        if created:
            fake.seed_instance(1000 + i)  # the same name for the same account on every run
            user.set_unusable_password()  # they never log in; hashing 200 passwords is slow
            user.save(update_fields=["password"])
            PatientProfile.objects.create(
                user=user,
                name=fake.name(),
                phone=f"90000 {i:05d}",
                gender=genders[i % 2],
                place=places[(i - 1) % len(places)],
            )
        users.append(user)
    return users


def assign_personas(users: list[User], rng: random.Random, settings) -> list[SimPatient]:
    weights = persona_weights(settings)
    personas = rng.choices(list(weights), weights=list(weights.values()), k=len(users))
    return [
        SimPatient(user=u, persona=p, place=u.patient_profile.place)
        for u, p in zip(users, personas, strict=True)
    ]


def rank_sessions(
    patient: SimPatient,
    sessions: list[ConsultingSession],
    rng: random.Random,
    place_coords: dict[str, tuple[float, float]],
) -> list[ConsultingSession]:
    """All candidate sessions, in the order this patient would try them."""
    ordered = sorted(sessions, key=lambda s: (s.doctor_id, s.start_time))
    if patient.persona == Persona.PRICE:
        return sorted(ordered, key=lambda s: s.fee)
    if patient.persona == Persona.DISTANCE and patient.place in place_coords:
        lat, lng = place_coords[patient.place]

        def distance(s):
            h = s.doctor.hospital
            return haversine_km(lat, lng, float(h.latitude), float(h.longitude))

        return sorted(ordered, key=distance)
    rng.shuffle(ordered)
    return ordered


def doctor_pace(rng: random.Random) -> float:
    """How a doctor's real consultations compare with the session's average (above 1 = slower)."""
    return rng.uniform(0.8, 1.4)


def consult_minutes(rng: random.Random, avg: int, pace: float) -> int:
    return max(3, round(rng.gauss(avg * pace, 2)))
