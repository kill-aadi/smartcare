import '../core/config.dart';
import 'session.dart';

class Booking {
  const Booking({
    required this.id,
    required this.tokenNo,
    required this.status,
    required this.paymentStatus,
    required this.description,
    required this.sessionId,
    required this.date,
    required this.startTime,
    required this.endTime,
    required this.fee,
    required this.doctorName,
    required this.specialization,
    required this.hospitalName,
    required this.hospitalLatitude,
    required this.hospitalLongitude,
    required this.hasPrescription,
  });

  factory Booking.fromJson(Map<String, dynamic> json) {
    final session = json['session'] as Map<String, dynamic>;
    final doctor = json['doctor'] as Map<String, dynamic>;
    final hospital = json['hospital'] as Map<String, dynamic>;
    return Booking(
      id: json['id'] as int,
      tokenNo: json['token_no'] as int,
      status: json['status'] as String,
      paymentStatus: json['payment_status'] as String,
      description: json['description'] as String? ?? '',
      sessionId: session['id'] as int,
      date: DateTime.parse(session['date'] as String),
      startTime: (session['start_time'] as String).substring(0, 5),
      endTime: (session['end_time'] as String).substring(0, 5),
      fee: session['fee'] as String,
      doctorName: doctor['name'] as String,
      specialization: (doctor['specialization'] as Map<String, dynamic>)['name'] as String,
      hospitalName: hospital['name'] as String,
      hospitalLatitude: double.parse(hospital['latitude'] as String),
      hospitalLongitude: double.parse(hospital['longitude'] as String),
      hasPrescription: json['has_prescription'] as bool? ?? false,
    );
  }

  final int id;
  final int tokenNo;
  final String status; // booked | cancelled | completed | no_show
  final String paymentStatus; // pending | paid
  final String description;
  final int sessionId;
  final DateTime date;
  final String startTime;
  final String endTime;
  final String fee;
  final String doctorName;
  final String specialization;
  final String hospitalName;
  final double hospitalLatitude;
  final double hospitalLongitude;
  final bool hasPrescription;

  bool get isActive => status == 'booked';

  /// When the session ends, as a UTC instant (session times are hospital time).
  DateTime get endsAtUtc {
    final parts = endTime.split(':').map(int.parse).toList();
    return DateTime.utc(
      date.year,
      date.month,
      date.day,
      parts[0],
      parts[1],
    ).subtract(hospitalUtcOffset);
  }

  bool hasEnded(DateTime now) => !now.toUtc().isBefore(endsAtUtc);

  /// Is the session on the hospital's current date?
  bool isToday(DateTime now) {
    final hospitalNow = now.toUtc().add(hospitalUtcOffset);
    return date.year == hospitalNow.year &&
        date.month == hospitalNow.month &&
        date.day == hospitalNow.day;
  }

  /// Still bookable-side actions (pay, cancel, follow the queue): booked and not over.
  bool isUpcoming(DateTime now) => isActive && !hasEnded(now);
  bool get isPaid => paymentStatus == 'paid';
  String get when => '${formatDate(date)} · $startTime–$endTime';
}

class Payment {
  const Payment({required this.reference, required this.amount, required this.provider});

  factory Payment.fromJson(Map<String, dynamic> json) => Payment(
    reference: json['reference'] as String,
    amount: json['amount'] as String,
    provider: json['provider'] as String,
  );

  final String reference;
  final String amount;
  final String provider;
}

/// Shown under every Pay button (Global Constraints).
const simulatedPaymentCopy = 'Simulated payment — no real money is charged.';
