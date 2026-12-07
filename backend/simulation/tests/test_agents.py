import random
from decimal import Decimal

import pytest

from core.factories import DoctorFactory, HospitalFactory, SessionFactory
from simulation.agents import (
    Persona,
    SimPatient,
    consult_minutes,
    ensure_patients,
    persona_weights,
    rank_sessions,
)
from simulation.world import SimSettings

pytestmark = pytest.mark.django_db

PLACES = {"Thrissur": (10.527642, 76.214435), "Chalakudy": (10.307, 76.3341)}


def test_weights_sum_to_one_and_follow_same_day_share():
    weights = persona_weights(SimSettings(same_day_share=0.5))

    assert weights[Persona.SAME_DAY] == 0.5
    assert abs(sum(weights.values()) - 1) < 1e-9
    assert weights[Persona.PLANNER] > weights[Persona.FLAKY]


def _patient(persona, place="Thrissur"):
    user = ensure_patients(1, [place])[0]
    return SimPatient(user=user, persona=persona, place=place)


def test_price_sensitive_picks_cheapest_first():
    sessions = [SessionFactory(fee=Decimal(fee)) for fee in ("500", "200", "300")]

    ranked = rank_sessions(_patient(Persona.PRICE), sessions, random.Random(1), PLACES)

    assert [s.fee for s in ranked] == [Decimal("200"), Decimal("300"), Decimal("500")]


def test_distance_sensitive_picks_nearest_first():
    far = HospitalFactory(
        place="Chalakudy", latitude=Decimal("10.307"), longitude=Decimal("76.3341")
    )
    near = HospitalFactory(place="Thrissur")
    sessions = [
        SessionFactory(doctor=DoctorFactory(hospital=far)),
        SessionFactory(doctor=DoctorFactory(hospital=near)),
    ]

    ranked = rank_sessions(_patient(Persona.DISTANCE), sessions, random.Random(1), PLACES)

    assert ranked[0].doctor.hospital == near


def test_ranking_is_deterministic_for_a_seed():
    sessions = [SessionFactory() for _ in range(5)]
    patient = _patient(Persona.PLANNER)

    first = rank_sessions(patient, sessions, random.Random(7), PLACES)
    second = rank_sessions(patient, sessions, random.Random(7), PLACES)

    assert first == second


def test_ensure_patients_reuses_accounts():
    ensure_patients(3, ["Thrissur"])
    users = ensure_patients(3, ["Thrissur"])

    assert [u.email for u in users] == [
        "sim-patient-001@smartcare.test",
        "sim-patient-002@smartcare.test",
        "sim-patient-003@smartcare.test",
    ]
    assert not any(u.has_usable_password() for u in users)
    assert users[0].patient_profile.place == "Thrissur"


def test_synthetic_patients_have_ordinary_fictional_names():
    users = ensure_patients(3, ["Thrissur"])

    names = [u.patient_profile.name for u in users]
    assert len(set(names)) == 3
    assert not any("Sim" in name for name in names)


def test_consult_minutes_has_a_floor():
    assert consult_minutes(random.Random(1), avg=1, pace=0.8) >= 3
