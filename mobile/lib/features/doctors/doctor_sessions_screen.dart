import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_error.dart';
import '../../models/session.dart';
import '../../widgets/error_text.dart';
import '../bookings/book_sheet.dart';
import '../hospitals/hospital_repository.dart';

class DoctorSessionsScreen extends ConsumerStatefulWidget {
  const DoctorSessionsScreen({required this.doctorId, this.doctorName, super.key});

  final int doctorId;
  final String? doctorName;

  @override
  ConsumerState<DoctorSessionsScreen> createState() => _DoctorSessionsScreenState();
}

class _DoctorSessionsScreenState extends ConsumerState<DoctorSessionsScreen> {
  List<Session>? _sessions;
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final sessions = await ref.read(hospitalRepositoryProvider).sessions(widget.doctorId);
      if (mounted) setState(() => _sessions = sessions);
    } on ApiError catch (error) {
      if (mounted) setState(() => _error = error.message);
    }
  }

  Future<void> _book(Session session) async {
    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      builder: (_) => BookSheet(session: session, doctorName: widget.doctorName ?? 'Doctor'),
    );
    _load(); // seats left changed
  }

  @override
  Widget build(BuildContext context) {
    final sessions = _sessions;
    return Scaffold(
      appBar: AppBar(title: Text(widget.doctorName ?? 'Sessions')),
      body: sessions == null
          ? Center(child: _error == null ? const CircularProgressIndicator() : ErrorText(_error))
          : RefreshIndicator(
              onRefresh: _load,
              child: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  if (sessions.isEmpty) const Text('No upcoming sessions.'),
                  for (final session in sessions)
                    Card(
                      child: ListTile(
                        title: Text(session.label),
                        subtitle: Text('₹${session.fee} · ${session.seatsLeft} seats left'),
                        trailing: FilledButton.tonal(
                          onPressed: session.seatsLeft > 0 ? () => _book(session) : null,
                          child: Text(session.seatsLeft > 0 ? 'Book' : 'Full'),
                        ),
                      ),
                    ),
                ],
              ),
            ),
    );
  }
}
