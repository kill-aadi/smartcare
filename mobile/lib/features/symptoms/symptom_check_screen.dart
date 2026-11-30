import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_error.dart';
import '../../core/location.dart';
import '../../models/suggestion.dart';
import '../../widgets/error_text.dart';
import 'ai_repository.dart';
import 'suggestion_view.dart';

const aiDisclaimer =
    'Not medical advice. SmartCare suggests which kind of doctor to see; it does not diagnose. '
    'In an emergency, contact your local emergency number.';

class SymptomCheckScreen extends ConsumerStatefulWidget {
  const SymptomCheckScreen({super.key});

  @override
  ConsumerState<SymptomCheckScreen> createState() => _SymptomCheckScreenState();
}

class _SymptomCheckScreenState extends ConsumerState<SymptomCheckScreen> {
  final _text = TextEditingController();
  bool _busy = false;
  String? _error;
  SuggestionResponse? _result;

  @override
  void initState() {
    super.initState();
    _text.addListener(() => setState(() {}));
  }

  @override
  void dispose() {
    _text.dispose();
    super.dispose();
  }

  Future<void> _suggest() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final here = await ref.read(locationProvider)();
      final result = await ref
          .read(aiRepositoryProvider)
          .suggest(_text.text.trim(), lat: here?.lat, lng: here?.lng);
      if (mounted) setState(() => _result = result);
    } on ApiError catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final canAsk = !_busy && _text.text.trim().isNotEmpty;
    return Scaffold(
      appBar: AppBar(title: const Text('Symptom check')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          TextField(
            controller: _text,
            maxLength: 1000,
            minLines: 3,
            maxLines: 6,
            decoration: const InputDecoration(
              labelText: 'Describe your symptoms',
              hintText: 'e.g. Dry cough and fever for three days',
              border: OutlineInputBorder(),
            ),
          ),
          Text(aiDisclaimer, style: Theme.of(context).textTheme.bodySmall),
          const SizedBox(height: 12),
          FilledButton(
            onPressed: canAsk ? _suggest : null,
            child: Text(_busy ? 'Thinking…' : 'Suggest a doctor'),
          ),
          ErrorText(_error),
          if (_result != null) ...[const SizedBox(height: 16), SuggestionView(_result!)],
        ],
      ),
    );
  }
}
