import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_error.dart';
import '../../models/complaint.dart';
import '../../models/session.dart';
import '../../widgets/error_text.dart';
import 'complaint_repository.dart';

class ComplaintsScreen extends ConsumerStatefulWidget {
  const ComplaintsScreen({super.key});

  @override
  ConsumerState<ComplaintsScreen> createState() => _ComplaintsScreenState();
}

class _ComplaintsScreenState extends ConsumerState<ComplaintsScreen> {
  final _message = TextEditingController();
  List<Complaint> _complaints = const [];
  bool _busy = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _message.addListener(() => setState(() {}));
    _load();
  }

  @override
  void dispose() {
    _message.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final complaints = await ref.read(complaintRepositoryProvider).mine();
      if (mounted) setState(() => _complaints = complaints);
    } on ApiError catch (error) {
      if (mounted) setState(() => _error = error.message);
    }
  }

  Future<void> _send() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await ref.read(complaintRepositoryProvider).file(_message.text);
      _message.clear();
      await _load();
    } on ApiError catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Scaffold(
      appBar: AppBar(title: const Text('Complaints')),
      body: ListView(
        padding: const EdgeInsets.all(16),
        children: [
          TextField(
            controller: _message,
            maxLength: 2000,
            minLines: 2,
            maxLines: 5,
            decoration: const InputDecoration(
              labelText: 'What went wrong?',
              border: OutlineInputBorder(),
            ),
          ),
          FilledButton(
            onPressed: _busy || _message.text.trim().isEmpty ? null : _send,
            child: const Text('Send'),
          ),
          ErrorText(_error),
          const SizedBox(height: 16),
          for (final complaint in _complaints)
            Card(
              child: Padding(
                padding: const EdgeInsets.all(12),
                child: Column(
                  crossAxisAlignment: CrossAxisAlignment.start,
                  children: [
                    Text(
                      formatDate(complaint.createdAt.toLocal()),
                      style: theme.textTheme.bodySmall,
                    ),
                    Text(complaint.message),
                    const SizedBox(height: 6),
                    if (complaint.repliedAt != null) ...[
                      Text('Admin replied:', style: theme.textTheme.labelMedium),
                      Text(complaint.reply),
                    ] else
                      Text('Waiting for a reply', style: theme.textTheme.bodySmall),
                  ],
                ),
              ),
            ),
        ],
      ),
    );
  }
}
