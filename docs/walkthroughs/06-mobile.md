# Walkthrough 06 — The Flutter patient app

## What was built

- **`mobile/`**: an Android Flutter app (`io.github.killaadi.smartcare_patient`, Flutter 3.50) for patients only.
  Every screen calls the REST API from milestones 2–5; nothing new was added to the backend.
- **Core:**
  - `core/api_client.dart` builds the Dio client. It attaches `Authorization: Bearer <access>`. On a 401 it calls
    `POST /api/auth/token/refresh/` **once**, even when several requests fail together, then retries. If the
    refresh fails, it clears the tokens and the router sends you to login.
  - `core/token_store.dart` keeps the tokens in Android Keystore-backed secure storage. Tests use an in-memory
    store.
  - `core/api_error.dart` turns any failure into one message: the server's `detail`, the first validation message,
    or "Can't reach SmartCare. Check your connection."
- **Screens:**
  - **Login / Register.** Staff accounts get the server's "This app is for patients…" message.
  - **Home** with five tiles.
  - **Symptom check.** The disclaimer is always shown above the button, which stays disabled for blank text.
    Results show three percentage bars, the "We're not sure" banner and the ranked doctors.
  - **Find hospitals**, nearby first, with "~N min (straight-line estimate)". The hospital page has a
    **Directions** deep link.
  - **A doctor's sessions** with seats left → **book sheet** → token → **Pay** (simulated). Each button is
    disabled while its request runs.
  - **My bookings.** Today's bookings show a live queue line, polled every 15 s only while the screen is open and
    the app is in the foreground. Future bookings show when they start. Each active booking has Pay, Cancel and
    Directions.
  - **Prescriptions** with medicines and pharmacy history: **Send to a pharmacy** (only when nothing is open), and
    **Pay** once the pharmacy has priced it.
  - **Complaints** with the admin's replies.
- **CI:** a `mobile` job runs `dart format`, `flutter analyze` and `flutter test` on every PR. Pre-commit formats
  Dart.
- **End-to-end:** `integration_test/demo_flow_test.dart` drives the real app on the emulator against the real
  backend and demo data, and saves the screenshots below. It found one bug (see the questions).
- **ADR 0010:** map deep links and straight-line estimates now, Azure Maps later.

Screenshots: `docs/screenshots/m06-*.png` (login, home, symptom check, ranked doctors, sessions, booked token,
paid, my bookings, prescriptions, prescription pay, complaints, hospitals nearby).

## How one request flows

**The patient opens My bookings and watches the queue move.**

1. `HomeScreen` → `context.push('/bookings')`. The `go_router` redirect in `app.dart` checks
   `AuthSession.loggedIn` first and would send a logged-out user to `/login`.
2. `MyBookingsScreen.initState` → `bookingRepositoryProvider.mine()` → `GET /api/bookings/` via the Dio client.
   - The interceptor reads the access token from secure storage and adds the `Authorization` header.
   - The backend (`bookings.api.BookingListCreateView`) returns only this patient's bookings, newest first.
3. Each JSON object becomes a `Booking` (`models/booking.dart`, hand-written `fromJson`).
4. For each booking, `_BookingCard` asks `booking.isUpcoming(now)` and `booking.isToday(now)`. Both compare in
   **hospital time** (IST): the emulator runs in GMT, and session times are IST.
5. Today's active booking renders a `QueueCard`. Its `QueuePoller`:
   - calls `GET /api/bookings/<id>/queue/` immediately, then every 15 s;
   - pauses when the app is hidden or paused (`AppLifecycleListener`) and polls at once on resume;
   - skips a tick while the previous request is still running;
   - is disposed with the card, so leaving the screen stops all requests.
6. The server returns `{"token_no": 5, "current_token": 2, "ahead": 2, "eta_minutes": 30, "state": "waiting"}`.
   `queueLine()` turns it into **"Your token 5 · Now serving 2 · ~30 min"**.
7. When the doctor clicks **Call next** on the web dashboard, the next poll returns `current_token: 3` and the line
   updates within 15 seconds.
