import 'dart:async';

import 'package:dio/dio.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';

import 'config.dart';
import 'token_store.dart';

const _tokenPath = '/api/auth/token/';
const _refreshPath = '/api/auth/token/refresh/';
const _retriedKey = 'smartcare_retried';

/// The app's HTTP client: adds the access token, and on a 401 refreshes it once and retries.
///
/// Concurrent 401s share one refresh (single-flight). If the refresh fails, the tokens are cleared
/// and [onLoggedOut] is called once, so the router can send the user to the login screen.
Dio buildApiClient(
  TokenStore store, {
  HttpClientAdapter? adapter,
  void Function()? onLoggedOut,
  String baseUrl = apiBaseUrl,
}) {
  BaseOptions options() => BaseOptions(
    baseUrl: baseUrl,
    connectTimeout: const Duration(seconds: 10),
    receiveTimeout: const Duration(seconds: 15),
    contentType: Headers.jsonContentType,
  );
  final dio = Dio(options());
  final refresher = Dio(options()); // no interceptors: a failing refresh must not refresh again
  if (adapter != null) {
    dio.httpClientAdapter = adapter;
    refresher.httpClientAdapter = adapter;
  }

  Future<String?>? refreshing;

  Future<String?> refreshAccess() async {
    final refresh = await store.refresh();
    if (refresh == null) return null;
    try {
      final response = await refresher.post<Map<String, dynamic>>(
        _refreshPath,
        data: {'refresh': refresh},
      );
      final access = response.data?['access'] as String?;
      if (access == null) return null;
      await store.save(access, response.data?['refresh'] as String? ?? refresh);
      return access;
    } on DioException {
      return null;
    }
  }

  dio.interceptors.add(
    InterceptorsWrapper(
      onRequest: (request, handler) async {
        final access = await store.access();
        if (access != null && request.path != _tokenPath) {
          request.headers['Authorization'] = 'Bearer $access';
        }
        handler.next(request);
      },
      onError: (error, handler) async {
        final request = error.requestOptions;
        final retryable =
            error.response?.statusCode == 401 &&
            request.path != _tokenPath &&
            request.path != _refreshPath &&
            request.extra[_retriedKey] != true;
        if (!retryable) return handler.next(error);

        final pending = refreshing ??= refreshAccess()
            .then((access) async {
              if (access == null) {
                await store.clear();
                onLoggedOut?.call();
              }
              return access;
            })
            .whenComplete(() => refreshing = null);
        final access = await pending;
        if (access == null) return handler.next(error);

        request.extra[_retriedKey] = true;
        request.headers['Authorization'] = 'Bearer $access';
        try {
          handler.resolve(await dio.fetch<dynamic>(request));
        } on DioException catch (retryError) {
          handler.next(retryError);
        }
      },
    ),
  );
  return dio;
}

final tokenStoreProvider = Provider<TokenStore>((ref) => SecureTokenStore());

/// Called when the session can't be refreshed; the router (milestone 6.2) listens to it.
final loggedOutCallbackProvider = Provider<void Function()?>((ref) => null);

final dioProvider = Provider<Dio>(
  (ref) => buildApiClient(
    ref.watch(tokenStoreProvider),
    onLoggedOut: ref.watch(loggedOutCallbackProvider),
  ),
);
