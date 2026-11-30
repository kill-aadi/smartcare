/// `GET /api/bookings/<id>/queue/`.
class QueueStatus {
  const QueueStatus({
    required this.tokenNo,
    required this.currentToken,
    required this.ahead,
    required this.etaMinutes,
    required this.state,
  });

  factory QueueStatus.fromJson(Map<String, dynamic> json) => QueueStatus(
    tokenNo: json['token_no'] as int,
    currentToken: json['current_token'] as int,
    ahead: json['ahead'] as int,
    etaMinutes: json['eta_minutes'] as int,
    state: json['state'] as String,
  );

  final int tokenNo;
  final int currentToken;
  final int ahead;
  final int etaMinutes;
  final String state; // waiting | now_serving | done | cancelled
}

/// The one line the patient reads. The ETA is always "~N min": an estimate, never a promise.
String queueLine(QueueStatus q) => switch (q.state) {
  'now_serving' => "It's your turn — token ${q.tokenNo}",
  'done' => 'Consultation finished',
  'cancelled' => 'Cancelled',
  _ => 'Your token ${q.tokenNo} · Now serving ${q.currentToken} · ~${q.etaMinutes} min',
};
