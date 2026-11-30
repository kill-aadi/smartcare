# The original final-year project

SmartCare was my BSc Computer Science final-year project (2025–26). The source code was lost; only the project
report survives. This page summarises what the report described and what the rebuild changed. The report itself
isn't in the repo: its screenshots contain classmates' names.

## What the original described

- **Five roles:** admin, hospital, doctor, pharmacy and patient.
- **Hospitals** registered with a licence proof and were approved by the admin, then added their doctors and
  pharmacy.
- **Doctors** published consulting times; **patients** booked them, got a **token number**, paid, and followed a
  **live queue** ("now serving").
- **AI doctor suggestion:** a patient described symptoms and the system suggested which kind of specialist to see.
  The report claimed a BERT model with 92% accuracy.
- **Prescriptions** written by the doctor were **forwarded to a pharmacy**, which priced them for the patient.
- **Complaints** to the admin.
- **Map directions** to the hospital through the Google Maps API.
- **Stack:** a Django backend with a Flutter app, a MySQL database (PostgreSQL was listed as an option), AWS
  hosting, and multi-factor login (TOTP).

## What changed and why

| Original | Rebuild (`v1.0-fyp`) | Why |
|---|---|---|
| MySQL | PostgreSQL 16 | Listed as an option in the report; better constraints (partial unique indexes), and it maps to Azure Database for PostgreSQL in v2 ([ADR 0002](adr/0001-postgresql-over-mysql.md)) |
| "BERT, 92% accuracy" (never built) | TF-IDF + logistic regression, **94.3% on a held-out test set**, with its limits written down | A claim I can reproduce and explain; small enough to ship inside the backend ([ADR 0009](adr/0009-classifier-over-bert-claim.md), [model card](../ml/README.md)) |
| AWS | Local Docker in v1; **Azure** Container Apps in v2 | Azure is my career and certification path (AZ-900 → AI-200) |
| MFA / TOTP | Dropped | Out of scope for a portfolio rebuild; JWT for the app, sessions for the web ([ADR 0007](adr/0007-jwt-for-mobile-session-for-web.md)) |
| Google Maps API | Keyless deep link for directions, straight-line time estimates; Azure Maps in v2 | No API key in the APK, no billing ([ADR 0010](adr/0010-maps-deep-links-now-azure-maps-later.md)) |
| Payment step | **Simulated** payments, labelled everywhere | No merchant account; the flow and the double-tap rule are still real ([ADR 0008](adr/0008-simulated-payments.md)) |
| "Consulting Time" table | `ConsultingSession` with capacity, current token and average minutes | Needed for seats left, the queue and the ETA |
| Screenshots with real classmates' data | Fictional, seeded demo data only (`seed_demo`, `.test` emails, hospitals named "Demo") | Privacy |
| Django + Flutter | Django templates + Bootstrap + htmx for staff; Flutter app for patients only | Same stack family, fewest moving parts ([ADR 0002](adr/0002-django-templates-htmx-over-spa.md)) |

## What the rebuild adds that the report didn't have

Tests (over 400 across backend, ML and app), CI on every pull request, Docker, OpenAPI docs, database
constraints and row locks for the booking and payment rules, an end-to-end test of the app on an emulator,
architecture and data-model diagrams, ADRs, and a walkthrough per milestone.
