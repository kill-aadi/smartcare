import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/api_error.dart';
import '../../models/suggestion.dart';

abstract class AiRepository {
  Future<SuggestionResponse> suggest(String symptoms, {double? lat, double? lng});
}

class ApiAiRepository implements AiRepository {
  ApiAiRepository(this._dio);

  final Dio _dio;

  @override
  Future<SuggestionResponse> suggest(String symptoms, {double? lat, double? lng}) async {
    try {
      final response = await _dio.post<Map<String, dynamic>>(
        '/api/ai/suggest/',
        data: {
          'symptoms': symptoms,
          if (lat != null && lng != null) ...{'lat': lat, 'lng': lng},
        },
      );
      return SuggestionResponse.fromJson(response.data!);
    } on DioException catch (error) {
      throw ApiError.fromDio(error);
    }
  }
}

final aiRepositoryProvider = Provider<AiRepository>(
  (ref) => ApiAiRepository(ref.watch(dioProvider)),
);
