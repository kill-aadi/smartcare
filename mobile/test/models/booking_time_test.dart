import 'package:flutter_test/flutter_test.dart';
import 'package:smartcare_patient/models/booking.dart';

Booking booking({String date = '2030-01-15', String start = '09:00:00', String end = '13:00:00'}) =>
    Booking.fromJson({
      'id': 1,
      'token_no': 1,
      'status': 'booked',
      'payment_status': 'paid',
      'description': '',
      'created_at': '2030-01-14T10:00:00+05:30',
      'session': {'id': 1, 'date': date, 'start_time': start, 'end_time': end, 'fee': '300.00'},
      'doctor': {
        'id': 2,
        'name': 'Dr Clock',
        'specialization': {'id': 1, 'name': 'General Physician'},
      },
      'hospital': {'id': 3, 'name': 'Riverside', 'latitude': '10.5', 'longitude': '76.2'},
      'has_prescription': false,
    });

void main() {
  // Session times are hospital time (IST, UTC+05:30) whatever the phone's own time zone is.
  test('a session ends at its end time in IST, not phone time', () {
    final b = booking(); // 15 Jan 09:00–13:00 IST = 03:30–07:30 UTC

    expect(b.hasEnded(DateTime.utc(2030, 1, 15, 7, 29)), isFalse);
    expect(b.hasEnded(DateTime.utc(2030, 1, 15, 7, 31)), isTrue);
  });

  test('"today" is the hospital\'s date', () {
    final b = booking(); // 15 Jan (IST)

    expect(b.isToday(DateTime.utc(2030, 1, 14, 19, 0)), isTrue); // 00:30 IST on the 15th
    expect(b.isToday(DateTime.utc(2030, 1, 14, 18, 0)), isFalse); // 23:30 IST on the 14th
  });

  test('a booked session that has ended is no longer active', () {
    final b = booking();

    expect(b.isUpcoming(DateTime.utc(2030, 1, 15, 7, 0)), isTrue);
    expect(b.isUpcoming(DateTime.utc(2030, 1, 15, 8, 0)), isFalse);
  });
}
