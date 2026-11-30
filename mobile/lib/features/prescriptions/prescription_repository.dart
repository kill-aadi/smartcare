import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/api_error.dart';
import '../../models/booking.dart';
import '../../models/pharmacy_request.dart';
import '../../models/prescription.dart';

export '../../models/pharmacy_request.dart' show PharmacyOption;

abstract class PrescriptionRepository {
  Future<List<Prescription>> list();
  Future<Prescription> detail(int id);
  Future<List<PharmacyOption>> pharmacies(int hospitalId);
  Future<PharmacyRequest> forward(int prescriptionId, int pharmacyId);
  Future<Payment> payRequest(int requestId);
}

class ApiPrescriptionRepository implements PrescriptionRepository {
  ApiPrescriptionRepository(this._dio);

  final Dio _dio;

  Future<T> _call<T>(
    Future<Response<dynamic>> Function() request,
    T Function(dynamic) parse,
  ) async {
    try {
      return parse((await request()).data);
    } on DioException catch (error) {
      throw ApiError.fromDio(error);
    }
  }

  @override
  Future<List<Prescription>> list() => _call(
    () => _dio.get<dynamic>('/api/prescriptions/'),
    (data) => [for (final p in data as List) Prescription.fromJson(p as Map<String, dynamic>)],
  );

  @override
  Future<Prescription> detail(int id) => _call(
    () => _dio.get<dynamic>('/api/prescriptions/$id/'),
    (data) => Prescription.fromJson(data as Map<String, dynamic>),
  );

  @override
  Future<List<PharmacyOption>> pharmacies(int hospitalId) => _call(
    () => _dio.get<dynamic>('/api/hospitals/$hospitalId/pharmacies/'),
    (data) => [for (final p in data as List) PharmacyOption.fromJson(p as Map<String, dynamic>)],
  );

  @override
  Future<PharmacyRequest> forward(int prescriptionId, int pharmacyId) => _call(
    () => _dio.post<dynamic>(
      '/api/pharmacy-requests/',
      data: {'prescription': prescriptionId, 'pharmacy': pharmacyId},
    ),
    (data) => PharmacyRequest.fromJson(data as Map<String, dynamic>),
  );

  @override
  Future<Payment> payRequest(int requestId) => _call(
    () => _dio.post<dynamic>('/api/pharmacy-requests/$requestId/pay/'),
    (data) => Payment.fromJson(data as Map<String, dynamic>),
  );
}

final prescriptionRepositoryProvider = Provider<PrescriptionRepository>(
  (ref) => ApiPrescriptionRepository(ref.watch(dioProvider)),
);
