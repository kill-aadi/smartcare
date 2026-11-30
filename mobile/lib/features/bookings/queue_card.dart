import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_error.dart';
import '../../models/queue_status.dart';
import 'booking_repository.dart';
import 'queue_controller.dart';

/// "Your token 7 · Now serving 4 · ~30 min", refreshed every 15 s while visible.
class QueueCard extends ConsumerStatefulWidget {
  const QueueCard({required this.bookingId, super.key});

  final int bookingId;

  @override
  ConsumerState<QueueCard> createState() => _QueueCardState();
}

class _QueueCardState extends ConsumerState<QueueCard> {
  late final QueuePoller _poller = QueuePoller(onTick: _fetch);
  QueueStatus? _status;
  String? _error;

  @override
  void initState() {
    super.initState();
    _poller.start();
  }

  @override
  void dispose() {
    _poller.dispose();
    super.dispose();
  }

  Future<void> _fetch() async {
    try {
      final status = await ref.read(bookingRepositoryProvider).queue(widget.bookingId);
      if (mounted) {
        setState(() {
          _status = status;
          _error = null;
        });
      }
    } on ApiError catch (error) {
      if (mounted) setState(() => _error = error.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    final status = _status;
    final theme = Theme.of(context);
    return Container(
      width: double.infinity,
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(
        color: theme.colorScheme.primaryContainer,
        borderRadius: BorderRadius.circular(8),
      ),
      child: status == null
          ? Text(_error ?? 'Checking the queue…')
          : Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(queueLine(status), style: theme.textTheme.titleMedium),
                if (_error != null)
                  Text(
                    "Couldn't update — this may be out of date. $_error",
                    style: theme.textTheme.bodySmall,
                  ),
              ],
            ),
    );
  }
}
