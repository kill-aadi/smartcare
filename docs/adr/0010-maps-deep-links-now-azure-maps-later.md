# 0010. Map deep links and straight-line estimates now, Azure Maps later

- **Status:** Accepted
- **Date:** 2026-11-30

## Context
Patients need two things from maps: "how far is this hospital?" and "take me there". The original project used
the Google Maps API. An embedded map or a routing API needs an API key, a billing account and key handling in the
app, and a key shipped inside an APK can be extracted. v2 moves to Azure, which has its own maps service.

## Decision
- **Directions** open a deep link, `https://www.google.com/maps/dir/?api=1&destination=<lat>,<lng>`, with
  `url_launcher` in external-application mode. Android hands it to the Google Maps app, or the browser if Maps isn't
  installed. No key, no SDK, no map tiles in the app.
- **Distance** is computed by the backend (haversine, straight-line) and **time** is shown as
  "~N min (straight-line estimate)" at an assumed 30 km/h, always labelled as an estimate.
- The phone's location is used only to sort by distance and is optional: if location is off or refused, lists fall
  back to name order with a "Turn on location to sort by distance" hint.
- **v2:** real travel times from the **Azure Maps Route API**, called by the backend with its key or managed
  identity in Key Vault, so no key ever ships in the app.

## Consequences
- Nothing to sign up for, pay for or leak in v1, and the app's maps code is one function with a test.
- Straight-line times underestimate real travel (roads, traffic). The label says so.
- Directions depend on the phone having a maps app or browser. Every Android phone does.
- Moving to Azure Maps changes the backend only; the app keeps showing `distance_km` and minutes.

## Alternatives considered
- **Google Maps SDK in the app:** a real map and travel times, but an API key in the APK, billing, and a heavy
  dependency for one button.
- **OpenStreetMap tiles + OSRM routing:** free and keyless for light use, but self-hosting routing is out of scope,
  and the public OSRM demo server isn't for production apps.
