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

  Future<void> _act(Future<void> Function(BookingRepository) action) async {
    try {
      await action(ref.read(bookingRepositoryProvider));
      await _load();
    } on ApiError catch (error) {
      if (mounted) {
        ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(error.message)));
      }
    }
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
                      onPay: () => _act((repo) => repo.pay(booking.id)),
                      onCancel: () => _act((repo) => repo.cancel(booking.id)),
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
    required this.onPay,
    required this.onCancel,
    super.key,
  });

  final Booking booking;
  final VoidCallback onPay;
  final VoidCallback onCancel;

  bool get _today {
    final now = DateTime.now();
    final d = booking.date;
    return d.year == now.year && d.month == now.month && d.day == now.day;
  }

  bool get _upcoming => !booking.date.isBefore(DateTime.now().subtract(const Duration(days: 1)));

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final active = booking.isActive && _upcoming;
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
            if (active && _today)
              QueueCard(bookingId: booking.id)
            else if (active)
              Text('Starts ${booking.when.split(' · ').first} at ${booking.startTime}')
            else
              Text(_statusText, style: theme.textTheme.bodyMedium),
            if (active) ...[
              const SizedBox(height: 8),
              if (!booking.isPaid) ...[
                FilledButton(onPressed: onPay, child: Text('Pay ₹${booking.fee}')),
                Text(simulatedPaymentCopy, style: theme.textTheme.bodySmall),
              ] else
                const Text('Paid (simulated)'),
              Row(
                children: [
                  TextButton(onPressed: onCancel, child: const Text('Cancel')),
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
