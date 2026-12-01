# Architecture (v1.0-fyp)

Everything runs locally with `docker compose up`: one Django container and one PostgreSQL container. The Android
app is the only part outside Docker.

```mermaid
flowchart LR
    phone["📱 Patient app<br/>Flutter (Android)"]
    browser["🖥️ Browser<br/>admin · hospital · doctor · pharmacy"]

    subgraph web["web container: Django 5.2"]
        api["REST API (DRF)<br/>/api/… · JWT"]
        dash["Web dashboards<br/>templates + Bootstrap + htmx<br/>session login"]
        services["Service layer<br/>bookings · queue · payments (simulated)<br/>prescriptions · pharmacy · complaints"]
        ai["ai_suggest<br/>classifier + doctor ranking"]
    end

    db[("PostgreSQL 16<br/>db container · pgdata volume")]
    media[("media volume<br/>licence proofs, photos")]
    model[["specialization_clf.joblib<br/>trained in ml/"]]
    maps["Google Maps app<br/>(directions deep link)"]

    phone -- "HTTPS/HTTP + Bearer JWT" --> api
    browser -- "HTML, htmx polling every 5 s" --> dash
    api --> services
    dash --> services
    api --> ai
    ai --> model
    services --> db
    ai --> db
    dash --> media
    phone -. "opens" .-> maps
```

## How the parts divide the work

| Part | Who uses it | Code |
|---|---|---|
| REST API | The patient app only (`IsPatient` on every patient endpoint; staff tokens are refused at login) | `*/api.py`, `config/api_urls.py` |
| Web dashboards | Admin, hospitals, doctors, pharmacies (session login, role-checked mixins) | `*/views.py`, `dashboards/`, `templates/` |
| Service layer | Both of the above: every business rule lives here once and raises `DomainError` | `*/services.py`, `bookings/queue.py` |
| AI suggestion | `POST /api/ai/suggest/` | `ai_suggest/predictor.py`, `ai_suggest/ranking.py` |
| ML training | Offline, by a developer; produces the model file the backend loads | `ml/` |

## Request rules that hold everywhere

- **Errors:** services raise `DomainError` subclasses; the API returns `{"detail": "...", "code": "..."}` with the
  error's status; dashboards show the same message.
- **Ownership:** API querysets are filtered by the logged-in patient, so someone else's booking, prescription or
  pharmacy request is a **404**, never a 403.
- **Concurrency:** token numbers, payments, prescriptions and pharmacy actions lock their row
  (`select_for_update`) inside a transaction; database constraints back each rule up.
- **Time:** session dates and times are hospital time (`TIME_ZONE = Asia/Kolkata`); the app compares in that zone
  too.

## v2 (planned)

The same container image moves to Azure Container Apps with Azure Database for PostgreSQL, Key Vault and managed
identity, defined in Bicep. See the README's Azure section once chapter 2 starts.
