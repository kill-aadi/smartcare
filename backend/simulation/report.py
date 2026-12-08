"""Turn a run's event log into metrics, findings (each naming a possible change) and a report."""

import math
from collections import Counter, defaultdict
from dataclasses import dataclass
from decimal import Decimal

from simulation.engine import RunResult
from simulation.world import SimSettings

DISCLAIMER = (
    "Simulated with synthetic patients; use the numbers to spot problems, not as forecasts."
)

# When a metric crosses its threshold, the report raises a finding. Rough on purpose: tune freely.
THRESHOLDS = {
    "eta_error_mean": 20,  # minutes patients wait beyond the ETA they were shown, on average
    "turned_away_pct": 10,  # % of patients who found no seat
    "no_show_pct": 5,  # % of booked patients who didn't turn up
    "left_unseen": 1,  # patients still waiting when a session ended
    "forwarded_pct_below": 60,  # % of prescriptions sent to a pharmacy (finding if below)
    "fill_spread": 0.45,  # busiest minus quietest session's fill rate
}

LABELS = {  # metric key -> label, in report order
    "demand": "Patients wanting a visit",
    "booked": "Bookings",
    "turned_away": "Turned away (no seat)",
    "turned_away_pct": "Turned away %",
    "lost_revenue": "Fees lost to full sessions (₹)",
    "fill_rate_mean": "Session fill rate, mean",
    "fill_rate_min": "Session fill rate, lowest",
    "fill_rate_max": "Session fill rate, highest",
    "cancelled": "Cancellations",
    "no_shows": "No-shows",
    "no_show_pct": "No-show %",
    "no_show_unpaid_fees": "Unpaid fees of no-shows (₹)",
    "wait_mean": "Wait after arriving, mean (min)",
    "wait_p90": "Wait after arriving, 90th percentile (min)",
    "eta_error_mean": "Wait beyond the ETA shown, mean (min)",
    "eta_error_p90": "Wait beyond the ETA shown, 90th percentile (min)",
    "overrun_mean": "Session overrun, mean (min)",
    "overrun_max": "Session overrun, longest (min)",
    "left_unseen": "Left unseen at closing",
    "prescribed": "Prescriptions written",
    "forwarded": "Sent to a pharmacy",
    "forwarded_pct": "Sent to a pharmacy %",
    "accepted": "Priced by the pharmacy",
    "pharmacy_paid": "Paid",
    "collected": "Collected",
    "pharmacy_turnaround_mean": "Pharmacy reply time, mean (min)",
}


@dataclass(frozen=True)
class Finding:
    area: str
    metric: str
    value: float
    message: str
    change: str


def _mean(values) -> float:
    return round(sum(values) / len(values), 1) if values else 0


def _p90(values) -> float:
    if not values:
        return 0
    ordered = sorted(values)
    return ordered[math.ceil(0.9 * len(ordered)) - 1]


def _pct(part, whole) -> float:
    return round(100 * part / whole, 1) if whole else 0


def _minutes(delta) -> float:
    return delta.total_seconds() / 60


