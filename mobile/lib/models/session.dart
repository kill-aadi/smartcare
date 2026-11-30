/// A consulting session ("09:00–13:00, ₹300, 4 seats left").
class Session {
  const Session({
    required this.id,
    required this.date,
    required this.startTime,
    required this.endTime,
    required this.fee,
    required this.seatsLeft,
  });

  factory Session.fromJson(Map<String, dynamic> json) => Session(
    id: json['id'] as int,
    date: DateTime.parse(json['date'] as String),
    startTime: (json['start_time'] as String).substring(0, 5),
    endTime: (json['end_time'] as String).substring(0, 5),
    fee: json['fee'] as String,
    seatsLeft: json['seats_left'] as int? ?? 0,
  );

  final int id;
  final DateTime date;
  final String startTime;
  final String endTime;
  final String fee;
  final int seatsLeft;

  String get label => '${formatDate(date)} · $startTime–$endTime';
}

const _days = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const _months = [
  'Jan',
  'Feb',
  'Mar',
  'Apr',
  'May',
  'Jun',
  'Jul',
  'Aug',
  'Sep',
  'Oct',
  'Nov',
  'Dec',
];

/// "Tue 15 Jan" without pulling in the intl package.
String formatDate(DateTime date) =>
    '${_days[date.weekday - 1]} ${date.day} ${_months[date.month - 1]}';
