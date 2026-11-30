class Prescription {
  const Prescription({
    required this.id,
    required this.bookingId,
    required this.createdAt,
    required this.doctorName,
    required this.specialization,
    required this.hospitalId,
    required this.hospitalName,
    required this.symptoms,
    required this.diagnosis,
    required this.notes,
    required this.items,
    required this.requests,
  });

  factory Prescription.fromJson(Map<String, dynamic> json) {
    final doctor = json['doctor'] as Map<String, dynamic>;
    final hospital = json['hospital'] as Map<String, dynamic>;
    return Prescription(
      id: json['id'] as int,
      bookingId: json['booking_id'] as int,
      createdAt: DateTime.parse(json['created_at'] as String),
      doctorName: doctor['name'] as String,
      specialization: (doctor['specialization'] as Map<String, dynamic>)['name'] as String,
      hospitalId: hospital['id'] as int,
      hospitalName: hospital['name'] as String,
      symptoms: json['symptoms'] as String,
      diagnosis: json['diagnosis'] as String,
      notes: json['notes'] as String? ?? '',
      items: [
        for (final i in json['items'] as List) PrescriptionItem.fromJson(i as Map<String, dynamic>),
      ],
      requests: [
        for (final r in json['requests'] as List)
          RequestSummary.fromJson(r as Map<String, dynamic>),
      ],
    );
  }

  final int id;
  final int bookingId;
  final DateTime createdAt;
  final String doctorName;
  final String specialization;
  final int hospitalId;
  final String hospitalName;
  final String symptoms;
  final String diagnosis;
  final String notes;
  final List<PrescriptionItem> items;
  final List<RequestSummary> requests; // newest first

  static const _open = {'pending', 'accepted', 'paid'};

  /// Can go to a pharmacy: never sent, or every earlier request was rejected.
  bool get canForward => requests.every((r) => !_open.contains(r.status));
}

class PrescriptionItem {
  const PrescriptionItem({
    required this.medicine,
    required this.dosage,
    required this.frequency,
    required this.duration,
  });

  factory PrescriptionItem.fromJson(Map<String, dynamic> json) => PrescriptionItem(
    medicine: json['medicine'] as String,
    dosage: json['dosage'] as String,
    frequency: json['frequency'] as String,
    duration: json['duration'] as String,
  );

  final String medicine;
  final String dosage;
  final String frequency;
  final String duration;
}

class RequestSummary {
  const RequestSummary({
    required this.id,
    required this.pharmacyName,
    required this.status,
    required this.amount,
  });

  factory RequestSummary.fromJson(Map<String, dynamic> json) => RequestSummary(
    id: json['id'] as int,
    pharmacyName: (json['pharmacy'] as Map<String, dynamic>)['name'] as String,
    status: json['status'] as String,
    amount: json['amount'] as String?,
  );

  final int id;
  final String pharmacyName;
  final String status; // pending | accepted | rejected | paid
  final String? amount;
}
