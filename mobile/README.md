# SmartCare patient app (Flutter, Android)

The patient side of SmartCare. It talks only to the Django REST API (`/api/…`).

```bash
cd mobile
flutter pub get
flutter test
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000   # Android emulator → your computer
```

_Full run instructions arrive at the end of milestone 6._
