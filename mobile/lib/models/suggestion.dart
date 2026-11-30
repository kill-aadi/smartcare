/// `POST /api/ai/suggest/` response. Hand-written fromJson, no code generation.
class SuggestionResponse {
  const SuggestionResponse({
    required this.suggestions,
    required this.confident,
    required this.message,
    required this.doctors,
    required this.disclaimer,
    required this.modelVersion,
  });

  factory SuggestionResponse.fromJson(Map<String, dynamic> json) => SuggestionResponse(
    suggestions: [
      for (final s in json['suggestions'] as List) Suggestion.fromJson(s as Map<String, dynamic>),
    ],
    confident: json['confident'] as bool,
    message: json['message'] as String?,
    doctors: [
      for (final d in json['doctors'] as List) RankedDoctor.fromJson(d as Map<String, dynamic>),
    ],
    disclaimer: json['disclaimer'] as String,
    modelVersion: json['model_version'] as String,
  );

  final List<Suggestion> suggestions;
  final bool confident;
  final String? message;
  final List<RankedDoctor> doctors;
  final String disclaimer;
  final String modelVersion;
}

class Suggestion {
  const Suggestion({required this.specializationId, required this.name, required this.probability});

  factory Suggestion.fromJson(Map<String, dynamic> json) => Suggestion(
    specializationId: json['specialization_id'] as int?,
    name: json['name'] as String,
    probability: (json['probability'] as num).toDouble(),
  );

  final int? specializationId;
  final String name;
  final double probability;

  int get percent => (probability * 100).round();
}

class RankedDoctor {
  const RankedDoctor({
    required this.id,
    required this.name,
    required this.specialization,
    required this.hospitalName,
    required this.distanceKm,
    required this.nextSession,
    required this.score,
  });

  factory RankedDoctor.fromJson(Map<String, dynamic> json) => RankedDoctor(
    id: json['id'] as int,
    name: json['name'] as String,
    specialization: (json['specialization'] as Map<String, dynamic>)['name'] as String,
    hospitalName: (json['hospital'] as Map<String, dynamic>)['name'] as String,
    distanceKm: (json['distance_km'] as num?)?.toDouble(),
    nextSession: json['next_session'] == null
        ? null
        : NextSession.fromJson(json['next_session'] as Map<String, dynamic>),
    score: (json['score'] as num).toDouble(),
  );

  final int id;
  final String name;
  final String specialization;
  final String hospitalName;
  final double? distanceKm;
  final NextSession? nextSession;
  final double score;
}

class NextSession {
  const NextSession({
    required this.id,
    required this.date,
    required this.startTime,
    required this.fee,
  });

  factory NextSession.fromJson(Map<String, dynamic> json) => NextSession(
    id: json['id'] as int,
    date: DateTime.parse(json['date'] as String),
    startTime: (json['start_time'] as String).substring(0, 5),
    fee: json['fee'] as String,
  );

  final int id;
  final DateTime date;
  final String startTime; // "09:00"
  final String fee; // "300.00"
}
