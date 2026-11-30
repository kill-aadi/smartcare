import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:smartcare_patient/core/api_error.dart';
import 'package:smartcare_patient/core/config.dart';
import 'package:smartcare_patient/features/bookings/booking_repository.dart';
import 'package:smartcare_patient/features/bookings/my_bookings_screen.dart';
import 'package:smartcare_patient/models/booking.dart';
import 'package:smartcare_patient/models/queue_status.dart';

/// Today's date at the hospital (IST), whatever zone the test machine is in.
DateTime hospitalToday() => DateTime.now().toUtc().add(hospitalUtcOffset);

String isoDate(DateTime d) =>
    '${d.year}-${d.month.toString().padLeft(2, '0')}-${d.day.toString().padLeft(2, '0')}';

Booking bookingOn(DateTime date, {int id = 7, String status = 'booked', String payment = 'paid'}) =>
    Booking.fromJson({
      'id': id,
      'token_no': 7,
      'status': status,
      'payment_status': payment,
      'description': '',
      'created_at': '2030-01-14T10:00:00+05:30',
      'session': {
        'id': 1,
        'date': isoDate(date),
        'start_time': '00:00:00',
        'end_time': '23:59:00',
        'fee': '300.00',
      },
      'doctor': {
        'id': 2,
        'name': 'Dr Queue',
        'specialization': {'id': 1, 'name': 'General Physician'},
      },
      'hospital': {'id': 3, 'name': 'Riverside', 'latitude': '10.5', 'longitude': '76.2'},
      'has_prescription': false,
    });

QueueStatus status(int current, int eta, {String state = 'waiting'}) => QueueStatus.fromJson({
  'token_no': 7,
  'current_token': current,
  'ahead': 7 - current - 1,
  'eta_minutes': eta,
  'state': state,
});

class FakeBookingRepository implements BookingRepository {
  FakeBookingRepository(this.bookings);

  final List<Booking> bookings;
  QueueStatus queueAnswer = status(4, 30);
  int queueCalls = 0;
  bool failQueue = false;
  final cancelled = <int>[];
  final paid = <int>[];
  Completer<Payment>? payGate;

  @override
  Future<List<Booking>> mine() async => bookings;

  @override
  Future<QueueStatus> queue(int bookingId) async {
    queueCalls++;
    if (failQueue) {
      throw const ApiError(status: null, code: 'network', message: ApiError.networkMessage);
    }
    return queueAnswer;
  }

  @override
  Future<Booking> cancel(int bookingId) async {
    cancelled.add(bookingId);
    return bookings.first;
  }

  @override
  Future<Booking> book(int sessionId, String description) => throw UnimplementedError();

  @override
  Future<Payment> pay(int bookingId) {
    paid.add(bookingId);
    return payGate!.future;
  }
}

Future<FakeBookingRepository> pump(WidgetTester tester, List<Booking> bookings) async {
  final repository = FakeBookingRepository(bookings);
  await tester.pumpWidget(
    ProviderScope(
      overrides: [bookingRepositoryProvider.overrideWithValue(repository)],
      child: const MaterialApp(home: MyBookingsScreen()),
    ),
  );
  await tester.pump(); // bookings load
  await tester.pump(); // first queue fetch
  return repository;
}

