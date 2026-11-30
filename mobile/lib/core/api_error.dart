import 'package:dio/dio.dart';

/// What every screen shows when a request fails. The backend sends `{"detail", "code"}` for
/// business-rule errors and `{"field": ["message"]}` for validation errors.
class ApiError implements Exception {
  const ApiError({required this.status, required this.code, required this.message});

  factory ApiError.fromDio(DioException error) {
    final response = error.response;
    if (response == null) {
      return const ApiError(status: null, code: 'network', message: networkMessage);
    }
    final data = response.data;
    if (data is Map && data['detail'] is String) {
      return ApiError(
        status: response.statusCode,
        code: data['code'] is String ? data['code'] as String : 'error',
        message: data['detail'] as String,
      );
    }
    if (data is Map && data.isNotEmpty) {
      final first = data.values.first;
      final message = first is List && first.isNotEmpty ? '${first.first}' : '$first';
      return ApiError(status: response.statusCode, code: 'invalid', message: message);
    }
    return ApiError(
      status: response.statusCode,
      code: 'error',
      message: 'Something went wrong (${response.statusCode}). Please try again.',
    );
  }

  static const networkMessage = "Can't reach SmartCare. Check your connection.";

  final int? status;
  final String code;
  final String message;

  @override
  String toString() => 'ApiError($status, $code, $message)';
}
