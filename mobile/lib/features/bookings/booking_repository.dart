import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/api_error.dart';
import '../../models/booking.dart';
import '../../models/queue_status.dart';

abstract class BookingRepository {
  Future<Booking> book(int sessionId, String description);
  Future<Payment> pay(int bookingId);
  Future<List<Booking>> mine();
  Future<Booking> cancel(int bookingId);
  Future<QueueStatus> queue(int bookingId);
}

class ApiBookingRepository implements BookingRepository {
  ApiBookingRepository(this._dio);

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
  Future<Booking> book(int sessionId, String description) => _call(
    () => _dio.post<dynamic>(
      '/api/bookings/',
      data: {'session': sessionId, 'description': description.trim()},
    ),
    (data) => Booking.fromJson(data as Map<String, dynamic>),
  );

  @override
  Future<Payment> pay(int bookingId) => _call(
    () => _dio.post<dynamic>('/api/bookings/$bookingId/pay/'),
    (data) => Payment.fromJson(data as Map<String, dynamic>),
  );

  @override
  Future<List<Booking>> mine() => _call(
    () => _dio.get<dynamic>('/api/bookings/'),
    (data) => [for (final b in data as List) Booking.fromJson(b as Map<String, dynamic>)],
  );

  @override
  Future<Booking> cancel(int bookingId) => _call(
    () => _dio.post<dynamic>('/api/bookings/$bookingId/cancel/'),
    (data) => Booking.fromJson(data as Map<String, dynamic>),
  );

  @override
  Future<QueueStatus> queue(int bookingId) => _call(
    () => _dio.get<dynamic>('/api/bookings/$bookingId/queue/'),
    (data) => QueueStatus.fromJson(data as Map<String, dynamic>),
  );
}

final bookingRepositoryProvider = Provider<BookingRepository>(
  (ref) => ApiBookingRepository(ref.watch(dioProvider)),
);
