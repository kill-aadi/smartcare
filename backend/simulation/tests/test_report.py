import datetime as dt
from decimal import Decimal

from simulation.engine import Event, RunResult, SessionFacts
from simulation.report import DISCLAIMER, compute_metrics, find_issues, render
from simulation.world import SimSettings

DAY = dt.date(2026, 1, 5)
T0 = dt.datetime(2026, 1, 5, 9, tzinfo=dt.UTC)
KEY = "Dr A 2026-01-05 09:00"
FACTS = SessionFacts(KEY, DAY, T0, T0 + dt.timedelta(hours=4), 20, Decimal("300"), 10)


def result(*events, settings=None):
    return RunResult(settings or SimSettings(), 7, DAY, DAY, list(events), {KEY: FACTS})


def ev(kind, minutes=0, **data):
    return Event(T0 + dt.timedelta(minutes=minutes), kind, KEY, "sim-patient-001", data)


def test_turned_away_and_lost_revenue():
    m = compute_metrics(result(*[ev("turned_away", fee=Decimal("300"))] * 3))

    assert m["turned_away"] == 3
    assert m["lost_revenue"] == 900


def test_eta_error_uses_wait_minus_eta():
    m = compute_metrics(
        result(ev("arrived", eta=10), ev("finished", waited=35, consult=10, prescribed=False))
    )

    assert m["eta_error_mean"] == 25


def test_patients_left_unseen_count_in_the_waits():
    m = compute_metrics(
        result(
            ev("arrived", eta=10),
            ev("left_unseen", waited=200),
        )
    )

    assert m["wait_mean"] == 200
    assert m["eta_error_mean"] == 190
    assert m["left_unseen"] == 1


def test_overrun_and_fill_rate():
    m = compute_metrics(
        result(
            *[ev("booked", token=n) for n in range(10)],
            ev("finished", 255, waited=0, eta=0, consult=10, prescribed=False),
        )
    )

    assert m["fill_rate_mean"] == 0.5
    assert m["overrun_max"] == 15


def test_empty_run_has_zero_metrics_not_errors():
    m = compute_metrics(result())

    assert m["demand"] == 0 and m["turned_away_pct"] == 0 and m["wait_p90"] == 0


def test_findings_fire_at_thresholds():
    high = find_issues({**compute_metrics(result()), "eta_error_mean": 25})
    low = find_issues({**compute_metrics(result()), "eta_error_mean": 5})

    assert any(f.area == "Waiting" and f.metric == "eta_error_mean" for f in high)
    assert not any(f.metric == "eta_error_mean" for f in low)


def test_data_gap_finding_always_present():
    assert any(f.area == "Data gaps" for f in find_issues(compute_metrics(result())))


def test_render_has_disclaimer_and_compare_columns():
    text = render(result(), variant=result(settings=SimSettings(seats=30)))

    assert DISCLAIMER == (
        "Simulated with synthetic patients; use the numbers to spot problems, not as forecasts."
    )
    assert DISCLAIMER in text
    assert "Baseline" in text and "Variant" in text
    assert "seats: 20 → 30" in text


def test_render_markdown_has_heading_and_table():
    text = render(result(), markdown=True)

    assert text.startswith("# ") and "| " in text


def test_render_is_deterministic():
    assert render(result(ev("turned_away", fee=Decimal("300")))) == render(
        result(ev("turned_away", fee=Decimal("300")))
    )
