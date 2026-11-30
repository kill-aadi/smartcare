class Complaint {
  const Complaint({
    required this.id,
    required this.message,
    required this.reply,
    required this.createdAt,
    required this.repliedAt,
  });

  factory Complaint.fromJson(Map<String, dynamic> json) => Complaint(
    id: json['id'] as int,
    message: json['message'] as String,
    reply: json['reply'] as String? ?? '',
    createdAt: DateTime.parse(json['created_at'] as String),
    repliedAt: json['replied_at'] == null ? null : DateTime.parse(json['replied_at'] as String),
  );

  final int id;
  final String message;
  final String reply;
  final DateTime createdAt;
  final DateTime? repliedAt;
}
