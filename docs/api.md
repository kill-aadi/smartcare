# REST API

The API serves the patient app. Interactive docs (Swagger UI) are at **<http://localhost:8000/api/docs/>** and the
OpenAPI schema at `/api/schema/`, generated from the code by drf-spectacular.

## Authentication

| Endpoint | Body | Returns |
|---|---|---|
| `POST /api/auth/register/` | `email, password, name, phone, gender, place?, date_of_birth?` | `201 {id, email}` |
| `POST /api/auth/token/` | `email, password` | `{access, refresh}`. Staff accounts get `401` "This app is for patients. Staff should use the web dashboard." |
| `POST /api/auth/token/refresh/` | `refresh` | `{access}` |
| `GET /api/me/` | | the patient's profile |

Send `Authorization: Bearer <access>` on every other call. Access tokens last 15 minutes, refresh tokens 7 days.
Every endpoint below is **patients only** (`403` for staff, `401` without a token).

## Endpoints

| Method and path | What it does |
|---|---|
| `GET /api/specializations/` | The 12 specialisations |
| `GET /api/doctors/?specialization=&hospital=` | Doctors patients can see (active, at approved hospitals) |
| `GET /api/doctors/<id>/sessions/` | That doctor's sessions that haven't ended, with `seats_left` |
| `GET /api/hospitals/?search=&lat=&lng=` | Approved hospitals; with `lat`/`lng`, nearest first with `distance_km` and `straight_line_minutes` |
| `GET /api/hospitals/<id>/` | One approved hospital |
| `GET /api/hospitals/<id>/pharmacies/` | Its pharmacies |
| `GET /api/bookings/` · `POST /api/bookings/` | My bookings · book `{session, description?}` → token |
| `GET /api/bookings/<id>/` | One of my bookings |
| `POST /api/bookings/<id>/cancel/` | Cancel (the token is never reused) |
| `POST /api/bookings/<id>/pay/` | Pay the fee (**simulated**) → `{reference, amount, provider}` |
| `GET /api/bookings/<id>/queue/` | `{token_no, current_token, ahead, eta_minutes, state}`; the app polls it every 15 s |
| `GET /api/prescriptions/` · `GET /api/prescriptions/<id>/` | My prescriptions with items and pharmacy requests |
| `GET /api/pharmacy-requests/` · `POST /api/pharmacy-requests/` | My requests · send a prescription `{prescription, pharmacy}` |
| `GET /api/pharmacy-requests/<id>/` | One request |
| `POST /api/pharmacy-requests/<id>/pay/` | Pay the pharmacy's price (**simulated**) |
| `GET /api/complaints/` · `POST /api/complaints/` | My complaints and replies · file one `{message}` |
| `POST /api/ai/suggest/` | `{symptoms, lat?, lng?}` → suggested specialisations and ranked doctors (below) |

Lists are not paginated (the result sets are small: one patient's own records, or at most 50 hospitals/doctors).

## Errors

Business-rule errors share one shape, with a machine-readable `code`:

```json
{"detail": "This session is full. Try another session.", "code": "session_full"}
```

| Status | Codes the API can return |
|---|---|
| 400 | `invalid_transition`, `session_in_past`, `wrong_hospital`, or DRF field errors `{"field": ["message"]}` (e.g. a blank complaint or symptom text) |
| 403 | `not_allowed` (not yours) |
| 404 | `session_not_found`, or plain not found, **including someone else's** booking, prescription or request (existence is never revealed) |
| 409 | `already_booked`, `session_full`, `already_paid`, `already_forwarded` |
| 503 | `model_unavailable` (AI model file missing or unreadable) |

The staff dashboards use the same error classes (e.g. `invalid_amount`, `already_prescribed`, `already_replied`) and
show the message instead of JSON.

## AI suggestion

`POST /api/ai/suggest/` with `{"symptoms": "itchy red scaly patches on my elbows", "lat": 10.52, "lng": 76.21}`:

- `symptoms` is trimmed; empty → `400`, more than 1000 characters → `400`. `lat` and `lng` come together or not at
  all.
- `suggestions`: the top 3 specialisations with probabilities.
- `confident`: the top probability is at least **0.40**. If not, `message` is "We're not sure — consider a General
  Physician." and the doctors listed are General Physicians.
- `doctors`: doctors of the top specialisation, ranked by a weighted score (higher is better):

  | Factor (lower is better) | Weight | Without location |
  |---|---|---|
  | Straight-line distance to the hospital | 0.5 | dropped |
  | Hours until the next session that hasn't ended and has a seat | 0.3 | 0.6 |
  | That session's fee | 0.2 | 0.4 |

  Each factor is min-max normalised across the candidates, and `score = Σ weight × (1 − normalised)`. Doctors with
  no bookable session are listed after every bookable one.
- `disclaimer`: "Not medical advice. SmartCare suggests which kind of doctor to see; it does not diagnose. In an
  emergency, contact your local emergency number."
- `model_version`: the model that answered (see [`ml/README.md`](../ml/README.md)).
