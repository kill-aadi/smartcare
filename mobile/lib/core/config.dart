/// The backend's address. The Android emulator reaches the host machine at 10.0.2.2; on a phone,
/// run with `--dart-define=API_BASE_URL=http://<your computer's LAN IP>:8000`.
const apiBaseUrl = String.fromEnvironment('API_BASE_URL', defaultValue: 'http://10.0.2.2:8000');
