import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'core/auth_session.dart';
import 'features/auth/login_screen.dart';
import 'features/auth/register_screen.dart';
import 'features/home/home_screen.dart';
import 'features/symptoms/symptom_check_screen.dart';
import 'widgets/coming_soon.dart';

const _publicPaths = {'/login', '/register'};

final routerProvider = Provider<GoRouter>((ref) {
  final session = ref.watch(authSessionProvider);
  final router = GoRouter(
    refreshListenable: session,
    redirect: (context, state) {
      final public = _publicPaths.contains(state.matchedLocation);
      if (!session.loggedIn) return public ? null : '/login';
      return public ? '/' : null;
    },
    routes: [
      GoRoute(path: '/login', builder: (_, _) => const LoginScreen()),
      GoRoute(path: '/register', builder: (_, _) => const RegisterScreen()),
      GoRoute(path: '/', builder: (_, _) => const HomeScreen()),
      GoRoute(path: '/symptoms', builder: (_, _) => const SymptomCheckScreen()),
      GoRoute(path: '/hospitals', builder: (_, _) => const ComingSoon('Find hospitals')),
      GoRoute(path: '/hospitals/:id', builder: (_, _) => const ComingSoon('Hospital')),
      GoRoute(path: '/doctors/:id/sessions', builder: (_, _) => const ComingSoon('Sessions')),
      GoRoute(path: '/bookings', builder: (_, _) => const ComingSoon('My bookings')),
      GoRoute(path: '/prescriptions', builder: (_, _) => const ComingSoon('Prescriptions')),
      GoRoute(path: '/prescriptions/:id', builder: (_, _) => const ComingSoon('Prescription')),
      GoRoute(path: '/complaints', builder: (_, _) => const ComingSoon('Complaints')),
    ],
  );
  ref.onDispose(router.dispose);
  return router;
});

class SmartCareApp extends ConsumerWidget {
  const SmartCareApp({super.key});

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return MaterialApp.router(
      title: 'SmartCare',
      theme: ThemeData(colorSchemeSeed: const Color(0xFF0D6EFD), useMaterial3: true),
      routerConfig: ref.watch(routerProvider),
    );
  }
}
