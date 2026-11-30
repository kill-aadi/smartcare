import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../auth/auth_repository.dart';

class HomeScreen extends ConsumerWidget {
  const HomeScreen({super.key});

  static const tiles = [
    (
      'Symptom check',
      'Which kind of doctor should I see?',
      Icons.medical_information_outlined,
      '/symptoms',
    ),
    (
      'Find hospitals',
      'Nearby hospitals, doctors and sessions',
      Icons.local_hospital_outlined,
      '/hospitals',
    ),
    (
      'My bookings',
      'Tokens, live queue and payments',
      Icons.confirmation_number_outlined,
      '/bookings',
    ),
    ('Prescriptions', 'Send to a pharmacy and pay', Icons.receipt_long_outlined, '/prescriptions'),
    ('Complaints', 'Tell the SmartCare admin', Icons.feedback_outlined, '/complaints'),
  ];

  @override
  Widget build(BuildContext context, WidgetRef ref) {
    return Scaffold(
      appBar: AppBar(
        title: const Text('SmartCare'),
        actions: [
          IconButton(
            tooltip: 'Log out',
            icon: const Icon(Icons.logout),
            onPressed: () => ref.read(authRepositoryProvider).logout(),
          ),
        ],
      ),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          for (final (title, subtitle, icon, path) in tiles)
            Card(
              child: ListTile(
                leading: Icon(icon, size: 32),
                title: Text(title),
                subtitle: Text(subtitle),
                trailing: const Icon(Icons.chevron_right),
                onTap: () => context.push(path),
              ),
            ),
        ],
      ),
    );
  }
}
