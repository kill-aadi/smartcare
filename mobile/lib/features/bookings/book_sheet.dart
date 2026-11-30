import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_error.dart';
import '../../models/booking.dart';
import '../../models/session.dart';
import '../../widgets/error_text.dart';
import 'booking_repository.dart';

/// Book a session → see your token → pay (simulated). Every button is disabled while its request
/// is in flight, so a double tap can't send two bookings (the server would 409 anyway).
class BookSheet extends ConsumerStatefulWidget {
  const BookSheet({required this.session, required this.doctorName, super.key});

  final Session session;
  final String doctorName;

  @override
  ConsumerState<BookSheet> createState() => _BookSheetState();
}

class _BookSheetState extends ConsumerState<BookSheet> {
  final _description = TextEditingController();
  bool _busy = false;
  String? _error;
  Booking? _booking;
  Payment? _payment;

  @override
  void dispose() {
    _description.dispose();
    super.dispose();
  }

  Future<void> _run(Future<void> Function(BookingRepository) action) async {
    if (_busy) return;
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await action(ref.read(bookingRepositoryProvider));
    } on ApiError catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _book() => _run((repo) async {
    final booking = await repo.book(widget.session.id, _description.text);
    if (mounted) setState(() => _booking = booking);
  });

  Future<void> _pay() => _run((repo) async {
    final payment = await repo.pay(_booking!.id);
    if (mounted) setState(() => _payment = payment);
  });

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final booking = _booking;
    return Padding(
      padding: EdgeInsets.fromLTRB(20, 20, 20, 20 + MediaQuery.of(context).viewInsets.bottom),
      child: Column(
        mainAxisSize: MainAxisSize.min,
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(widget.doctorName, style: theme.textTheme.titleLarge),
          Text('${widget.session.label} · ₹${widget.session.fee}'),
          const SizedBox(height: 16),
          if (booking == null) ...[
            TextField(
              controller: _description,
              maxLength: 500,
              decoration: const InputDecoration(
                labelText: 'What is it about? (optional)',
                border: OutlineInputBorder(),
              ),
            ),
            FilledButton(onPressed: _busy ? null : _book, child: const Text('Book')),
          ] else ...[
            Text('Your token: ${booking.tokenNo}', style: theme.textTheme.headlineSmall),
            const SizedBox(height: 12),
            if (_payment == null) ...[
              FilledButton(onPressed: _busy ? null : _pay, child: Text('Pay ₹${booking.fee}')),
              const SizedBox(height: 4),
              Text(simulatedPaymentCopy, style: theme.textTheme.bodySmall),
            ] else
              Text('Paid · ${_payment!.reference} (simulated)'),
          ],
          ErrorText(_error),
        ],
      ),
    );
  }
}