void main() {
  test('queueLine wording for every state', () {
    expect(queueLine(status(4, 30)), 'Your token 7 · Now serving 4 · ~30 min');
    expect(queueLine(status(7, 0, state: 'now_serving')), "It's your turn — token 7");
    expect(queueLine(status(9, 0, state: 'done')), 'Consultation finished');
    expect(queueLine(status(0, 0, state: 'cancelled')), 'Cancelled');
  });

  testWidgets('today\'s booking shows the live queue and refreshes every 15 s', (tester) async {
    final repository = await pump(tester, [bookingOn(hospitalToday())]);

    expect(find.text('Your token 7 · Now serving 4 · ~30 min'), findsOneWidget);

    repository.queueAnswer = status(5, 20);
    await tester.pump(const Duration(seconds: 15));
    await tester.pump();

    expect(find.text('Your token 7 · Now serving 5 · ~20 min'), findsOneWidget);
    expect(repository.queueCalls, 2);
  });

  testWidgets('polling stops when the screen is gone (no timers left)', (tester) async {
    final repository = await pump(tester, [bookingOn(hospitalToday())]);

    await tester.pumpWidget(const SizedBox());
    final calls = repository.queueCalls;
    await tester.pump(const Duration(seconds: 60));

    expect(repository.queueCalls, calls);
  });

  testWidgets('a future booking shows when it starts instead of an ETA', (tester) async {
    final repository = await pump(tester, [
      bookingOn(hospitalToday().add(const Duration(days: 2))),
    ]);

    expect(find.textContaining('Starts '), findsOneWidget);
    expect(find.textContaining('Now serving'), findsNothing);
    expect(repository.queueCalls, 0);
  });

  testWidgets('a session that has ended offers no Cancel or Pay', (tester) async {
    final repository = await pump(tester, [
      bookingOn(hospitalToday().subtract(const Duration(days: 1)), payment: 'pending'),
    ]);

    expect(find.text('Session ended'), findsOneWidget);
    expect(find.widgetWithText(TextButton, 'Cancel'), findsNothing);
    expect(find.textContaining('Pay'), findsNothing);
    expect(repository.queueCalls, 0);
  });

  testWidgets('an unpaid booking offers Pay, Cancel and Directions', (tester) async {
    await pump(tester, [
      bookingOn(hospitalToday().add(const Duration(days: 1)), payment: 'pending'),
    ]);

    expect(find.widgetWithText(FilledButton, 'Pay ₹300.00'), findsOneWidget);
    expect(find.text(simulatedPaymentCopy), findsOneWidget);
    expect(find.widgetWithText(TextButton, 'Cancel'), findsOneWidget);
    expect(find.widgetWithText(TextButton, 'Directions'), findsOneWidget);
  });

  testWidgets('Pay cannot be sent twice while the first payment is running', (tester) async {
    final repository = FakeBookingRepository([
      bookingOn(hospitalToday().add(const Duration(days: 1)), payment: 'pending'),
    ])..payGate = Completer<Payment>();
    await tester.pumpWidget(
      ProviderScope(
        overrides: [bookingRepositoryProvider.overrideWithValue(repository)],
        child: const MaterialApp(home: MyBookingsScreen()),
      ),
    );
    await tester.pump();

    await tester.tap(find.widgetWithText(FilledButton, 'Pay ₹300.00'));
    await tester.pump();
    await tester.tap(find.widgetWithText(FilledButton, 'Pay ₹300.00'));
    await tester.pump();

    expect(repository.paid, [7]);
    repository.payGate!.complete(
      const Payment(reference: 'SIM-1', amount: '300.00', provider: 'simulated'),
    );
    await tester.pumpAndSettle();
  });

  testWidgets('Cancel asks first, and Keep booking does nothing', (tester) async {
    final repository = await pump(tester, [
      bookingOn(hospitalToday().add(const Duration(days: 1))),
    ]);

    await tester.tap(find.widgetWithText(TextButton, 'Cancel'));
    await tester.pumpAndSettle();
    expect(find.text('Cancel this booking?'), findsOneWidget);
    await tester.tap(find.text('Keep booking'));
    await tester.pumpAndSettle();
    expect(repository.cancelled, isEmpty);

    await tester.tap(find.widgetWithText(TextButton, 'Cancel'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Cancel booking'));
    await tester.pumpAndSettle();
    expect(repository.cancelled, [7]);
  });

  testWidgets('a failed poll says the queue may be out of date', (tester) async {
    final repository = await pump(tester, [bookingOn(hospitalToday())]);
    expect(find.text('Your token 7 · Now serving 4 · ~30 min'), findsOneWidget);

    repository.failQueue = true;
    await tester.pump(const Duration(seconds: 15));
    await tester.pump();

    expect(find.text('Your token 7 · Now serving 4 · ~30 min'), findsOneWidget);
    expect(find.textContaining("Couldn't update"), findsOneWidget);

    repository.failQueue = false;
    await tester.pump(const Duration(seconds: 15));
    await tester.pump();
    expect(find.textContaining("Couldn't update"), findsNothing);
  });
}
