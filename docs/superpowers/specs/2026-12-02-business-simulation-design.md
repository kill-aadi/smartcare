# Business simulation ("MiroFish-lite") — design

Status: approved by Marwan · 2026-12-02

## Why

Marwan wants to decide what SmartCare would need to change or upgrade to work in the real world. Reading the code
can't show how the rules behave under load: how long people actually wait, how many get turned away, what no-shows
cost. A small simulation can. It borrows the core idea of [MiroFish](https://github.com/666ghj/MiroFish) (synthetic
agents with personas act in a world, then a report says what happened, and you can change one variable and compare)
at a fraction of its size.

Second use: the same simulation produces **richer demo data**. Today `seed_demo` hand-writes a small history; a
simulated past week makes the dashboards, the admin chart and screenshots look like a hospital that's actually used.

## Goals

1. `python manage.py simulate` plays a stretch of clinic time with synthetic patients and the demo doctors, through
   SmartCare's **real** business functions, and prints a short report of business findings, each pointing at a
   possible change.
2. What-ifs: change one or two settings and compare against the baseline with the same random seed.
3. `seed_demo` includes a simulated history of past days by default (richer demo data).
4. Optional watch mode: play today slowly (about 5–10 minutes for a session) so the doctor's dashboard visibly moves.

## Non-goals

