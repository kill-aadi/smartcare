import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import 'core/auth_session.dart';
import 'features/auth/login_screen.dart';
import 'features/complaints/complaints_screen.dart';
import 'features/prescriptions/prescription_detail_screen.dart';
import 'features/prescriptions/prescription_list_screen.dart';
import 'features/bookings/my_bookings_screen.dart';
import 'features/doctors/doctor_sessions_screen.dart';
import 'features/hospitals/hospital_detail_screen.dart';
import 'features/hospitals/hospital_list_screen.dart';
import 'features/auth/register_screen.dart';
import 'features/home/home_screen.dart';
import 'features/symptoms/symptom_check_screen.dart';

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
      GoRoute(path: '/hospitals', builder: (_, _) => const HospitalListScreen()),
      GoRoute(
        path: '/hospitals/:id',
        builder: (_, state) =>
            HospitalDetailScreen(hospitalId: int.parse(state.pathParameters['id']!)),
      ),
      GoRoute(
        path: '/doctors/:id/sessions',
        builder: (_, state) => DoctorSessionsScreen(
          doctorId: int.parse(state.pathParameters['id']!),
          doctorName: state.extra as String?,
        ),
      ),
      GoRoute(path: '/bookings', builder: (_, _) => const MyBookingsScreen()),
      GoRoute(path: '/prescriptions', builder: (_, _) => const PrescriptionListScreen()),
      GoRoute(
        path: '/prescriptions/:id',
        builder: (_, state) =>
            PrescriptionDetailScreen(prescriptionId: int.parse(state.pathParameters['id']!)),
      ),
      GoRoute(path: '/complaints', builder: (_, _) => const ComplaintsScreen()),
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
