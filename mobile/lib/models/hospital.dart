class Hospital {
  const Hospital({
    required this.id,
    required this.name,
    required this.place,
    required this.phone,
    required this.latitude,
    required this.longitude,
    required this.distanceKm,
    required this.straightLineMinutes,
  });

  factory Hospital.fromJson(Map<String, dynamic> json) => Hospital(
    id: json['id'] as int,
    name: json['name'] as String,
    place: json['place'] as String,
    phone: json['phone'] as String,
    latitude: double.parse(json['latitude'] as String),
    longitude: double.parse(json['longitude'] as String),
    distanceKm: (json['distance_km'] as num?)?.toDouble(),
    straightLineMinutes: json['straight_line_minutes'] as int?,
  );

  final int id;
  final String name;
  final String place;
  final String phone;
  final double latitude;
  final double longitude;
  final double? distanceKm; // only when the app sent a location
  final int? straightLineMinutes;
}
