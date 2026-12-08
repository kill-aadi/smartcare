# SmartCare

A hospital management system connecting admins, hospitals, doctors, pharmacies and patients — my BSc Computer
Science final-year project, rebuilt properly; chapter 2 will migrate it to Azure.

[![CI](https://github.com/kill-aadi/smartcare/actions/workflows/ci.yml/badge.svg)](https://github.com/kill-aadi/smartcare/actions/workflows/ci.yml)

> **`v1.0-fyp`:** the final-year project rebuilt and complete. Chapter 2 (`v2.0-azure`) is in progress: the
> production image, Bicep and deploy pipeline are built and checked offline, waiting for the first deploy
> ([migration log](docs/migration/README.md)). This README only describes what the code does today.

<img src="docs/screenshots/web-landing.png" width="820" alt="SmartCare landing page: hero, the five roles, how a visit works, and project facts">

| Doctor dashboard: today's queue | Admin overview | Patient app: AI suggestion | Patient app: live queue |
|---|---|---|---|
| <img src="docs/screenshots/web-doctor-queue.png" width="300" alt="Doctor's Today page with Now serving and Call next"> | <img src="docs/screenshots/web-admin-overview.png" width="300" alt="Admin overview with stats and the bookings chart"> | <img src="docs/screenshots/m06-symptom-check.png" width="150" alt="Symptom check with suggested specialisations"> | <img src="docs/screenshots/m06-my-bookings.png" width="150" alt="My bookings with the live token queue"> |

More in [`docs/screenshots/`](docs/screenshots/).

## The story

SmartCare was my final-year project (2025–26). The original source code was lost; only the report survived. This
repository rebuilds it feature by feature (chapter 1, tag `v1.0-fyp`) and then migrates it to Azure Container Apps
with infrastructure as code (chapter 2, tag `v2.0-azure`).

## Architecture

```mermaid
flowchart LR
    phone["Patient app<br/>Flutter (Android)"] -- "REST + JWT" --> api["Django REST API"]
    browser["Browser<br/>admin · hospital · doctor · pharmacy"] -- "HTML + htmx" --> dash["Django dashboards"]
    api --> svc["Service layer<br/>bookings · queue · payments · prescriptions"]
    dash --> svc
    api --> ai["AI suggestion<br/>classifier + ranking"]
    svc --> db[("PostgreSQL 16")]
    ai --> model[["model file<br/>trained in ml/"]]
```

One Django container serves both the patient API and the staff dashboards; every business rule lives once in the
service layer. Details: [architecture](docs/architecture.md) · [data model](docs/erd.md) · [API](docs/api.md) ·
[the original FYP and what changed](docs/original-fyp.md).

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
in every state and a few complaints. It also plays a simulated past week of visits by synthetic patients (see
[Business simulation](#business-simulation)), so the dashboards and the admin chart have history; add
`--history 0` to skip it. Reseed with `--flush` on another day to move everything to the new dates.

For the patient app, see [`mobile/README.md`](mobile/README.md) (`flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000`
on the Android emulator).

Then open <http://localhost:8000/> for the landing page and the dashboards (in development, the login page has
one-click demo accounts for every staff role) and <http://localhost:8000/api/docs/> for the interactive API
documentation. No `.env` file is needed (except on Linux, above); copy `.env.example` to `.env` to override the defaults.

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
| Pharmacy | `pharmacy@smartcare.test` | Riverside's pharmacy. A new request in the inbox, plus a week of handled ones |
| Patient | `patient@smartcare.test` | Log in on the Android app (or the API). Holds token 5 in `doctor@`'s queue today; has 4 past prescriptions (one priced by the pharmacy, waiting to be paid; one not sent yet) |

## What I improved since uni

Honest about what changed, including the claims I dropped (full table in [docs/original-fyp.md](docs/original-fyp.md)):

- **The AI claim is now real and measured.** The report said "BERT, 92%"; that model was never built. The rebuild
  ships a TF-IDF + logistic-regression classifier with **94.3% accuracy on a held-out test set**, a model card that
  says where it fails (short everyday sentences fall back to "consider a General Physician"), and a disclaimer
  everywhere ([ADR 0009](docs/adr/0009-classifier-over-bert-claim.md)).
- **Booking can't double-book.** Token numbers are assigned under a row lock; a 10-thread test proves no two
  patients get the same token, and database constraints back the key rules.
- **Tests and CI:** every pull request runs the backend tests, a Docker build and the app's tests; the ML tests and
  an end-to-end run of the app on an emulator against the real backend run locally.
- **Privacy:** only fictional, seeded demo data; licence proofs are admin-only; another patient's records return 404.
- **PostgreSQL instead of MySQL** ([ADR 0001](docs/adr/0001-postgresql-over-mysql.md)).
- **Dropped:** AWS (Azure in chapter 2), MFA/TOTP (out of scope), the Google Maps API (a keyless directions link
  instead, [ADR 0010](docs/adr/0010-maps-deep-links-now-azure-maps-later.md)), and real payments (simulated and
  labelled, [ADR 0008](docs/adr/0008-simulated-payments.md)).

## Azure

_Chapter 2 (`v2.0-azure`), not started._ The plan: the same container image on Azure Container Apps with Azure
Database for PostgreSQL, Key Vault and managed identity, all in Bicep, deployed to capture evidence and then
destroyed so it never runs up a bill ([ADR 0003](docs/adr/0003-container-apps-over-app-service-aks.md),
[ADR 0004](docs/adr/0004-bicep-over-terraform.md)).

## Business simulation

A small, rule-based take on the idea behind [MiroFish](https://github.com/666ghj/MiroFish) (no code from it, no AI):
synthetic patients with simple personas (planners, same-day, price- or distance-sensitive, flaky) book, cancel,
turn up or don't, and doctors call, prescribe and run over, all through SmartCare's real service functions. The
report lists what a hospital would want to change, such as ETAs that are too optimistic, full sessions next to empty
ones, no-shows that cost fees, and patients left unseen at closing.

```bash
docker compose exec web python manage.py simulate                                     # 3 days, in seconds
docker compose exec web python manage.py simulate --set seats=30 --compare --out report.md   # what-if
docker compose exec web python manage.py simulate --watch            # play today's queues live (~2 s per minute)
```

_Simulated with synthetic patients; use the numbers to spot problems, not as forecasts._ A run is rolled back
unless you add `--keep`; `--watch` keeps what it does (it never touches `doctor@`'s queue). Design:
[docs/superpowers/specs/2026-12-02-business-simulation-design.md](docs/superpowers/specs/2026-12-02-business-simulation-design.md).

## Testing and CI

```bash
cd mobile && flutter analyze && flutter test   # patient app (unit + widget tests)
docker compose run --rm web pytest            # tests (against the real Postgres container)
docker compose run --rm web pytest --cov      # with coverage
docker compose run --rm web sh -c "ruff check . && ruff format --check ."
```

Every pull request runs, in GitHub Actions:

| Job | What | Last result on `main` |
|---|---|---|
| `backend` | ruff lint + format check, pytest against PostgreSQL with coverage (gate 80% on business-logic modules) | 391 passed, **99.59%** coverage |
| `docker` | builds the backend image | ✓ |
| `mobile` | `dart format`, `flutter analyze`, `flutter test` | 41 passed |

The ML project has its own tests (`cd ml && uv run pytest`, 11 tests; they download the dataset, so they run
locally). `mobile/integration_test/` drives the whole patient flow on an emulator against the real backend
([how](mobile/README.md#tests)).

## Architecture decisions

Key decisions are recorded as short ADRs in [`docs/adr/`](docs/adr/README.md).

## Walkthroughs

Each milestone has a walkthrough: what was built, one request followed through the code, the files that matter,
and likely interview questions. Start with [01](docs/walkthroughs/01-foundation.md) or jump to
[booking and the queue](docs/walkthroughs/03-booking-queue.md), [AI suggestion](docs/walkthroughs/05-ai-suggest.md)
or [the mobile app](docs/walkthroughs/06-mobile.md), and [the release](docs/walkthroughs/07-docs-release.md).

## How this was built

The SmartCare concept, original design and final-year report are my own work. The original code was lost, so this
rebuild is AI-assisted (written with Claude from a design I approved) and reviewed milestone by milestone: each
milestone has a walkthrough in [`docs/walkthroughs/`](docs/walkthroughs/) that I read, questioned and approved
before merging, so I can explain every part.

## Licence

[MIT](LICENSE)
