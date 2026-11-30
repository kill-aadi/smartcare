import 'dart:async';

import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:smartcare_patient/core/api_error.dart';
import 'package:smartcare_patient/features/bookings/book_sheet.dart';
import 'package:smartcare_patient/features/bookings/booking_repository.dart';
import 'package:smartcare_patient/models/booking.dart';
import 'package:smartcare_patient/models/queue_status.dart';
import 'package:smartcare_patient/models/session.dart';

const simulatedCopy = 'Simulated payment — no real money is charged.';

final session = Session.fromJson({
  'id': 399,
  'date': '2030-01-15',
  'start_time': '09:00:00',
  'end_time': '13:00:00',
  'fee': '300.00',
  'capacity': 20,
  'seats_left': 4,
});

Booking booked({String payment = 'pending'}) => Booking.fromJson({
  'id': 7,
  'token_no': 3,
  'status': 'booked',
  'payment_status': payment,
  'description': '',
  'created_at': '2030-01-14T10:00:00+05:30',
  'session': {
    'id': 399,
    'date': '2030-01-15',
    'start_time': '09:00:00',
    'end_time': '13:00:00',
    'fee': '300.00',
  },
  'doctor': {
    'id': 104,
    'name': 'Dr Derm',
    'specialization': {'id': 2, 'name': 'Dermatology'},
  },
  'hospital': {'id': 43, 'name': 'Riverside', 'latitude': '10.527642', 'longitude': '76.214435'},
  'has_prescription': false,
});

class FakeBookingRepository implements BookingRepository {
  FakeBookingRepository({this.bookError});

  final ApiError? bookError;
  final bookCalls = <(int, String)>[];
  final payCalls = <int>[];
  Completer<Booking>? gate; // when set, book() waits until the test completes it

  @override
  Future<Booking> book(int sessionId, String description) async {
    bookCalls.add((sessionId, description));
    if (bookError != null) throw bookError!;
    return gate != null ? gate!.future : booked();
  }

  @override
  Future<Payment> pay(int bookingId) async {
    payCalls.add(bookingId);
    return const Payment(reference: 'SIM-ABC123DEF456', amount: '300.00', provider: 'simulated');
  }

  @override
  Future<List<Booking>> mine() async => [];

  @override
  Future<Booking> cancel(int bookingId) async => booked();

  @override
  Future<QueueStatus> queue(int bookingId) => throw UnimplementedError();
}

Future<FakeBookingRepository> pump(WidgetTester tester, FakeBookingRepository repository) async {
  await tester.pumpWidget(
    ProviderScope(
      overrides: [bookingRepositoryProvider.overrideWithValue(repository)],
      child: MaterialApp(
        home: Scaffold(
          body: BookSheet(session: session, doctorName: 'Dr Derm'),
        ),
      ),
    ),
  );
  return repository;
}

Finder get bookButton => find.widgetWithText(FilledButton, 'Book');

void main() {
  testWidgets('booking shows the token, then Pay with the simulated-payment copy', (tester) async {
    final repository = await pump(tester, FakeBookingRepository());

    await tester.enterText(find.byType(TextField), 'Itchy rash');
    await tester.tap(bookButton);
    await tester.pumpAndSettle();

    expect(repository.bookCalls, [(399, 'Itchy rash')]);
    expect(find.text('Your token: 3'), findsOneWidget);
    expect(find.widgetWithText(FilledButton, 'Pay ₹300.00'), findsOneWidget);
    expect(find.text(simulatedCopy), findsOneWidget);

    await tester.tap(find.widgetWithText(FilledButton, 'Pay ₹300.00'));
    await tester.pumpAndSettle();
    expect(repository.payCalls, [7]);
    expect(find.textContaining('SIM-ABC123DEF456'), findsOneWidget);
  });

  testWidgets('a server error such as already_booked is shown as the server wrote it', (
    tester,
  ) async {
    await pump(
      tester,
      FakeBookingRepository(
        bookError: const ApiError(
          status: 409,
          code: 'already_booked',
          message: 'You already have a booking in this session.',
        ),
      ),
    );

    await tester.tap(bookButton);
    await tester.pumpAndSettle();

    expect(find.text('You already have a booking in this session.'), findsOneWidget);
  });

  testWidgets('Book is disabled while the request is in flight (double-tap guard)', (tester) async {
    final repository = FakeBookingRepository()..gate = Completer<Booking>();
    await pump(tester, repository);

    await tester.tap(bookButton);
    await tester.pump();
    expect(tester.widget<FilledButton>(find.byType(FilledButton)).onPressed, isNull);
    await tester.tap(find.byType(FilledButton));
    await tester.pump();
    expect(repository.bookCalls.length, 1);

    repository.gate!.complete(booked());
    await tester.pumpAndSettle();
    expect(find.text('Your token: 3'), findsOneWidget);
  });
}
