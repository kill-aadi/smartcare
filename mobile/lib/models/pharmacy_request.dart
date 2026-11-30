class PharmacyRequest {
  const PharmacyRequest({
    required this.id,
    required this.prescriptionId,
    required this.pharmacyName,
    required this.status,
    required this.amount,
    required this.collectedAt,
  });

  factory PharmacyRequest.fromJson(Map<String, dynamic> json) => PharmacyRequest(
    id: json['id'] as int,
    prescriptionId: json['prescription_id'] as int,
    pharmacyName: (json['pharmacy'] as Map<String, dynamic>)['name'] as String,
    status: json['status'] as String,
    amount: json['amount'] as String?,
    collectedAt: json['collected_at'] == null
        ? null
        : DateTime.parse(json['collected_at'] as String),
  );

  final int id;
  final int prescriptionId;
  final String pharmacyName;
  final String status;
  final String? amount;
  final DateTime? collectedAt;
}

class PharmacyOption {
  const PharmacyOption({required this.id, required this.name, required this.phone});

  factory PharmacyOption.fromJson(Map<String, dynamic> json) => PharmacyOption(
    id: json['id'] as int,
    name: json['name'] as String,
    phone: json['phone'] as String,
  );

  final int id;
  final String name;
  final String phone;
}
