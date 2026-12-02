# Business simulation ("MiroFish-lite") Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `python manage.py simulate` plays clinic days with rule-based synthetic patients and doctors through SmartCare's real service functions and prints business findings. `seed_demo` uses the same engine to add a simulated past week by default.

**Architecture:** There is a new Django app, `backend/simulation/`. The engine builds a time-ordered event queue on a virtual clock. It patches `django.utils.timezone.now` to that clock and calls the existing services (`book_session`, `call_next`, `write_prescription`, …), recording what happened in an in-memory event log. `report.py` turns the log into metrics, threshold-based findings and a text/Markdown report. There are no models and no migrations.

**Tech Stack:** Django 5.2, PostgreSQL 16, pytest + pytest-django, standard-library `random`/`heapq`/`unittest.mock`. No new dependencies.

**Spec:** `docs/superpowers/specs/2026-12-02-business-simulation-design.md`

**Branches and PRs (workflow: one stacked PR per feature, labels, assignee @me, milestone):**
- PR A `feat/business-simulation` (Tasks 1–5) targets `feat/web-demo-polish` (PR #39).
- PR B `feat/seed-demo-history` (Task 6) targets PR A.
- PR C `feat/sim-watch` (Task 7) targets PR B.
- PR D `docs/sim-readme` (Task 8) targets PR C.
- Milestone: "v1.2 — Business simulation". Labels: `type: feature`/`type: docs` and `area: backend`.
- CI is paused at Marwan's request: push branches only when he asks.

**Running tests from the worktree** (the running stack on :8000 mounts the main checkout, not this one):
`cd ~/code/smartcare-sim && docker compose -p smartcare-sim run --rm web pytest <args>`. `run` publishes no ports, so it doesn't clash with :8000. When the work is done, clean up with `docker compose -p smartcare-sim down -v` (Marwan asked for no leftover trial containers or volumes). Lint with `docker compose -p smartcare-sim run --rm web ruff check . && ruff format --check .`.

## Global Constraints

- MiroFish is AGPL-3.0: take the idea only, copy no code.
- No new dependencies, no models, no migrations, no schema changes.
- Every business action goes through the existing service functions. The engine never sets `status`, `current_token` or `payment_status` itself.
- Deterministic: the same `--seed`, settings and window give the same report text (no DB ids, no wall-clock times in it).
- The report header always carries this line, verbatim: "Simulated with synthetic patients; use the numbers to spot problems, not as forecasts."
- Synthetic patients are `sim-patient-NNN@smartcare.test` (zero-padded to 3 digits). They are created once and reused, with an unusable password (hashing 200 passwords would cost a minute, and they never log in).
- The simulation never touches `patient@smartcare.test`'s rows, or any session of `doctor@smartcare.test`.
- `simulate` rolls back unless `--keep`. `seed_demo` history and `--watch` keep results.
- `seed_demo` default history is 7 days. `--history 0` reproduces today's demo exactly. The default history adds at most ~5 s to `seed_demo` on the dev stack.
- The existing suite stays green; new code passes `ruff check` and `ruff format --check`.
- Commits: Conventional Commits ending with `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.

## Review Focus

1. `simulate` on an empty database (no demo doctors) → a `CommandError` "No doctors to simulate. Run `python manage.py seed_demo` first.", not a traceback. (Task 5)
2. A bad `--set` (an unknown key, `seats=abc`, `no_show_rate=1.5`, missing `=`) → a `CommandError` that names the key and the valid keys or range. `--compare` without `--set` → a `CommandError`. (Tasks 1, 5)
3. A demand larger than the patient pool, or the same synthetic patient picked twice for one session → `AlreadyBooked` and `SessionFull` from the services are caught and logged (a retry with another patient, or turned away). The run finishes with consistent counts. (Task 3)
4. An exception in the middle of a run → `timezone.now` is the real clock again afterwards. `seed_demo` creates complaints and anything after the history with real timestamps. (Tasks 1, 6)
5. Running `simulate --keep` or `seed_demo` twice (without `--flush`) → synthetic patients are reused, with no `IntegrityError` on the email. `seed_demo --flush` removes them along with the other demo users. (Tasks 3, 6)

---

## File Structure

| File | Responsibility |
|---|---|
| `backend/simulation/__init__.py`, `apps.py` | App registration (`SimulationConfig`, name `simulation`) |
| `backend/simulation/world.py` | `SimSettings` (the defaults table) + `--set` parsing; `VirtualClock`; `patched_now()` |
| `backend/simulation/agents.py` | Personas, patient pool, a patient's choice of session, doctor pace, durations |
| `backend/simulation/engine.py` | `Event`, `RunResult`, `run()`: the event loop over the real services |
| `backend/simulation/report.py` | `compute_metrics()`, `find_issues()`, `render()` |
| `backend/simulation/management/commands/simulate.py` | CLI: window, `--set`, `--compare`, `--out`, `--keep`, `--watch` |
| `backend/simulation/tests/…` | Tests per module |
| `backend/config/settings.py` | Add `"simulation"` to `INSTALLED_APPS` after `"dashboards"` |
| `backend/dashboards/management/commands/seed_demo.py` | `--history N` (default 7), calls the engine last-but-one (before complaints) |
| `backend/dashboards/tests/test_seed_demo.py` | `seed()` helper passes `--history 0`; new history tests |
| `README.md`, `CHANGELOG.md`, `docs/screenshots/web-admin-overview.png`, `web-pharmacy-requests.png` | Docs and retaken screenshots |

---

### Task 1: App scaffold, settings table, virtual clock

**Files:**
- Create: `backend/simulation/__init__.py`, `backend/simulation/apps.py`, `backend/simulation/world.py`, `backend/simulation/tests/__init__.py`, `backend/simulation/tests/test_world.py`
- Modify: `backend/config/settings.py` (`INSTALLED_APPS`)

**Interfaces:**
- Produces:
  - `SimSettings`: a frozen dataclass. The fields, defaults and comments go in one table in `world.py`:
    - `seats: int = 20`: capacity of the sessions the engine creates.
    - `consult_minutes: int = 10`: `avg_consult_minutes` of the sessions it creates (the ETA basis).
    - `demand: float = 12.0`: mean patients wanting a visit per session per day.
    - `no_show_rate: float = 0.08`.
    - `late_cancel_rate: float = 0.06`.
    - `same_day_share: float = 0.25`: the Same-day persona weight; the others are rescaled to fill 1.0.
    - `pay_upfront_rate: float = 0.6`.
    - `prescribe_rate: float = 0.8`.
    - `forward_rate: float = 0.6`.
    - `pharmacy_accept_rate: float = 0.85`.
    - `pharmacy_pay_rate: float = 0.8`.
    - `collect_rate: float = 0.9`.
  - `SimSettings.with_overrides(pairs: list[str]) -> SimSettings`. It raises `ValueError` with a readable message:
    - for an unknown key, listing the valid keys;
    - for a non-number;
    - for a rate outside 0–1;
    - for `seats` or `consult_minutes` < 1;
    - for a pair with no `=`.
  - `SimSettings.changed_from(other: SimSettings) -> dict[str, tuple]`.
  - `VirtualClock(start: dt.datetime)`, with:
    - `.now() -> dt.datetime`;
    - `.advance_to(t: dt.datetime) -> None`, which never moves backwards; an earlier `t` is ignored.
  - `patched_now(clock: VirtualClock)`: a context manager that patches `django.utils.timezone.now` to `clock.now`.
    - It covers `timezone.localdate()` and `auto_now_add`, because both look up `timezone.now` at call time. No app module does `from django.utils.timezone import now` (checked).

- [ ] **Step 1: Write the failing tests** in `test_world.py`:
  - `test_defaults_are_the_documented_table`: `SimSettings().seats == 20 and SimSettings().consult_minutes == 10`.
  - `test_overrides_parse_numbers`: `SimSettings().with_overrides(["seats=30", "no_show_rate=0.05"])` gives `seats == 30` (an int) and `no_show_rate == 0.05`.
  - `test_unknown_key_lists_valid_keys`: `pytest.raises(ValueError, match="seats")` on `["sets=3"]`.
  - `test_rate_out_of_range_and_bad_values`, parametrized over `"no_show_rate=1.5"`, `"seats=abc"`, `"seats=0"`, `"seats"`: each raises `ValueError`.
  - `test_changed_from`: `SimSettings(seats=30).changed_from(SimSettings()) == {"seats": (20, 30)}`.
  - `test_clock_never_goes_back`: after `advance_to(t+1h)` then `advance_to(t)`, `now() == t+1h`.
  - `test_patched_now_drives_django_and_is_restored`: inside the block, `timezone.now()` equals the clock and `timezone.localdate()` equals the clock's IST date. After a `RuntimeError` raised inside the block, `timezone.now()` is within 5 s of the real `dt.datetime.now(dt.UTC)` (Review Focus 4).
- [ ] **Step 2: Run** `docker compose -p smartcare-sim run --rm web pytest simulation/tests/test_world.py -v`. Expected: it fails because `simulation` is not importable.
- [ ] **Step 3: Implement** `apps.py`, register the app and write `world.py`. `with_overrides` converts the value with the field's type (`int` for seats/consult_minutes, otherwise `float`).
- [ ] **Step 4: Run** the same command. Expected: all pass.
- [ ] **Step 5: Commit**: `feat(simulation): settings table, virtual clock and now() patch`.

### Task 2: Personas and patient choices

**Files:**
- Create: `backend/simulation/agents.py`, `backend/simulation/tests/test_agents.py`

**Interfaces:**
- Consumes: `SimSettings` (Task 1).
- Produces:
  - `Persona(StrEnum)`: `PLANNER`, `SAME_DAY`, `PRICE`, `DISTANCE`, `FLAKY`.
  - `PERSONA_TRAITS: dict[Persona, Traits]`, where `Traits(no_show_mult, cancel_mult, days_ahead: tuple[int, int])`:
    - Planner: (0.2, 0.3, (1, 3));
    - Same-day: (1, 1, (0, 0));
    - Price: (1, 1, (0, 2));
    - Distance: (1, 1, (0, 2));
    - Flaky: (3, 3, (0, 3)).
  - `persona_weights(settings) -> dict[Persona, float]`. The base mix is Planner 0.35, Same-day 0.25, Price 0.15, Distance 0.15, Flaky 0.10. Same-day is set to `settings.same_day_share` and the others are rescaled proportionally to fill 1 − share.
  - `SPECIALITY_WEIGHT_GP = 0.4`: a patient needs General Physician with probability 0.4, otherwise a uniformly random speciality among those offered that day.
  - `@dataclass SimPatient(user: User, persona: Persona, place: str)`.
  - `ensure_patients(n: int, places: list[str]) -> list[User]`:
    - get-or-create `sim-patient-001…` up to n, with role PATIENT, `set_unusable_password()`;
    - a `PatientProfile` with name `"Sim Patient NNN"` and `place = places[(i-1) % len(places)]`;
    - ordered by email.
  - `assign_personas(users, rng: random.Random, settings) -> list[SimPatient]`.
  - `rank_sessions(patient: SimPatient, sessions: list[ConsultingSession], rng, place_coords: dict[str, tuple[float, float]]) -> list[ConsultingSession]`. All candidates are in preference order:
    - PRICE: fee ascending;
    - DISTANCE: `core.geo.haversine_km` from `place_coords[patient.place]` to the session's hospital, ascending;
    - others: `rng.shuffle`.
    - Ties are broken by `(doctor_id, start_time)` so the order is deterministic.
  - `doctor_pace(rng) -> float`: `rng.uniform(0.8, 1.4)`, so doctors are slower on average than the ETA assumes. That is the point.
  - `consult_minutes(rng, avg: int, pace: float) -> int`: `max(3, round(rng.gauss(avg * pace, 2)))`.

- [ ] **Step 1: Write the failing tests** in `test_agents.py` (`pytestmark = pytest.mark.django_db`; build sessions with `core.factories.SessionFactory`):
  - `test_weights_sum_to_one_and_follow_same_day_share`: `same_day_share=0.5` gives Same-day 0.5, and the sum is 1 within 1e-9.
  - `test_price_sensitive_picks_cheapest_first`: three sessions with fees 500/200/300 give the 200 one first.
  - `test_distance_sensitive_picks_nearest_first`: two hospitals; the one at the patient's place comes first.
  - `test_ranking_is_deterministic_for_a_seed`: two `Random(7)` runs give the same order.
  - `test_ensure_patients_reuses_accounts`: calling `ensure_patients(3, ["Thrissur"])` twice leaves 3 users with emails `sim-patient-001@smartcare.test`…, and `has_usable_password()` is False (Review Focus 5).
  - `test_consult_minutes_has_a_floor`: `consult_minutes(Random(1), avg=1, pace=0.8) >= 3`.
- [ ] **Step 2: Run** `… pytest simulation/tests/test_agents.py -v`. Expected: an ImportError.
- [ ] **Step 3: Implement** `agents.py` with the signatures above.
- [ ] **Step 4: Run** it again. Expected: pass.
- [ ] **Step 5: Commit**: `feat(simulation): rule-based patient personas and doctor pace`.

### Task 3: Engine over the real services

**Files:**
- Create: `backend/simulation/engine.py`, `backend/simulation/tests/test_engine.py`

**Interfaces:**
- Consumes: Tasks 1–2; `bookings.services.create_session, book_session, cancel_booking, AlreadyBooked, SessionFull, SessionInPast`; `bookings.queue.call_next, complete_booking, mark_no_show, queue_status`; `payments.services.pay_booking, pay_pharmacy_request`; `prescriptions.services.write_prescription`; `pharmacy.services.forward_prescription, accept_request, reject_request, mark_collected`.
- Produces:
  - `@dataclass(frozen=True) Event(at: dt.datetime, kind: str, session_key: str | None, patient: str | None, data: dict)`.
    - `kind` is one of: `booked`, `turned_away`, `cancelled`, `arrived`, `called`, `finished`, `no_show`, `left_unseen`, `forwarded`, `accepted`, `rejected`, `pharmacy_paid`, `collected`.
    - `session_key` is `"<doctor name> <date> <HH:MM>"` (no DB ids; determinism).
    - `patient` is the sim email local part, or `"demo"` for pre-existing bookings.
  - `@dataclass(frozen=True) SessionFacts(key, date, start: dt.datetime, end: dt.datetime, capacity: int, fee: Decimal, avg_consult_minutes: int)`.
  - `@dataclass RunResult(settings: SimSettings, seed: int, first_day: dt.date, last_day: dt.date, events: list[Event], sessions: dict[str, SessionFacts])`.
  - `run(*, doctors: list[Doctor], days: list[dt.date], settings: SimSettings, seed: int, patient_pool: int = 200, start: dt.datetime | None = None, end: dt.datetime | None = None, pace: float = 0.0) -> RunResult`.
    - `start`/`end` limit the played time (watch mode). Without them, it plays from 3 days before the first day to the end of the last day.
    - `pace` is the number of real seconds slept per virtual minute; 0 means fast.

**Algorithm (the parts the signatures don't fix):**
1. **Sessions.** For each doctor and day (doctors ordered by pk):
   - Use the doctor's existing sessions on that day.
   - If there are none, call `create_session(doctor, date=day, start_time, end_time, fee, capacity=settings.seats, avg_consult_minutes=settings.consult_minutes, now=<clock start>)`.
     - Times: `seed_demo.LATER_SLOTS[day.toordinal() % 2]`.
     - Fee: `rng.choice(seed_demo.FEES)`.
     - Import these constants from `dashboards.management.commands.seed_demo`.
2. **Demand.** For each day:
   - The number of patients is `round(max(0, rng.gauss(settings.demand, settings.demand * 0.3)))` × that day's number of sessions.
   - Each patient gets a needed speciality (Task 2 weights), a persona, and a booking time:
     - `days_ahead` comes from the persona's range.
     - Ahead: a random minute between 09:00 and 20:00, that many days before.
     - Same day: a random minute between 07:00 and the session start.
     - A booking time before `start` is moved to `start`.
3. **Booking event.**
   - Try `rank_sessions(...)` among that day's sessions with the speciality, calling `book_session(user, s.pk, now=clock.now())`.
   - `SessionFull`, `SessionInPast` → try the next session. `AlreadyBooked` → try the next session.
   - If none works, log `turned_away` with `data={"fee": first_choice.fee}`.
   - On success, log `booked` with `data={"token": n}`. Then, with probability `pay_upfront_rate`, call `pay_booking`.
   - Draw the no-show using `no_show_rate × no_show_mult`.
   - Draw a late cancellation using `late_cancel_rate × cancel_mult`. Schedule `cancel_booking(user, booking, now=)` at a random time between booking and session start.
4. **Arrival.**
   - Patients who will come arrive at session start + `rng.randint(0, 20)` minutes.
   - Log `arrived` with `data={"eta": queue_status(booking, now=arrival).eta_minutes}`, refetching the booking first.
   - Pre-existing (non-sim) bookings count as arriving at session start, never no-show.
5. **Doctor loop** per session, from `max(session start, start)`:
   - If `now >= session end`: stop. Log `left_unseen` for every still-`BOOKED` booking (the real system leaves them booked).
   - Otherwise, `token = call_next(doctor, session, today=day)`. If it returns `None` and no more bookings are expected, stop; if bookings may still come, wait 5 min.
   - Log `called`.
   - If the patient is a no-show: wait 2 min, then `mark_no_show` and log `no_show`.
   - Else wait until arrival if needed. Consult for `consult_minutes(rng, avg, pace)`. Then:
     - with probability `prescribe_rate`, call `write_prescription` (symptoms/diagnosis/items drawn from `seed_demo.DIAGNOSES` / `MEDICINES`);
     - else `complete_booking`.
   - Log `finished` with `data={"waited": minutes from arrival to call, "consult": minutes, "prescribed": bool}`.
6. **Pharmacy.** After a prescription:
   - With probability `forward_rate`, 0–120 min later, `forward_prescription` to the doctor's hospital's first pharmacy (by pk). Skip if there is none.
   - 10–90 min later, accept with probability `pharmacy_accept_rate` (amount `rng.choice([180, 250, 420])`), else reject.
   - With probability `pharmacy_pay_rate`, `pay_pharmacy_request` 0–6 h later.
   - With probability `collect_rate`, `mark_collected` 0–24 h later.
   - Events after `end` are dropped.
7. **Loop mechanics.**
   - Use one `heapq` of `(at, seq, callable)`. `seq` is a running counter, so equal times keep insertion order and the run is deterministic.
   - The whole run is inside `patched_now(clock)`. `clock.advance_to(at)` runs before each callable.
   - With `pace > 0`, `time.sleep(minutes_advanced * pace)` runs before the callable.
   - `rng = random.Random(seed)`. Never use the global `random`.
   - Any other `DomainError` from a service is logged as a `skipped` event with the error code, and the loop goes on. Never swallow non-`DomainError` exceptions.

- [ ] **Step 1: Write the failing tests** in `test_engine.py`. The fixture is one approved hospital with a pharmacy, one General Physician `DoctorFactory`, a day 10 days from now, `SimSettings(demand=10, seats=8)`, `seed=3` and `patient_pool=12`.
  - `test_tiny_scenario_uses_the_real_rules`:
    - `booked + turned_away` events equal the demand drawn;
    - `Booking.objects.filter(session__doctor=doc).exclude(status="cancelled").count() <= 8`;
    - every `finished` event with `prescribed=True` has a `Prescription` row;
    - no booking is still `BOOKED` unless a `left_unseen` event names it.
  - `test_same_seed_same_events`: run twice, each inside a `transaction.atomic()` + `set_rollback(True)`; `[(e.at, e.kind, e.session_key, e.patient) for e in result.events]` is equal.
  - `test_small_pool_and_double_picks_do_not_crash` (Review Focus 3): `patient_pool=3`, `demand=10`; the run completes and `turned_away` ≥ 1.
  - `test_clock_restored_after_run`: after `run()`, `timezone.now()` is within 5 s of the real time.
  - `test_slow_doctor_leaves_patients_unseen`: `consult_minutes=10`, `seats=40`, `demand=40` on a 09:00–13:00 session; at least one `left_unseen` event.
- [ ] **Step 2: Run** `… pytest simulation/tests/test_engine.py -v`. Expected: an ImportError.
- [ ] **Step 3: Implement** `engine.py`.
- [ ] **Step 4: Run** it again, then the whole suite with `… pytest -q`. Expected: all pass, with no regressions in the 395 existing tests.
- [ ] **Step 5: Commit**: `feat(simulation): event-driven engine over the real booking, queue and pharmacy services`.

### Task 4: Metrics, findings and report

**Files:**
- Create: `backend/simulation/report.py`, `backend/simulation/tests/test_report.py`

**Interfaces:**
- Consumes: `RunResult`, `Event`, `SessionFacts` (Task 3).
- Produces:
  - `compute_metrics(result: RunResult) -> dict[str, float | int]`. The keys are exactly:
    - `demand`, `booked`, `turned_away`, `turned_away_pct`, `lost_revenue`;
    - `fill_rate_mean`, `fill_rate_min`, `fill_rate_max`;
    - `cancelled`, `no_shows`, `no_show_pct`, `no_show_unpaid_fees`;
    - `wait_mean`, `wait_p90`, `eta_error_mean`, `eta_error_p90` (error = waited − eta, in minutes);
    - `overrun_mean`, `overrun_max` (minutes past session end that the last consultation finished);
    - `left_unseen`;
    - `prescribed`, `forwarded`, `forwarded_pct`, `accepted`, `pharmacy_paid`, `collected`, `pharmacy_turnaround_mean` (minutes from forwarded to accepted/rejected).
    - Empty inputs give 0, never a ZeroDivisionError.
  - `@dataclass(frozen=True) Finding(area: str, metric: str, value: float, message: str, change: str)`.
  - `THRESHOLDS: dict[str, float]` with comments:
    - `eta_error_mean: 20`;
    - `turned_away_pct: 10`;
    - `no_show_pct: 5`;
    - `left_unseen: 1`;
    - `forwarded_pct_below: 60`;
    - `fill_spread: 0.45` (max − min fill rate).
  - `find_issues(metrics) -> list[Finding]`. It returns one finding per threshold crossed. It always appends the Data gaps finding: "No consultation timestamps → add `called_at` / `completed_at` to Booking". The changes are the spec's table column, verbatim in spirit.
  - `render(result: RunResult, *, variant: RunResult | None = None, markdown: bool = False) -> str`, with:
    - a header (seed, window, changed settings, the disclaimer line verbatim);
    - a metrics table (one column, or Baseline | Variant | Δ with `variant`);
    - a findings list.

- [ ] **Step 1: Write the failing tests** using hand-made `RunResult`s (no DB):
  - `test_turned_away_and_lost_revenue`: 3 `turned_away` with fee 300 give `turned_away == 3`, `lost_revenue == 900`.
  - `test_eta_error_uses_wait_minus_eta`: arrived eta=10 and finished waited=35 give `eta_error_mean == 25`.
  - `test_empty_run_has_zero_metrics_not_errors`.
  - `test_findings_fire_at_thresholds`: `eta_error_mean=25` produces an "Waiting" finding whose `metric == "eta_error_mean"`; `eta_error_mean=5` does not.
  - `test_data_gap_finding_always_present`.
  - `test_render_has_disclaimer_and_compare_columns`: `render(a, variant=b)` contains the disclaimer verbatim, `"Baseline"`, `"Variant"`, and `"seats: 20 → 30"`.
  - `test_render_is_deterministic`: two calls on equal results give equal strings.
- [ ] **Step 2: Run** `… pytest simulation/tests/test_report.py -v`. Expected: an ImportError.
- [ ] **Step 3: Implement** `report.py`.
- [ ] **Step 4: Run** it again. Expected: pass.
- [ ] **Step 5: Commit**: `feat(simulation): metrics, threshold findings and the report`.

### Task 5: `simulate` command (end of PR A)

**Files:**
- Create: `backend/simulation/management/__init__.py`, `management/commands/__init__.py`, `management/commands/simulate.py`, `backend/simulation/tests/test_command.py`

**Interfaces:**
- Consumes: `SimSettings.with_overrides`, `run`, `compute_metrics`, `find_issues`, `render`.
- Produces the CLI:
  - `simulate [--days N=3 (1–14)] [--start YYYY-MM-DD] [--seed N=7] [--set k=v ...] [--compare] [--out PATH] [--keep]`.
  - The default start is `today + 3`, after the demo's own sessions (today … today+2), so the engine creates every session.
  - Doctors: `Doctor.objects.visible_to_patients().order_by("pk")`.
- Behaviour:
  - With no `--keep`, everything runs in `transaction.atomic()` with `transaction.set_rollback(True)`.
  - `--compare` runs the baseline then the variant, each in its own rolled-back atomic block, with the same seed.
  - `--out` writes `render(..., markdown=True)` to the file. The terminal always gets the plain render.
  - Errors are `CommandError`:
    - no doctors → "No doctors to simulate. Run `python manage.py seed_demo` first.";
    - bad `--set` → the `ValueError` text;
    - `--compare` without `--set`;
    - `--compare` with `--keep`.

- [ ] **Step 1: Write the failing tests** (call `call_command("seed_demo", "--history", "0")` once in a fixture; that flag exists only after Task 6, so use plain `seed_demo` here and switch the fixture to `--history 0` in Task 6):
  - `test_simulate_prints_report_and_rolls_back`: the output contains the disclaimer and "Findings"; `Booking.objects.count()` is unchanged, and so is `User.objects.filter(email__startswith="sim-patient-").count()`.
  - `test_keep_keeps_and_second_keep_reuses_patients` (Review Focus 5): `--keep --days 1` twice raises no error, and the bookings count increases both times.
  - `test_compare_shows_both_columns`: `--set seats=30 --compare --days 1` output contains "Baseline" and "seats: 20 → 30".
  - `test_out_writes_markdown(tmp_path)`: the file starts with `# ` and contains `|`.
  - `test_errors_are_friendly` (Review Focus 1, 2), parametrized:
    - an empty DB (no seed);
    - `--set sets=3`;
    - `--set seats=abc`;
    - `--compare` alone;
    - `--compare --keep --set seats=3`;
    - each raises `CommandError`.
  - `test_same_seed_same_report`: two runs' stdout are equal.
- [ ] **Step 2: Run** `… pytest simulation/tests/test_command.py -v`. Expected: it fails because the command is unknown.
- [ ] **Step 3: Implement** `simulate.py`.
- [ ] **Step 4: Run** the full suite plus ruff. Then try it on the dev data:
  `docker compose -p smartcare-sim run --rm web sh -c "python manage.py migrate -v0 && python manage.py seed_demo && time python manage.py simulate && python manage.py simulate --set seats=30 --compare"`.
  - Expected: the report prints in well under a minute, and at least the Waiting and Data gaps findings appear.
  - If no finding fires at the defaults, tune the `SimSettings` defaults, not the thresholds, and note it in the commit.
- [ ] **Step 5: Commit**: `feat(simulation): simulate command with what-ifs, compare and Markdown output`. Commit the spec (with its status line changed to "Approved by Marwan · 2026-12-02") and this plan in a first `docs:` commit if not already done.

### Task 6: `seed_demo` simulated history (PR B)

**Files:**
- Modify: `backend/dashboards/management/commands/seed_demo.py` (`add_arguments`, `handle`, `_seed_history`)
- Modify: `backend/dashboards/tests/test_seed_demo.py` (the `seed()` helper and new tests)
- Modify: `backend/simulation/tests/test_command.py` (the fixture uses `--history 0`)

**Interfaces:**
- Consumes: `run`, `SimSettings`.
- Produces: `seed_demo --history N` (an int, default `HISTORY_DAYS = 7`, `N >= 0`; negative → `CommandError`).
- Behaviour:
  - `handle` runs `_seed_simulated_history(days)` after `_seed_history()` and before `_seed_complaints()`. That way complaints keep real timestamps, and the global `random` sequence for every hand-crafted row is untouched: the engine uses its own `Random(SEED)`.
  - Doctors: all except `doctor@`.
  - Days: `today − N … today − 1`.
  - Settings: `HISTORY_SETTINGS = SimSettings(demand=6)`. Lower it if the time budget below isn't met.
  - `_seed_history` skips the other doctors' hand-crafted `OTHER_DOCTORS_PAST_DAYS` that are `<= N`, so the engine creates those days' sessions without overlapping. Day 10 stays, so the 14-day chart still has bars beyond the week.
  - It prints one line: `"  {N} days of simulated history: {b} bookings, {p} prescriptions, {r} pharmacy requests"`.

- [ ] **Step 1: Write the failing tests.** Change the `seed(*args)` helper to call `call_command("seed_demo", "--history", "0", *args, …)`, so the existing tests keep their exact counts. Add:
  - `test_history_zero_is_todays_demo`: `--history 0` gives `User.objects.filter(email__startswith="sim-patient-").count() == 0`.
  - `test_history_adds_past_days_without_touching_hand_crafted_rows`:
    - seed with `--history 0` and snapshot `patient@`'s bookings (date, token, status) and `doctor@`'s sessions;
    - `--flush` with `--history 2`;
    - the snapshot is unchanged;
    - other doctors have completed bookings on `today−1` and `today−2` by sim patients;
    - the demo queue test's facts still hold (token 5, now serving 2).
  - `test_default_seed_includes_a_week` (calls `call_command("seed_demo")` directly):
    - bookings exist on each of the past 7 days;
    - every email ends in `@smartcare.test`;
    - `timezone.now()` is real afterwards (Review Focus 4);
    - the complaints' `replied_at` are within a minute of now.
  - `test_reseed_without_flush_skips` and `test_flush_removes_sim_patients` (Review Focus 5): flush then `--history 0` leaves no `sim-patient-` users.
  - `test_negative_history_is_an_error`.
- [ ] **Step 2: Run** `… pytest dashboards/tests/test_seed_demo.py -v`. Expected: the new tests fail because `--history` is unknown.
- [ ] **Step 3: Implement** the changes above.
- [ ] **Step 4: Verify.**
  - Run the full suite and ruff.
  - Then measure the time budget: `docker compose -p smartcare-sim run --rm web sh -c "python manage.py migrate -v0 && time python manage.py seed_demo --flush --history 0 && time python manage.py seed_demo --flush"`.
  - Expected: the second run is at most ~5 s slower. If not, lower `HISTORY_SETTINGS.demand` and re-measure. Record both timings in the PR body.
- [ ] **Step 5: Commit**: `feat(seed_demo): a simulated past week by default (--history N)`.

### Task 7: Watch mode (PR C)

**Files:**
- Modify: `backend/simulation/management/commands/simulate.py`
- Modify: `backend/simulation/tests/test_command.py`

**Interfaces:**
- Consumes: `run(..., start=, end=, pace=)`.
- Produces: `simulate --watch [--minutes M=240] [--pace SECONDS=2.0]`.
  - The sessions are today's sessions that are live now (`starts_at() <= now < ends_at()`) of visible doctors other than `doctor@`.
  - It plays from now to `min(now + M, last live session end)`, with demand limited to same-day bookings for those sessions.
  - There is no outer transaction: each service call commits on its own, so the dashboards update.
  - It prints one line per event (`HH:MM  Dr X  called token 4`) and the report at the end.
- Errors (`CommandError`):
  - `--watch` with `--set`, `--compare`, `--keep`, `--days` or `--start`;
  - no live session right now → "No session is open right now (sessions run 08:00–22:00 IST). Try again then."

- [ ] **Step 1: Write the failing tests**, seeding with `--history 0` and monkeypatching `time.sleep` to a no-op:
  - `test_watch_moves_other_doctors_queues_and_keeps_results`:
    - freeze "now" with `patched_now(VirtualClock(today 10:00 IST))`;
    - `--watch --minutes 30 --pace 0`;
    - some session other than `doctor@`'s has `current_token > 0`;
    - `doctor@`'s live session still has `current_token == 2`.
  - `test_watch_refuses_other_flags` (parametrized) and `test_watch_outside_hours` (clock at 23:00).
- [ ] **Step 2: Run** them. Expected: fail.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the full suite and ruff.
  - Manual check on the main stack only if Marwan asks to watch it: `docker compose exec web python manage.py simulate --watch --minutes 10`, with the hospital dashboard open.
- [ ] **Step 5: Commit**: `feat(simulation): --watch plays today's queues live`.

### Task 8: Docs and screenshots (PR D)

**Files:**
- Modify: `README.md`, `CHANGELOG.md`
- Replace: `docs/screenshots/web-admin-overview.png`, `docs/screenshots/web-pharmacy-requests.png`

- [ ] **Step 1: README.**
  - The Quickstart demo paragraph: add "…plus a simulated past week of visits by synthetic patients (`--history 0` to skip it)".
  - Demo logins table, Pharmacy row: "One new request in the inbox" becomes "New requests in the inbox".
  - A new section "Business simulation" (≤ 15 lines):
    - what it is (MiroFish-inspired idea, rule-based personas, real services, no AI);
    - the three commands `simulate`, `simulate --set seats=30 --compare --out report.md`, `simulate --watch`;
    - the disclaimer line;
    - "rolled back unless `--keep`".
- [ ] **Step 2: CHANGELOG** `Unreleased` → Added: the simulate command, what-ifs, the watch mode, and the seed_demo history.
- [ ] **Step 3: Screenshots.**
  - Reseed the worktree's stack with defaults.
  - Serve it on a free port: `docker compose -p smartcare-sim run --rm -p 8001:8000 web sh -c "python manage.py migrate -v0 && python manage.py seed_demo --flush && python manage.py runserver 0.0.0.0:8000"`, in the background.
  - Retake the two images at the same viewport and crop as the existing `web-*.png`, using Playwright (`uv run --with playwright==1.55.0`, logins admin@ / pharmacy@).
  - Check that the README table still renders.
- [ ] **Step 4: Verify.**
  - Run the full suite, ruff and `pre-commit run --all-files`.
  - Run `docker compose -p smartcare-sim down -v`, then confirm with `docker ps -a` and `docker volume ls` that no `smartcare-sim` containers or volumes remain.
- [ ] **Step 5: Commit**: `docs: business simulation in the README, changelog and screenshots`.