8. If the access token expired meanwhile, the poll gets a 401. The interceptor refreshes once and retries, and the
   patient never notices. If the refresh token has expired too, the tokens are cleared and the app returns to login.

## The files that matter

- `mobile/lib/core/api_client.dart`: authentication, single-flight refresh and logout. Every request goes through
  it.
- `mobile/lib/app.dart`: every route and the "no session → /login" redirect.
- `mobile/lib/features/bookings/book_sheet.dart`: book → token → pay, with the double-tap guard and server errors
  shown as written.
- `mobile/lib/features/bookings/queue_controller.dart` and `queue_card.dart`: the live queue and when it polls.
- `mobile/integration_test/demo_flow_test.dart`: the whole patient journey against the real backend.

## Likely interview questions

**How does the app stay logged in, and what happens when a token expires?**
Login returns an access token (15 minutes) and a refresh token (7 days), both stored in secure storage. Every
request carries the access token. On a 401 the interceptor calls the refresh endpoint once, saves the new access
token and retries the original request. If two requests fail at the same moment they share one refresh: a test fires
two concurrent 401s and checks there's one refresh call and one logout. If refreshing fails, the tokens are deleted
and the router sends the user to login.

**Why poll every 15 seconds instead of push notifications or WebSockets?**
The queue moves every few minutes and only matters while the patient is looking at it. Polling one cheap endpoint
needs no Firebase project, no Channels/Redis server and no background service. The poller only runs while the card
is on screen and the app is in the foreground, so a backgrounded phone sends nothing. A test advances fake time by
60 seconds after the screen is closed and checks no requests were made. v2 could use Azure Web PubSub behind the same
queue card.

**How do you stop a double tap from booking twice?**
Twice over. The Book button is disabled from the first tap until the response arrives; a test taps twice and checks
one request. And the server would refuse anyway: `book_session` locks the session row and returns 409
`already_booked` (milestone 3), and the app shows that message as written.

**What did the end-to-end test find?**
A real bug. At 23:30 the 15:00–22:00 booking still offered **Cancel**, which the server refuses for an ended
session. The app compared dates only, and on the phone's clock, but the emulator runs in GMT while sessions are in
IST. `Booking.hasEnded/isToday/isUpcoming` now compare in hospital time (+05:30). There are tests pinned to exact
UTC instants, and the widget tests build "today" in IST, so CI's UTC clock can't make them fail at night.

**What did the end-of-milestone review find?**
No critical problems; every model matched the backend's serializers. It found three things worth fixing. A token
refresh that failed because of the network (offline, a timeout, a 502 during a restart) logged the patient out;
now only the server refusing the refresh token does. My bookings' Pay and Cancel could be double-tapped and Cancel
had no confirmation; both now disable while running, and Cancel asks first. And during an outage the queue card kept
showing an old "Now serving 4" with no hint, so it now says the update failed and may be out of date. Each fix has
a test that failed first.

**Why plain Dart models instead of `json_serializable` or `freezed`?**
Every field mapping is visible in one `fromJson`, there's no build step to explain, and the API is small. The cost
is typing them by hand, which the widget tests' fake responses cover.

**Why are directions a link instead of a map in the app?**
A map SDK needs an API key inside the APK, billing and a big dependency for one button. The deep link opens Google
Maps (or the browser) with turn-by-turn directions and no key. Distance comes from the backend, and time is shown as
a straight-line estimate, labelled as one. v2 adds real travel times from the Azure Maps Route API on the server
(ADR 0010).

**How do the tests run without a phone or a server?**
Repositories sit behind Riverpod providers. Widget tests override them with fakes, and the API client tests plug a
fake `HttpClientAdapter` into Dio, so `flutter test` runs anywhere, including CI. Location is a provider too: in
tests it returns null or a fixed point, because the real GPS call never completes in a test. Only
`integration_test/` needs an emulator and the backend.

**Is cleartext HTTP a security problem?**
Only debug builds allow `http`, so the emulator can reach `http://10.0.2.2:8000`. The permission lives in the
**debug** manifest; release builds keep Android's https-only default. v2 serves the API over HTTPS from Azure.
