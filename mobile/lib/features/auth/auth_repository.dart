import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import '../../core/api_client.dart';
import '../../core/api_error.dart';
import '../../core/auth_session.dart';
import '../../core/token_store.dart';

class RegisterData {
  const RegisterData({
    required this.name,
    required this.email,
    required this.password,
    required this.phone,
    required this.gender,
    this.place = '',
  });

  final String name;
  final String email;
  final String password;
  final String phone;
  final String gender; // female | male | other
  final String place;

  Map<String, dynamic> toJson() => {
    'name': name,
    'email': email,
    'password': password,
    'phone': phone,
    'gender': gender,
    'place': place,
  };
}

abstract class AuthRepository {
  /// Throws [ApiError]; staff accounts get the server's "This app is for patients…" message.
  Future<void> login(String email, String password);

  /// Creates the account, then logs in with the same details.
  Future<void> register(RegisterData data);

  Future<void> logout();
}

class ApiAuthRepository implements AuthRepository {
  ApiAuthRepository(this._dio, this._store, this._session);

  final Dio _dio;
  final TokenStore _store;
  final AuthSession _session;

  @override
  Future<void> login(String email, String password) async {
    try {
      final response = await _dio.post<Map<String, dynamic>>(
        '/api/auth/token/',
        data: {'email': email.trim(), 'password': password},
      );
      await _store.save(response.data!['access'] as String, response.data!['refresh'] as String);
    } on DioException catch (error) {
      throw ApiError.fromDio(error);
    }
    _session.markLoggedIn();
  }

  @override
  Future<void> register(RegisterData data) async {
    try {
      await _dio.post<dynamic>('/api/auth/register/', data: data.toJson());
    } on DioException catch (error) {
      throw ApiError.fromDio(error);
    }
    await login(data.email, data.password);
  }

  @override
  Future<void> logout() async {
    await _store.clear();
    _session.markLoggedOut();
  }
}

final authRepositoryProvider = Provider<AuthRepository>(
  (ref) => ApiAuthRepository(
    ref.watch(dioProvider),
    ref.watch(tokenStoreProvider),
    ref.watch(authSessionProvider),
  ),
);
