import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

/// Whether the patient is logged in. The router listens to it and redirects to /login when it flips.
class AuthSession extends ChangeNotifier {
  AuthSession({required this._loggedIn});

  bool _loggedIn;
  bool get loggedIn => _loggedIn;

  void markLoggedIn() => _set(true);

  void markLoggedOut() => _set(false);

  void _set(bool value) {
    if (_loggedIn == value) return;
    _loggedIn = value;
    notifyListeners();
  }
}

/// Overridden in main() with the state read from secure storage at start-up.
final authSessionProvider = Provider<AuthSession>((ref) {
  final session = AuthSession(loggedIn: false);
  ref.onDispose(session.dispose);
  return session;
});
