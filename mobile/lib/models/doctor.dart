class Doctor {
  const Doctor({
    required this.id,
    required this.name,
    required this.specialization,
    required this.qualification,
    required this.experienceYears,
    required this.hospitalName,
  });

  factory Doctor.fromJson(Map<String, dynamic> json) => Doctor(
    id: json['id'] as int,
    name: json['name'] as String,
    specialization: (json['specialization'] as Map<String, dynamic>)['name'] as String,
    qualification: json['qualification'] as String,
    experienceYears: json['experience_years'] as int,
    hospitalName: (json['hospital'] as Map<String, dynamic>)['name'] as String,
  );

  final int id;
  final String name;
  final String specialization;
  final String qualification;
  final int experienceYears;
  final String hospitalName;
}
