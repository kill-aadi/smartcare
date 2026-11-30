import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_error.dart';
import '../../core/directions.dart';
import '../../models/booking.dart';
import '../../widgets/error_text.dart';
import 'booking_repository.dart';
import 'queue_card.dart';

class MyBookingsScreen extends ConsumerStatefulWidget {
  const MyBookingsScreen({super.key});

  @override
  ConsumerState<MyBookingsScreen> createState() => _MyBookingsScreenState();
}

class _MyBookingsScreenState extends ConsumerState<MyBookingsScreen> {
  List<Booking>? _bookings;
  String? _error;
  int _generation = 0; // bumped on refresh so the queue cards restart
  final _busy = <int>{}; // bookings with a Pay/Cancel request in flight

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    try {
      final bookings = await ref.read(bookingRepositoryProvider).mine();
      if (mounted) {
        setState(() {
          _bookings = bookings;
          _error = null;
          _generation++;
        });
      }
    } on ApiError catch (error) {
      if (mounted) setState(() => _error = error.message);
    }
  }

  Future<void> _act(int bookingId, Future<void> Function(BookingRepository) action) async {
    if (_busy.contains(bookingId)) return;
    setState(() => _busy.add(bookingId));
    try {
      await action(ref.read(bookingRepositoryProvider));
      if (mounted) await _load();
    } on ApiError catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(error.message)));
      }
    } finally {
      if (mounted) setState(() => _busy.remove(bookingId));
    }
  }

  Future<void> _confirmCancel(Booking booking) async {
    final sure = await showDialog<bool>(
      context: context,
      builder: (context) => AlertDialog(
        title: const Text('Cancel this booking?'),
        content: Text(
          'Token ${booking.tokenNo} with ${booking.doctorName}, ${booking.when}. '
          "Your token won't be given back if you book again.",
        ),
        actions: [
          TextButton(
            onPressed: () => Navigator.of(context).pop(false),
            child: const Text('Keep booking'),
          ),
          TextButton(
            onPressed: () => Navigator.of(context).pop(true),
            child: const Text('Cancel booking'),
          ),
        ],
      ),
    );
    if (sure == true) await _act(booking.id, (repo) => repo.cancel(booking.id));
  }

  @override
  Widget build(BuildContext context) {
    final bookings = _bookings;
    return Scaffold(
      appBar: AppBar(title: const Text('My bookings')),
      body: bookings == null
          ? Center(child: _error == null ? const CircularProgressIndicator() : ErrorText(_error))
          : RefreshIndicator(
              onRefresh: _load,
              child: ListView(
                padding: const EdgeInsets.all(16),
                children: [
                  if (bookings.isEmpty)
                    const Text('No bookings yet. Find a hospital or try the symptom check.'),
                  for (final booking in bookings)
                    _BookingCard(
                      key: ValueKey('${booking.id}-$_generation'),
                      booking: booking,
                      busy: _busy.contains(booking.id),
                      onPay: () => _act(booking.id, (repo) => repo.pay(booking.id)),
                      onCancel: () => _confirmCancel(booking),
                    ),
                ],
              ),
            ),
    );
  }
}

class _BookingCard extends StatelessWidget {
  const _BookingCard({
    required this.booking,
    required this.busy,
    required this.onPay,
    required this.onCancel,
    super.key,
  });

  final Booking booking;
  final bool busy; // a Pay/Cancel request is running: buttons off
  final VoidCallback onPay;
  final VoidCallback onCancel;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final now = DateTime.now();
    final active = booking.isUpcoming(now);
    return Card(
      child: Padding(
        padding: const EdgeInsets.all(12),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(booking.doctorName, style: theme.textTheme.titleMedium),
            Text('${booking.specialization} · ${booking.hospitalName}'),
            Text('${booking.when} · token ${booking.tokenNo}'),
            const SizedBox(height: 8),
            if (active && booking.isToday(now))
              QueueCard(bookingId: booking.id)
            else if (active)
              Text('Starts ${booking.when.split(' · ').first} at ${booking.startTime}')
            else
              Text(_statusText, style: theme.textTheme.bodyMedium),
            if (active) ...[
              const SizedBox(height: 8),
              if (!booking.isPaid) ...[
                FilledButton(onPressed: busy ? null : onPay, child: Text('Pay ₹${booking.fee}')),
                Text(simulatedPaymentCopy, style: theme.textTheme.bodySmall),
              ] else
                const Text('Paid (simulated)'),
              Row(
                children: [
                  TextButton(onPressed: busy ? null : onCancel, child: const Text('Cancel')),
                  TextButton(
                    onPressed: () =>
                        openDirections(booking.hospitalLatitude, booking.hospitalLongitude),
                    child: const Text('Directions'),
                  ),
                ],
              ),
            ],
          ],
        ),
      ),
    );
  }

  String get _statusText => switch (booking.status) {
    'completed' => booking.hasPrescription ? 'Completed · prescription ready' : 'Completed',
    'no_show' => 'Missed (no-show)',
    'cancelled' => 'Cancelled',
    _ => 'Session ended',
  };
}
