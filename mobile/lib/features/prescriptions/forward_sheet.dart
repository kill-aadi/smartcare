import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_error.dart';
import '../../widgets/error_text.dart';
import 'prescription_repository.dart';

/// Pick one of the prescribing hospital's pharmacies. Pops `true` once the request is sent.
class ForwardSheet extends ConsumerStatefulWidget {
  const ForwardSheet({required this.prescriptionId, required this.hospitalId, super.key});

  final int prescriptionId;
  final int hospitalId;

  @override
  ConsumerState<ForwardSheet> createState() => _ForwardSheetState();
}

class _ForwardSheetState extends ConsumerState<ForwardSheet> {
  List<PharmacyOption>? _pharmacies;
  bool _busy = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    ref
        .read(prescriptionRepositoryProvider)
        .pharmacies(widget.hospitalId)
        .then(
          (value) => mounted ? setState(() => _pharmacies = value) : null,
          onError: (Object e) =>
              mounted ? setState(() => _error = e is ApiError ? e.message : '$e') : null,
        );
  }

  Future<void> _send(PharmacyOption pharmacy) async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await ref.read(prescriptionRepositoryProvider).forward(widget.prescriptionId, pharmacy.id);
      if (mounted) Navigator.of(context).pop(true);
    } on ApiError catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final pharmacies = _pharmacies;
    return Padding(
      padding: const EdgeInsets.all(20),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text('Send to a pharmacy', style: Theme.of(context).textTheme.titleLarge),
          const Text('Pharmacies at the hospital where you were prescribed.'),
          if (pharmacies == null && _error == null) const LinearProgressIndicator(),
          if (pharmacies != null && pharmacies.isEmpty)
            const Text('This hospital has no pharmacy yet.'),
          for (final pharmacy in pharmacies ?? const <PharmacyOption>[])
            ListTile(
              title: Text(pharmacy.name),
              subtitle: Text(pharmacy.phone),
              trailing: const Icon(Icons.send),
              enabled: !_busy,
              onTap: () => _send(pharmacy),
            ),
          ErrorText(_error),
        ],
      ),
    );
  }
}
