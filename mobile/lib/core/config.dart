/// The backend's address. The Android emulator reaches the host machine at 10.0.2.2; on a phone,
/// run with `--dart-define=API_BASE_URL=http://<your computer's LAN IP>:8000`.
const apiBaseUrl = String.fromEnvironment('API_BASE_URL', defaultValue: 'http://10.0.2.2:8000');

/// Session dates and times from the API are hospital time (the backend's TIME_ZONE, Asia/Kolkata).
/// Phones may be set to any zone (the Android emulator defaults to GMT), so compare in this offset.
const hospitalUtcOffset = Duration(hours: 5, minutes: 30);
