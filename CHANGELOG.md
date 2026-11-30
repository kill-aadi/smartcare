# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Fixed
- A demo-queue test failed every night between 22:00 and midnight IST.

### Added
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
