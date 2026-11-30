import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/api_error.dart';
import '../../models/complaint.dart';

abstract class ComplaintRepository {
  Future<List<Complaint>> mine();
  Future<Complaint> file(String message);
}

class ApiComplaintRepository implements ComplaintRepository {
  ApiComplaintRepository(this._dio);

  final Dio _dio;

  @override
  Future<List<Complaint>> mine() async {
    try {
      final response = await _dio.get<List<dynamic>>('/api/complaints/');
      return [for (final c in response.data!) Complaint.fromJson(c as Map<String, dynamic>)];
    } on DioException catch (error) {
      throw ApiError.fromDio(error);
    }
  }

  @override
  Future<Complaint> file(String message) async {
    try {
      final response = await _dio.post<Map<String, dynamic>>(
        '/api/complaints/',
        data: {'message': message.trim()},
      );
      return Complaint.fromJson(response.data!);
    } on DioException catch (error) {
      throw ApiError.fromDio(error);
    }
  }
}

final complaintRepositoryProvider = Provider<ComplaintRepository>(
  (ref) => ApiComplaintRepository(ref.watch(dioProvider)),
);
