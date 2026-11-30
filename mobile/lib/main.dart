import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'core/api_client.dart';
import 'core/auth_session.dart';
import 'core/token_store.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  final store = SecureTokenStore();
  final session = AuthSession(loggedIn: await store.refresh() != null);
  runApp(
    ProviderScope(
      overrides: [
        tokenStoreProvider.overrideWithValue(store),
        authSessionProvider.overrideWithValue(session),
      ],
      child: const SmartCareApp(),
    ),
  );
}
