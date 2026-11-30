import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_error.dart';
import '../../models/prescription.dart';
import '../../models/session.dart';
import '../../widgets/error_text.dart';
import 'prescription_repository.dart';

class PrescriptionListScreen extends ConsumerStatefulWidget {
  const PrescriptionListScreen({super.key});

  @override
  ConsumerState<PrescriptionListScreen> createState() => _PrescriptionListScreenState();
}

class _PrescriptionListScreenState extends ConsumerState<PrescriptionListScreen> {
  List<Prescription>? _items;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final items = await ref.read(prescriptionRepositoryProvider).list();
      if (mounted) setState(() => _items = items);
    } on ApiError catch (error) {
      if (mounted) setState(() => _error = error.message);
    }
  }

  static String _state(Prescription p) {
    if (p.requests.isEmpty) return 'Not sent to a pharmacy';
    return switch (p.requests.first.status) {
      'pending' => 'With ${p.requests.first.pharmacyName}',
      'accepted' => 'Ready to pay ₹${p.requests.first.amount}',
      'paid' => 'Paid',
      _ => 'Rejected — send it elsewhere',
    };
  }

  @override
  Widget build(BuildContext context) {
    final items = _items;
    return Scaffold(
      appBar: AppBar(title: const Text('Prescriptions')),
      body: items == null
          ? Center(child: _error == null ? const CircularProgressIndicator() : ErrorText(_error))
          : RefreshIndicator(
              onRefresh: _load,
              child: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  if (items.isEmpty) const Text('No prescriptions yet.'),
                  for (final p in items)
                    Card(
                      child: ListTile(
                        title: Text(p.diagnosis),
                        subtitle: Text(
                          '${p.doctorName} · ${formatDate(p.createdAt.toLocal())}\n${_state(p)}',
                        ),
                        isThreeLine: true,
                        trailing: const Icon(Icons.chevron_right),
                        onTap: () async {
                          await context.push('/prescriptions/${p.id}');
                          _load();
                        },
                      ),
                    ),
                ],
              ),
            ),
    );
  }
}