def compute_metrics(result: RunResult) -> dict[str, float | int]:
    events = result.events
    kinds = Counter(e.kind for e in events)
    by_kind = defaultdict(list)
    for e in events:
        by_kind[e.kind].append(e)
    facts = result.sessions

    demand = kinds["booked"] + kinds["turned_away"]
    lost = sum((Decimal(e.data["fee"]) for e in by_kind["turned_away"]), Decimal(0))

    seats_taken = Counter(e.session_key for e in by_kind["booked"])
    seats_taken.subtract(Counter(e.session_key for e in by_kind["cancelled"]))
    fills = [seats_taken[key] / f.capacity for key, f in facts.items()]

    unpaid = sum(
        (facts[e.session_key].fee for e in by_kind["no_show"] if not e.data.get("paid")),
        Decimal(0),
    )

    etas = {(e.session_key, e.patient): e.data["eta"] for e in by_kind["arrived"]}
    # Patients left unseen at closing waited too, so they count (and their ETA was off).
    waited_events = by_kind["finished"] + by_kind["left_unseen"]
    waits = [e.data["waited"] for e in waited_events]
    eta_errors = [
        e.data["waited"] - etas[(e.session_key, e.patient)]
        for e in waited_events
        if (e.session_key, e.patient) in etas
    ]

    last_finish = {}
    for e in by_kind["finished"]:
        last_finish[e.session_key] = max(e.at, last_finish.get(e.session_key, e.at))
    overruns = [max(0.0, round(_minutes(at - facts[key].end))) for key, at in last_finish.items()]

    prescribed = sum(1 for e in by_kind["finished"] if e.data.get("prescribed"))
    forwarded_at = {(e.session_key, e.patient): e.at for e in by_kind["forwarded"]}
    turnarounds = [
        _minutes(e.at - forwarded_at[(e.session_key, e.patient)])
        for e in by_kind["accepted"] + by_kind["rejected"]
        if (e.session_key, e.patient) in forwarded_at
    ]

    return {
        "demand": demand,
        "booked": kinds["booked"],
        "turned_away": kinds["turned_away"],
        "turned_away_pct": _pct(kinds["turned_away"], demand),
        "lost_revenue": int(lost),
        "fill_rate_mean": round(sum(fills) / len(fills), 2) if fills else 0,
        "fill_rate_min": round(min(fills), 2) if fills else 0,
        "fill_rate_max": round(max(fills), 2) if fills else 0,
        "cancelled": kinds["cancelled"],
        "no_shows": kinds["no_show"],
        "no_show_pct": _pct(kinds["no_show"], kinds["booked"]),
        "no_show_unpaid_fees": int(unpaid),
        "wait_mean": _mean(waits),
        "wait_p90": _p90(waits),
        "eta_error_mean": _mean(eta_errors),
        "eta_error_p90": _p90(eta_errors),
        "overrun_mean": _mean(overruns),
        "overrun_max": max(overruns, default=0),
        "left_unseen": kinds["left_unseen"],
        "prescribed": prescribed,
        "forwarded": kinds["forwarded"],
        "forwarded_pct": _pct(kinds["forwarded"], prescribed),
        "accepted": kinds["accepted"],
        "pharmacy_paid": kinds["pharmacy_paid"],
        "collected": kinds["collected"],
        "pharmacy_turnaround_mean": _mean(turnarounds),
    }


