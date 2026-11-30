import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/api_error.dart';
import '../../models/doctor.dart';
import '../../models/hospital.dart';
import '../../models/session.dart';

class HospitalRepository {
  HospitalRepository(this._dio);

  final Dio _dio;

  Future<T> _get<T>(
    String path,
    T Function(dynamic data) parse, {
    Map<String, dynamic>? query,
  }) async {
    try {
      final response = await _dio.get<dynamic>(path, queryParameters: query);
      return parse(response.data);
    } on DioException catch (error) {
      throw ApiError.fromDio(error);
    }
  }

  Future<List<Hospital>> hospitals({String search = '', double? lat, double? lng}) => _get(
    '/api/hospitals/',
    (data) => [for (final h in data as List) Hospital.fromJson(h as Map<String, dynamic>)],
    query: {
      if (search.trim().isNotEmpty) 'search': search.trim(),
      if (lat != null && lng != null) ...{'lat': lat, 'lng': lng},
    },
  );

  Future<Hospital> hospital(int id) =>
      _get('/api/hospitals/$id/', (data) => Hospital.fromJson(data as Map<String, dynamic>));

  Future<List<Doctor>> doctorsAt(int hospitalId) => _get(
    '/api/doctors/',
    (data) => [for (final d in data as List) Doctor.fromJson(d as Map<String, dynamic>)],
    query: {'hospital': hospitalId},
  );

  Future<List<Session>> sessions(int doctorId) => _get(
    '/api/doctors/$doctorId/sessions/',
    (data) => [for (final s in data as List) Session.fromJson(s as Map<String, dynamic>)],
  );
}

final hospitalRepositoryProvider = Provider<HospitalRepository>(
  (ref) => HospitalRepository(ref.watch(dioProvider)),
);
