# SmartCare patient app (Flutter, Android)

The patient side of SmartCare. It talks only to the Django REST API (`/api/…`), with JWT login. Staff (admin,
hospitals, doctors, pharmacies) use the web dashboards and are turned away here with "This app is for patients.
Staff should use the web dashboard."

| Screen | What it does |
|---|---|
| Login / Register | Email login; registration logs you straight in |
| Symptom check | Describe symptoms → top 3 specialisations with percentages, the "not sure" banner below 40%, ranked doctors; the medical disclaimer is always shown |
| Find hospitals | Search, nearby first (distance and a straight-line time estimate), hospital page with Directions and its doctors |
| Doctor's sessions → book | Seats left → book → your token → Pay (simulated) |
| My bookings | Live queue for today's bookings ("Your token 7 · Now serving 4 · ~30 min", refreshed every 15 s while open), Pay, Cancel, Directions |
| Prescriptions | Medicines, send to a pharmacy at the same hospital, follow the request, pay the pharmacy (simulated) |
| Complaints | Send one, read the admin's reply |

## Run it

You need Flutter 3.50 (stable), the Android SDK and an emulator (or a phone), plus the backend running:

```bash
docker compose up -d                                         # from the repo root
docker compose exec web python manage.py seed_demo --flush   # demo data

cd mobile
flutter pub get
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000
```

Log in as `patient@smartcare.test` / `demo-pass-123`.

- `10.0.2.2` is how the **Android emulator** reaches your computer.
- On a **real phone** on the same Wi-Fi, use your computer's LAN IP instead, e.g.
  `--dart-define=API_BASE_URL=http://192.168.1.20:8000`.
- Debug builds allow plain `http` (only in `android/app/src/debug/AndroidManifest.xml`); release builds are
  https-only.
- Location is optional. Without it, lists are in name order.

## Tests

```bash
flutter analyze
flutter test                          # unit and widget tests (also run in CI)
```

`integration_test/demo_flow_test.dart` walks the whole patient flow on a device against the real backend and
saves the screenshots in `docs/screenshots/m06-*.png`. It books and pays for a real session, so reseed afterwards:

```bash
flutter drive --driver=test_driver/integration_test.dart \
  --target=integration_test/demo_flow_test.dart -d emulator-5554 \
  --dart-define=API_BASE_URL=http://10.0.2.2:8000
```

It fixes the phone's location to Thrissur, so distances are repeatable and no permission dialog appears.

## Design notes

- **Plain Dart models** with hand-written `fromJson` in `lib/models/`: no code generation, so every field mapping
  is visible.
- **Riverpod** providers wire repositories to the Dio client; tests override them with fakes.
- **`core/api_client.dart`** attaches the access token and, on a 401, refreshes it once (shared by concurrent
  requests) and retries. If the refresh fails, it logs out.
- **Tokens** live in Android's Keystore-backed secure storage (`flutter_secure_storage`).
- **Session times are hospital time (IST)**: "has this session ended?" is checked in IST whatever the phone's time
  zone (`core/config.dart`).
- Maps: Directions is a Google Maps deep link, with no API key. See
  [ADR 0010](../docs/adr/0010-maps-deep-links-now-azure-maps-later.md).
