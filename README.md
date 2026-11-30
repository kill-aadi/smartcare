# SmartCare

A hospital management system connecting admins, hospitals, doctors, pharmacies and patients — my BSc Computer
Science final-year project, rebuilt properly and then migrated to Azure.

[![CI](https://github.com/kill-aadi/smartcare/actions/workflows/ci.yml/badge.svg)](https://github.com/kill-aadi/smartcare/actions/workflows/ci.yml)

> 🚧 **Rebuild in progress — milestone 6 of 7.** This README only describes what the code does today.

## The story

SmartCare was my final-year project (2025–26). The original source code was lost; only the report survived. This
repository rebuilds it feature by feature (chapter 1, tag `v1.0-fyp`) and then migrates it to Azure Container Apps
with infrastructure as code (chapter 2, tag `v2.0-azure`).

## Architecture

_Coming in milestone 7._

## Features by role

| Role | Where | What works today |
|---|---|---|
| Admin | Web dashboard | Overview with system counts and a 14-day bookings chart; approve or reject hospital registrations (with reason), view licence proofs, list users; read and answer complaints |
| Hospital | Web dashboard | Self-register with licence upload and map coordinates; once approved, add/edit/deactivate its doctors, add pharmacies and see its doctors' bookings by date; file complaints to the admin |
| Doctor | Web dashboard | Create consulting sessions (date, time, fee, capacity); run today's live queue: **Call next**, mark consultation complete or no-show (updates every 5 s); write structured prescriptions (diagnosis + medicine lines), which completes the consultation; file complaints |
| Pharmacy | Web dashboard | Inbox of prescriptions forwarded by patients: accept with a price or reject, mark paid at the counter, mark collected; file complaints |
| Patient | Android app ([`mobile/`](mobile/README.md), Flutter) on the REST API | Register, log in with JWT, browse specialisations, doctors and approved hospitals sorted by distance; see a doctor's sessions and seats left; book (atomic, sequential token numbers), cancel, pay (simulated) and follow the live queue ("token 5 · now serving 2 · ~30 min"); read prescriptions, forward one to a pharmacy at the same hospital, follow and pay the request (simulated); file complaints and read replies; **AI suggestion**: describe symptoms, get the kind of doctor to see and ranked doctors nearby |

Pending or rejected hospitals see a status page instead of their dashboard, and nothing of theirs is visible to
patients.

Payments are **simulated**: "Pay" records a `SIM-…` reference and marks the booking or pharmacy bill paid; no money moves
([ADR 0008](docs/adr/0008-simulated-payments.md)). Waiting times are estimates (tokens to go × the doctor's
average minutes per patient), never promises.

## AI suggestion

`POST /api/ai/suggest/` takes a patient's symptoms in plain English and returns the three most likely
specialisations with probabilities, plus doctors of the top one ranked by distance (0.5), soonest free session (0.3)
and fee (0.2). Below 40% confidence it answers **"We're not sure — consider a General Physician."** and lists GPs.

The model is a small TF-IDF + logistic-regression classifier trained on the Apache-2.0
`gretelai/symptom_to_diagnosis` dataset. On the dataset's 212 held-out descriptions it scores **94.3% accuracy**
(macro-F1 0.956). Those descriptions are long and LLM-written like the training data; short everyday sentences
usually score below 40% and fall back to a GP. The [model card](ml/README.md) has the confusion matrix and every
limitation, and [ADR 0009](docs/adr/0009-classifier-over-bert-claim.md) explains why it replaced the original
report's BERT claim.

> **Not medical advice.** SmartCare suggests which kind of doctor to see; it does not diagnose. In an emergency,
> contact your local emergency number.

## Tech stack

| Layer | Technology |
|---|---|
| Backend | Python 3.12, Django 5.2, Django REST Framework, drf-spectacular (OpenAPI) |
| Database | PostgreSQL 16 |
| Local runtime | Docker Compose |
| Web UI | Django templates, Bootstrap 5, htmx, Chart.js (vendored) |
| Mobile | Flutter 3.50 (Android), Riverpod, go_router, Dio, flutter_secure_storage |
| ML | scikit-learn (TF-IDF + logistic regression), trained in [`ml/`](ml/README.md) |
| Quality | pytest, ruff, pre-commit, GitHub Actions |


## Quickstart

You only need [Docker](https://docs.docker.com/get-docker/).

```bash
git clone https://github.com/kill-aadi/smartcare.git
cd smartcare
docker compose up
```

On Linux, first copy `.env.example` to `.env` and set `APP_UID`/`APP_GID` to your `id -u`/`id -g`, so the
container can write to the mounted source folder.

In a second terminal, load the demo data:

```bash
docker compose exec web python manage.py seed_demo          # add --flush to recreate it
```

The demo creates sessions for today (08:00–15:00 and 15:00–22:00 IST), tomorrow and the day after, with
some of today's seats already booked, plus past consultations with prescriptions, pharmacy requests
in every state and a few complaints. Reseed with `--flush` on another day to move them to the new dates.

For the patient app, see [`mobile/README.md`](mobile/README.md) (`flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000`
on the Android emulator).

Then open <http://localhost:8000/> for the dashboards and <http://localhost:8000/api/docs/> for the interactive API
documentation. No `.env` file is needed; copy `.env.example` to `.env` if you want to override the defaults.

### Demo logins

All demo data is fictional: hospital names contain "Demo", people are generated by Faker, and every email uses the
reserved `.test` domain. Every account's password is `demo-pass-123`.

| Role | Email | Notes |
|---|---|---|
| Admin | `admin@smartcare.test` | Also works for `/django-admin/` |
| Hospital | `hospital@smartcare.test` | Riverside Demo Hospital (approved) |
| Hospital | `pending-hospital@smartcare.test` | Awaiting approval |
| Hospital | `rejected-hospital@smartcare.test` | Rejected, with a reason |
| Doctor | `doctor@smartcare.test` | General Physician at Riverside. **Today** shows a live queue: now serving 2 of 6 (try **Write prescription**) |
| Pharmacy | `pharmacy@smartcare.test` | Riverside's pharmacy. One new request in the inbox |
| Patient | `patient@smartcare.test` | Log in on the Android app (or the API). Holds token 5 in `doctor@`'s queue today; has 4 past prescriptions (one priced by the pharmacy, waiting to be paid; one not sent yet) |

## What I improved since uni

_Coming in milestone 7._

## Azure

_Chapter 2 (`v2.0-azure`)._

## Testing and CI

```bash
cd mobile && flutter analyze && flutter test   # patient app (unit + widget tests)
docker compose run --rm web pytest            # tests (against the real Postgres container)
docker compose run --rm web pytest --cov      # with coverage
docker compose run --rm web sh -c "ruff check . && ruff format --check ."
```

Every pull request runs lint, format check, tests with coverage (gate: 80% on business-logic modules), a Docker
build, and the Flutter format/analyze/test job in GitHub Actions.

## Architecture decisions

Key decisions are recorded as short ADRs in [`docs/adr/`](docs/adr/README.md).

## How this was built

The SmartCare concept, original design and final-year report are my own work. The original code was lost, so this
rebuild is AI-assisted (written with Claude from a design I approved) and reviewed milestone by milestone: each
milestone has a walkthrough in [`docs/walkthroughs/`](docs/walkthroughs/) that I read, questioned and approved
before merging, so I can explain every part.

## Licence

[MIT](LICENSE)
