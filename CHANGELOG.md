# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added
- Public landing page at `/` (the five roles, how a visit works, project facts); logged-in staff still go straight
  to their dashboard.
- One-click demo accounts on the login page, only when `DEBUG` is on.
- Web theme: Atkinson Hyperlegible (vendored, OFL), calm cyan + green palette that passes WCAG AA, visible focus
  rings, current-page marker in the nav, softer status badges; Lucide icon sprite (vendored, ISC).
- Business simulation: `python manage.py simulate` plays clinic days with rule-based synthetic patients and
  doctors through the real services and reports findings (waiting vs ETA, capacity, no-shows, doctor overrun,
  pharmacy funnel, data gaps); `--set key=value` what-ifs with `--compare`, `--out` Markdown, `--keep`, and
  `--watch` to play today's queues live.
- `seed_demo` adds a simulated past week by default (`--history N`, `0` for none).
- v2 groundwork (no Azure account needed yet): a production image (`prod` target: gunicorn, whitenoise,
  `/healthz`); passwordless Postgres, Blob media and HTTPS settings switched on by environment variables;
  Bicep for the Azure demo (`infra/`) with `up.sh`/`down.sh` and template tests in CI; an OIDC deploy workflow
  and Bicep what-if on infra PRs, both off until `AZURE_ENABLED`; the Azure account checklist and migration log
  (`docs/migration/`); ADR 0011.

### Fixed
- The dashboard header no longer scrolls sideways on a 375px phone screen.

## [1.0.0-fyp] - 2026-11-30

The final-year project rebuilt: Django API and staff dashboards, Flutter patient app, PostgreSQL, Docker.

### Added
- Release signing for the Android app from a local, git-ignored `key.properties`; a network security config limits
  Android-stack cleartext http to the emulator host and localhost (Dart's HTTP client doesn't enforce it; v2 uses
  HTTPS).
- Architecture, data-model (ERD) and API docs, and a summary of the original FYP and what changed.
- Final README: architecture diagram, what improved since uni, testing/CI results, walkthrough index.
- Flutter patient app (`mobile/`, Android): login/registration, symptom check with AI suggestions and the
  disclaimer, hospitals nearby with directions, sessions and booking with simulated payment, My Bookings with a
  live token queue, prescriptions with pharmacy forwarding and payment, complaints.
- Authenticated API client with single-flight token refresh; tokens in secure storage.
- End-to-end integration test on the emulator against the real backend, with screenshots.
- CI `mobile` job (format, analyze, test); ADR 0010 (map deep links now, Azure Maps later).
- `ml/` project: pinned, checksum-verified Apache-2.0 symptom dataset, disease → specialisation mapping, training
  script, notebook and model card (held-out accuracy 0.9434, macro-F1 0.9562, with limitations).
- AI suggestion: `POST /api/ai/suggest/` returns top-3 specialisations, a confidence flag with the GP fallback
  below 0.40, explainably ranked doctors (distance, soonest free session, fee) and the medical disclaimer.
- ADR 0009 (a small classifier instead of the original report's BERT claim).
- Prescriptions: doctors write symptoms, diagnosis, notes and medicine lines (HTMX "Add medicine"); saving
  completes the booking in the same transaction; one prescription per booking.
- Pharmacy requests: patients forward a prescription to a pharmacy at the same hospital; the pharmacy accepts with
  a price or rejects, marks paid at the counter and collected; one open request per prescription.
- Simulated pharmacy payments; `Payment` covers a booking or a pharmacy request (exactly one, enforced in the DB).
- Pharmacy dashboard inbox scoped to the pharmacy's own requests.
- Patient API for prescriptions, pharmacy requests (forward, list, detail, pay) and complaints.
- Complaints from every role; admin replies once and the sender is emailed (console backend).
- Admin overview: system counts and a 14-day bookings-per-day chart (Chart.js 4.6.1, vendored).
- `seed_demo` adds past consultations with prescriptions, pharmacy requests in every state and complaints.
- Consulting sessions: doctors add sessions (no overlaps, never in the past) on the dashboard.
- Booking with atomic, sequential token numbers per session (`select_for_update`); capacity, one active booking
  per patient per session, tokens never reused after a cancellation. Concurrency test with 10 threads.
- Live queue: doctor's Today page with Call next, mark complete and no-show, polled every 5 s with HTMX.
- Simulated payments (`SIM-…` references, double tap safe) and ADR 0008.
- Patient booking API: doctor sessions with seats left, book, list, detail, cancel, pay and queue status.
- Hospital bookings page (by date).
- `seed_demo` adds sessions for three days and a live demo queue for `doctor@` / `patient@`.
- Hospital, doctor, specialisation (12 seeded), pharmacy and patient profile models.
- Hospital self-registration with licence upload (PDF/JPG/PNG, max 5 MB) and admin approve/reject with reason.
- Web dashboards: email login, role-based routing, pending/rejected pages, admin hospital review and user list.
- Licence proofs are admin-only; they're never served from the public media URL.
- Hospitals manage their own doctors (add, edit, deactivate) and pharmacies.
- Patient REST API: registration, JWT login (patients only), token refresh, `/api/me/`.
- Catalogue API: specialisations, doctors, approved hospitals with straight-line distance sort.
- `seed_demo` command with fictional, deterministic demo data and documented logins.
- ADR 0007 (JWT for the app, sessions for the web).
- Repository foundation: MIT licence, README skeleton, pre-commit hooks (ruff, whitespace, private-key check).
- Django 5.2 project with an email-login custom user and five roles.
- Service-layer error type (`DomainError`) that the API turns into `{"detail", "code"}` JSON.
- OpenAPI schema and Swagger UI at `/api/docs/`.
- Docker Compose dev environment (PostgreSQL 16 + Django) that runs without a `.env` file.
- GitHub Actions CI: lint, format check, tests with coverage gate, Docker build.
- ADRs 0001–0006 for the upfront decisions.

### Fixed
- A demo-queue test failed every night between 22:00 and midnight IST.
- Mobile: bookings whose session had ended still offered Cancel and Pay (now checked in hospital time).
- Mobile: a token refresh that failed on the network logged the patient out; Pay/Cancel could be double-tapped;
  the queue card could show a stale position with no warning.
- AI: a damaged model file stopped Django starting; the model card overstated two results.
- Prescriptions could be written for a patient who hadn't been called; a double click could drop a medicine row.

[Unreleased]: https://github.com/kill-aadi/smartcare/compare/v1.0-fyp...HEAD
[1.0.0-fyp]: https://github.com/kill-aadi/smartcare/releases/tag/v1.0-fyp
