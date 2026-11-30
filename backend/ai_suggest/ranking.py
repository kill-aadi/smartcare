"""Rank the doctors of the suggested specialisation(s) so the patient can see *why* one is first.

Three factors, each "lower is better":

- ``distance``: straight-line km from the patient to the doctor's hospital,
- ``soonest``: hours until the doctor's next session that hasn't ended and still has a seat,
- ``fee``: that session's fee.

Each factor is min-max normalised across the candidates to [0, 1] (0 = best; if every candidate is
equal, all get 0), and ``score = Σ weight × (1 − normalised)``, so the best possible score is 1.
Weights: distance 0.5, soonest 0.3, fee 0.2. Without the patient's location the distance factor is
dropped and the others are rescaled to sum to 1 (0.6 and 0.4). A doctor with no bookable session
gets the worst value (1) for soonest and fee, and is listed after every doctor you can book (a
very near doctor with no session would otherwise outrank one you can see). Ties go to the name, A→Z.
"""

import datetime as dt
from dataclasses import dataclass

from django.db.models import Count, Q
from django.utils import timezone

from bookings.models import BookingStatus, ConsultingSession
from core.geo import haversine_km
from doctors.models import Doctor

RANKING_WEIGHTS = {"distance": 0.5, "soonest": 0.3, "fee": 0.2}


@dataclass(frozen=True)
class RankedDoctor:
    doctor: Doctor
    score: float
    distance_km: float | None
    next_session: ConsultingSession | None


def _next_bookable_sessions(doctors, now: dt.datetime) -> dict[int, ConsultingSession]:
    """Each doctor's first session that hasn't ended and has a free seat (one query)."""
    local = timezone.localtime(now)  # session dates and times are in TIME_ZONE
    today, time_now = local.date(), local.time()
    sessions = (
        ConsultingSession.objects.filter(doctor__in=doctors)
        .filter(Q(date__gt=today) | Q(date=today, end_time__gt=time_now))
        .annotate(active=Count("bookings", filter=~Q(bookings__status=BookingStatus.CANCELLED)))
        .order_by("date", "start_time")
    )
    first: dict[int, ConsultingSession] = {}
    for session in sessions:
        if session.doctor_id not in first and session.active < session.capacity:
            first[session.doctor_id] = session
    return first


def _normalise(values: dict[int, float]) -> dict[int, float]:
    if not values:
        return {}
    low, high = min(values.values()), max(values.values())
    if high == low:
        return dict.fromkeys(values, 0.0)
    return {key: (value - low) / (high - low) for key, value in values.items()}


def rank_doctors(
    specialization_names: list[str],
    *,
    lat: float | None,
    lng: float | None,
    now: dt.datetime,
    limit: int = 10,
) -> list[RankedDoctor]:
    doctors = list(
        Doctor.objects.visible_to_patients()
        .filter(specialization__name__in=specialization_names)
        .select_related("hospital", "specialization")
    )
    if not doctors:
        return []
    sessions = _next_bookable_sessions(doctors, now)
    use_distance = lat is not None and lng is not None

    distance = (
        {
            d.pk: haversine_km(lat, lng, float(d.hospital.latitude), float(d.hospital.longitude))
            for d in doctors
        }
        if use_distance
        else {}
    )
    soonest = {
        pk: max((s.starts_at() - now).total_seconds() / 3600, 0.0) for pk, s in sessions.items()
    }
    fee = {pk: float(s.fee) for pk, s in sessions.items()}

    weights = dict(RANKING_WEIGHTS)
    if not use_distance:
        del weights["distance"]
    total = sum(weights.values())
    weights = {factor: weight / total for factor, weight in weights.items()}

    normalised = {
        "distance": _normalise(distance),
        "soonest": _normalise(soonest),
        "fee": _normalise(fee),
    }
    ranked = []
    for doctor in doctors:
        score = sum(
            weight * (1 - normalised[factor].get(doctor.pk, 1.0))
            for factor, weight in weights.items()
        )
        ranked.append(
            RankedDoctor(
                doctor=doctor,
                score=round(score, 3),
                distance_km=round(distance[doctor.pk], 1) if use_distance else None,
                next_session=sessions.get(doctor.pk),
            )
        )
    ranked.sort(key=lambda r: (r.next_session is None, -r.score, r.doctor.name))
    return ranked[:limit]
