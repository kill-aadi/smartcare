import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_error.dart';
import '../../models/booking.dart';
import '../../models/prescription.dart';
import '../../models/session.dart';
import '../../widgets/error_text.dart';
import 'forward_sheet.dart';
import 'prescription_repository.dart';

class PrescriptionDetailScreen extends ConsumerStatefulWidget {
  const PrescriptionDetailScreen({required this.prescriptionId, super.key});

  final int prescriptionId;

  @override
  ConsumerState<PrescriptionDetailScreen> createState() => _PrescriptionDetailScreenState();
}

class _PrescriptionDetailScreenState extends ConsumerState<PrescriptionDetailScreen> {
  Prescription? _prescription;
  String? _error;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final p = await ref.read(prescriptionRepositoryProvider).detail(widget.prescriptionId);
      if (mounted) setState(() => _prescription = p);
    } on ApiError catch (error) {
      if (mounted) setState(() => _error = error.message);
    }
  }

  Future<void> _forward(Prescription p) async {
    final sent = await showModalBottomSheet<bool>(
      context: context,
      builder: (_) => ForwardSheet(prescriptionId: p.id, hospitalId: p.hospitalId),
    );
    if (sent == true) await _load();
  }

  Future<void> _pay(RequestSummary request) async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await ref.read(prescriptionRepositoryProvider).payRequest(request.id);
      await _load();
    } on ApiError catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final p = _prescription;
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(title: const Text('Prescription')),
      body: p == null
          ? Center(child: _error == null ? const CircularProgressIndicator() : ErrorText(_error))
          : ListView(
              padding: const EdgeInsets.all(16),
              children: [
                Text(p.diagnosis, style: theme.textTheme.titleLarge),
                Text('${p.doctorName} · ${p.specialization} · ${p.hospitalName}'),
                Text(formatDate(p.createdAt.toLocal())),
                const SizedBox(height: 8),
                Text('Symptoms: ${p.symptoms}'),
                if (p.notes.isNotEmpty) Text('Advice: ${p.notes}'),
                const SizedBox(height: 16),
                Text('Medicines', style: theme.textTheme.titleMedium),
                for (final item in p.items)
                  ListTile(
                    contentPadding: EdgeInsets.zero,
                    title: Text(item.medicine),
                    subtitle: Text('${item.dosage} · ${item.frequency} · ${item.duration}'),
                  ),
                const SizedBox(height: 8),
                Text('Pharmacy', style: theme.textTheme.titleMedium),
                for (final request in p.requests) _RequestTile(request, busy: _busy, onPay: _pay),
                if (p.canForward)
                  FilledButton(
                    onPressed: () => _forward(p),
                    child: const Text('Send to a pharmacy'),
                  ),
                ErrorText(_error),
              ],
            ),
    );
  }
}

class _RequestTile extends StatelessWidget {
  const _RequestTile(this.request, {required this.busy, required this.onPay});

  final RequestSummary request;
  final bool busy;
  final Future<void> Function(RequestSummary) onPay;

  @override
  Widget build(BuildContext context) {
    final status = switch (request.status) {
      'pending' => 'Waiting for the pharmacy',
      'accepted' => 'Ready: ₹${request.amount} to pay',
      'paid' => 'Paid ₹${request.amount} · collect at the counter',
      _ => 'Rejected — you can send it to another pharmacy',
    };
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(request.pharmacyName, style: Theme.of(context).textTheme.titleSmall),
            Text(status),
            if (request.status == 'accepted') ...[
              const SizedBox(height: 8),
              FilledButton(
                onPressed: busy ? null : () => onPay(request),
                child: Text('Pay ₹${request.amount}'),
              ),
              Text(simulatedPaymentCopy, style: Theme.of(context).textTheme.bodySmall),
            ],
          ],
        ),
      ),
    );
  }
}