def find_issues(m: dict) -> list[Finding]:
    found = []
    if m["eta_error_mean"] > THRESHOLDS["eta_error_mean"]:
        found.append(
            Finding(
                "Waiting",
                "eta_error_mean",
                m["eta_error_mean"],
                f"Patients waited {m['eta_error_mean']:.0f} min longer than the ETA they were "
                "shown, on average.",
                "Estimate ETAs from recent consultation times instead of a fixed number per "
                "session.",
            )
        )
    if m["turned_away_pct"] > THRESHOLDS["turned_away_pct"]:
        found.append(
            Finding(
                "Capacity",
                "turned_away_pct",
                m["turned_away_pct"],
                f"{m['turned_away_pct']:.0f}% of patients found no seat (₹{m['lost_revenue']} in "
                "fees lost).",
                "Add seats or sessions for the busiest specialities.",
            )
        )
    if m["fill_rate_max"] - m["fill_rate_min"] > THRESHOLDS["fill_spread"]:
        found.append(
            Finding(
                "Capacity",
                "fill_rate_min",
                m["fill_rate_min"],
                f"Some sessions were {m['fill_rate_max']:.0%} full while others were only "
                f"{m['fill_rate_min']:.0%} full.",
                "Move or resize sessions: take seats from quiet ones and give them to busy ones.",
            )
        )
    if m["no_show_pct"] > THRESHOLDS["no_show_pct"]:
        found.append(
            Finding(
                "No-shows & cancellations",
                "no_show_pct",
                m["no_show_pct"],
                f"{m['no_show_pct']:.0f}% of booked patients didn't turn up; "
                f"₹{m['no_show_unpaid_fees']} of their fees were never paid.",
                "Send a reminder before the session, or ask for the fee (or a deposit) up front.",
            )
        )
    if m["left_unseen"] >= THRESHOLDS["left_unseen"]:
        found.append(
            Finding(
                "Doctor load",
                "left_unseen",
                m["left_unseen"],
                f"{m['left_unseen']} patients were still waiting when their session ended; "
                "SmartCare silently leaves them 'booked'.",
                "Add a close-out step (reschedule or refund) and warn doctors before they overrun.",
            )
        )
    if m["prescribed"] and m["forwarded_pct"] < THRESHOLDS["forwarded_pct_below"]:
        found.append(
            Finding(
                "Pharmacy",
                "forwarded_pct",
                m["forwarded_pct"],
                f"Only {m['forwarded_pct']:.0f}% of prescriptions were sent to a pharmacy.",
                "Nudge patients in the app to send their prescription after the visit.",
            )
        )
    found.append(
        Finding(
            "Data gaps",
            "called_at",
            0,
            "SmartCare doesn't record when a patient was called or finished, so real waits and "
            "consultation times can't be measured, only simulated.",
            "Add called_at / completed_at to Booking.",
        )
    )
    return found


def _fmt(value) -> str:
    if isinstance(value, float) and not value.is_integer():
        return f"{value:.2f}".rstrip("0").rstrip(".")
    return f"{int(value)}"


def _settings_line(settings: SimSettings, base: SimSettings) -> str:
    changed = settings.changed_from(base)
    if not changed:
        return "defaults"
    return ", ".join(f"{k}: {_fmt(a)} → {_fmt(b)}" for k, (a, b) in changed.items())


def render(result: RunResult, *, variant: RunResult | None = None, markdown: bool = False) -> str:
    base = compute_metrics(result)
    other = compute_metrics(variant) if variant else None
    settings_line = (
        _settings_line(variant.settings, result.settings)
        if variant
        else _settings_line(result.settings, SimSettings())
    )
    header = [
        "# SmartCare business simulation" if markdown else "SmartCare business simulation",
        "",
        f"Seed {result.seed} · {result.first_day} to {result.last_day} · "
        f"{len(result.sessions)} sessions · settings: {settings_line}",
        "",
        f"_{DISCLAIMER}_" if markdown else DISCLAIMER,
        "",
    ]

    columns = ["Metric", "Baseline", "Variant", "Δ"] if variant else ["Metric", "Value"]
    rows = []
    for key, label in LABELS.items():
        row = [label, _fmt(base[key])]
        if other is not None:
            row += [_fmt(other[key]), _fmt(round(other[key] - base[key], 2))]
        rows.append(row)

    lines = header + (["## Metrics", ""] if markdown else ["Metrics"])
    if markdown:
        lines.append("| " + " | ".join(columns) + " |")
        lines.append("|" + "---|" * len(columns))
        lines += ["| " + " | ".join(r) + " |" for r in rows]
    else:
        widths = [max(len(r[i]) for r in [columns, *rows]) for i in range(len(columns))]
        for r in [columns, *rows]:
            lines.append("  " + "  ".join(c.ljust(w) for c, w in zip(r, widths, strict=True)))

    findings = find_issues(other if other is not None else base)
    title = "Findings (variant)" if variant else "Findings"
    lines += ["", f"## {title}" if markdown else title, ""]
    for f in findings:
        if markdown:
            lines.append(f"- **{f.area}:** {f.message} → {f.change} (`{f.metric}`)")
        else:
            lines.append(f"  - {f.area}: {f.message}\n    → {f.change} ({f.metric})")
    return "\n".join(lines) + "\n"
