# Walkthrough 07 — Docs pass and the v1.0-fyp release

## What was built

- **Reference docs:**
  - [`docs/architecture.md`](../architecture.md): a Mermaid container diagram and the four rules every request
    follows (error format, 404 for other people's records, row locks, hospital time).
  - [`docs/erd.md`](../erd.md): the data model as a Mermaid ER diagram, listed from the real Django models, plus the
    constraints the database enforces.
  - [`docs/api.md`](../api.md): every endpoint, authentication, the `{detail, code}` error format with the real
    codes, and the AI ranking weights.
  - [`docs/original-fyp.md`](../original-fyp.md): what the original report described and a "what changed and why"
    table.
- **Release signing for the Android app:**
  - Gradle reads a git-ignored `mobile/android/key.properties`; the keystore lives outside the repo.
  - A network security config limits Android-stack cleartext http in release builds to `10.0.2.2` and
    `localhost`, because v1 has no hosted backend (Dart's HTTP client doesn't apply it; see the questions). Debug
    builds have their own permissive config.
  - The signed `app-release.apk` (version 1.0.0) goes on the GitHub release.
- **Final README:** screenshots up front, an architecture diagram, "What I improved since uni" (including the
  dropped claims), testing and CI with the numbers CI actually reports, and a walkthrough index.
- **CHANGELOG** `1.0.0-fyp`; after this merges, the **`v1.0-fyp` tag** and the **GitHub release**.

## How one request flows

**Someone opens the repo and follows the README's Quickstart to the first API call.**

1. `git clone` → `docker compose up`. Compose builds `backend/Dockerfile` (Python 3.12 + uv, locked dependencies)
   and starts `db` (PostgreSQL 16). `web` waits until `db` is healthy, runs `migrate`, then `runserver`. No `.env`
   is needed: every setting has a default in compose.
2. `docker compose exec web python manage.py seed_demo` creates the fictional demo world (hospitals named "Demo",
   `.test` emails, password `demo-pass-123`).
3. They open `http://localhost:8000/api/docs/`. drf-spectacular builds the OpenAPI schema from the serializers and
   views; [`docs/api.md`](../api.md) is the hand-written overview of the same endpoints.
4. `POST /api/auth/token/` with `patient@smartcare.test` returns the JWT pair, and `POST /api/ai/suggest/` with a
   symptom sentence returns suggestions, ranked doctors and the disclaimer.
5. Or they install `app-release.apk` from the release on an emulator, which reaches `http://10.0.2.2:8000` (the
   host machine). The release build's network config names that host for cleartext http.

## The files that matter

- `README.md`: the front page; every claim maps to a file, a test or a CI result.
- `docs/architecture.md` and `docs/erd.md`: the two diagrams to draw on a whiteboard.
- `docs/original-fyp.md`: the honest comparison with the original project.
- `mobile/android/app/build.gradle.kts`: release signing without committing a key.
- `CHANGELOG.md`: what's in `v1.0-fyp`.

## Likely interview questions

**What's the difference between your FYP and this repo?**
Same concept, roles and core flows, same stack family (Django and Flutter), rebuilt properly: PostgreSQL with real
constraints, row locks for tokens and payments, tests and CI, a measured classifier instead of the report's
unbuilt BERT claim, and an honest list of what was dropped (AWS, MFA, the Google Maps API, real payments).
`docs/original-fyp.md` has the full table.

**How do you sign the APK without putting the key in git?**
The keystore lives in my home folder. `android/key.properties` points at it and holds the passwords, and that file
is git-ignored (`git check-ignore` confirms it). Gradle loads it only if it exists, so CI and fresh clones fall back
to the debug key. I checked the built APK with `apksigner verify --print-certs`: its certificate matches the
keystore.

**Why does the release app allow plain http at all?**
In v1 there is no server on the internet: the backend runs in Docker on the developer's machine, which the emulator
reaches at `10.0.2.2`. The network security config allows http only to that host and `localhost`. I tested it and
found a limit worth stating: Dart's own HTTP client doesn't apply Android's per-host rules, so the real fix is an
HTTPS `API_BASE_URL`, which v2 provides.

**What numbers can you quote, and where do they come from?**
391 backend tests with 99.59% coverage of the business-logic modules, from the CI log on `main`. 41 app tests in the
same CI run. 11 ML tests, run locally. 94.3% held-out accuracy (macro-F1 0.956) from `ml/reports/metrics.json`. I
don't quote anything that isn't in a file or a CI log.

**What's next?**
Chapter 2: the same image on Azure Container Apps with Azure Database for PostgreSQL, Key Vault, managed identity
and Bicep. It gets deployed to capture evidence, then destroyed so there's no running bill.