- Realism or prediction. Numbers are "good enough to spot problems", not forecasts. The report says so.
- AI / LLM personas, API keys, knowledge graphs, chatting with agents, a simulation UI.
- Training data for the symptom classifier (Marwan chose richer demo data instead).
- Driving the HTTP API or the screens (covered by existing tests and the app's end-to-end test).
- AI routing accuracy (patients sent to the wrong speciality): left for later.
- Schema changes. If the simulation shows a field is missing (for example consultation timestamps), that becomes a
  recommendation, not part of this work.

## Anti-goals (would make it a failure even if it works)

- It needs a cloud account, a key or a long setup.
- It quietly differs from the real rules (a separate model of the business that drifts).
- It damages the hand-crafted demo state the README, screenshots and app tests rely on (`patient@`'s bookings and
  four prescriptions, `doctor@`'s live queue with tokens 1–6).
- The report presents simulated numbers as real measurements.

## Constraints

- MiroFish is AGPL-3.0: take the idea only, copy no code.
- Runs inside the existing Docker setup with the existing dependencies (standard library `random` is enough).
- A run takes seconds in fast mode; up to 5–10 minutes is acceptable (Marwan: "the computer does the job").
- Deterministic: same `--seed` and settings give the same report.
- The existing test suite and CI stay green; new code is tested like the rest (pytest, ruff).

## Approaches considered

| | Approach | Trade-off |
|---|---|---|
| **A (chosen)** | A management command that runs agents on a virtual clock and calls the real service functions (`book_session`, `cancel_booking`, `pay_booking`, `call_next`, `complete_booking`, `mark_no_show`, `write_prescription`, `forward_prescription`, pharmacy actions). | Fast, repeatable, can't drift from the rules, and can write demo data. Skips HTTP and screens. |
| B | Bots that use the REST API over HTTP. | Most realistic, but the queue moves in real time (8 simulated hours = 8 hours) and it's hard to repeat. |
| C | A standalone model (Python + a simulation library) outside SmartCare. | Flexible what-ifs, but copies the rules, so it drifts; can't produce demo data. |

Marwan picked **A**.

## Design

### Shape

- New app `backend/simulation/`:
  - `world.py`: settings, the virtual clock, the random generator.
  - `agents.py`: patient and doctor personas and their decision rules.
  - `engine.py`: the event loop; it drives the services and records what happened.
  - `report.py`: metrics, findings and the Markdown/terminal report.
  - `management/commands/simulate.py`.
- No new models. The engine keeps its own event log in memory (who arrived when, when they were called, how long
  the consultation took), because SmartCare doesn't store those times.

### Time

- Booking functions already take `now=`/`today=`. Everything else reads `django.utils.timezone.now()`; the engine
  patches it to the virtual clock for the run (this also stamps `created_at`, `responded_at`, `paid_at`, …).
- Fast mode: the clock jumps from event to event.
- Watch mode (`--watch`): one virtual minute every 2 s or so (a 4-hour session ≈ 8 min), committing as it goes, on
  **today's** sessions of doctors other than `doctor@`, so the live demo queue is untouched.

### The world

- Hospitals, doctors, pharmacies: the existing demo world.
- Sessions: the demo sessions in the simulated window; for past days the engine creates them the same way
  `seed_demo` does (`create_session`).
- Patients: synthetic users `sim-patient-NNN@smartcare.test` (fictional, reserved domain), created once and reused.

### Personas (rules, not AI)

Patients, each with a probability mix set from the settings:

| Persona | Behaviour |
|---|---|
| Planner | Books 1–3 days ahead, arrives on time, almost never misses. |
| Same-day | Books the same morning; takes any seat left. |
| Price-sensitive | Prefers the cheapest doctor in the speciality. |
| Distance-sensitive | Prefers the nearest hospital. |
| Flaky | Higher chance to cancel late or not turn up. |

Every patient has a needed speciality (weighted toward General Physician), pays at booking with some probability,
and gives up if no seat is free in their acceptable window (counted as **turned away**). After a completed visit
with a prescription, they forward it to a pharmacy with some probability; the pharmacy accepts or rejects, the
patient pays and collects with some probability and delay.

Doctors: consultation length drawn around a personal pace (some faster, some slower than the session's
`avg_consult_minutes`); they call the next token, prescribe (most visits) or complete, and mark no-show when the
patient isn't there. They stop at the session's end time; anyone still waiting is **left unseen**.

### What-ifs

`--set key=value`, repeatable, for example `seats=30`, `consult_minutes=12`, `no_show_rate=0.05`,
`same_day_share=0.4`, `pay_upfront_rate=0.9`. `--compare` runs the baseline and the variant with the same seed and
prints the two columns side by side.

### The report

Printed to the terminal; `--out report.md` also writes Markdown. Header: settings, seed, window, and the line
"Simulated with synthetic patients; use the numbers to spot problems, not as forecasts."

| Area | Metrics | Example finding → possible change |
|---|---|---|
| Waiting | Real wait vs the ETA shown at arrival (mean, 90th percentile) | ETA off by 20+ min → estimate from recent consultation times instead of a fixed number |
| Capacity | Fill rate per session; turned away; revenue lost to full sessions | Mornings full, evenings half empty → move or resize sessions |
| No-shows & cancellations | Counts, seats wasted, unpaid fees | No-shows cost ₹N → reminders or a deposit |
| Doctor load | Overrun minutes; patients left unseen at closing | Patients silently left unseen → close-out handling, or record consultation times |
| Pharmacy | Forwarded / accepted / paid / collected, turnaround | Half the prescriptions never reach a pharmacy → nudge in the app |
| Data gaps | What the real system could not measure | No consultation timestamps → add `called_at` / `completed_at` |

Findings come from simple, documented thresholds in `report.py`; each names the metric that triggered it.

### Richer demo data

- `seed_demo` now includes a simulated history of the **past 7 days by default** (Marwan's decision), run by the
  engine in fast mode and **kept**. `--history N` changes the number of days; `--history 0` gives today's demo
  exactly as before.
- The hand-crafted demo rows are created first and stay exactly as they are; simulated history uses only
  `sim-patient-*` accounts and other doctors' past sessions, never `patient@`'s or `doctor@`'s live session.
- It must stay quick: the default history adds at most a few seconds to `seed_demo`, because it runs in the
  Quickstart.
- Knock-on work in the same change: existing tests that count demo rows are updated (or pass `--history 0`); the
  app's end-to-end test keeps working because `patient@`'s data is untouched; the README screenshots that show
  counts or the admin chart are retaken; the README's description of the demo data mentions the simulated week.

### Where results go

- `simulate` runs in a transaction that is **rolled back** unless `--keep` is given, so trying what-ifs never
  changes the database.
- `--watch` and `seed_demo`'s history keep their results by design.

### Testing

- Unit tests: persona rules with a fixed seed; metric and finding calculations on hand-made event logs.
- An integration test: a tiny scenario (one doctor, one session, ten patients) runs through the real services and
  the report has the expected counts; running it twice with the same seed gives the same report.
- `seed_demo --history 2` in a test: the hand-crafted demo rows are unchanged and history exists for other doctors;
  `seed_demo --history 0` matches today's demo.

## Decided by Marwan

- Approach A.
- Richer demo data, not classifier training data.
- Short, good-enough runs; a run may take up to 5–10 minutes.
- Simulated history is in `seed_demo` by default.

## Left to the builder

- Exact probability defaults and thresholds (keep them in one settings table with comments).
- Report formatting.
- How watch mode chooses its sessions, within the rule above.

## My calls (Claude), not discussed with Marwan

- Approach A details: a new `simulation` app, no schema changes, in-memory event log.
- Rule-based personas (the five above) and the six report areas.
- Rollback by default; `--keep` to keep.
- AI routing accuracy left out of the first version.
