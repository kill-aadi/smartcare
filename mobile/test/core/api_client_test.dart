import 'dart:async';
import 'dart:convert';
import 'dart:typed_data';

import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:smartcare_patient/core/api_client.dart';
import 'package:smartcare_patient/core/api_error.dart';
import 'package:smartcare_patient/core/token_store.dart';

/// Answers each request with [handler]; records every request it saw.
class FakeAdapter implements HttpClientAdapter {
  FakeAdapter(this.handler);

  final FutureOr<ResponseBody> Function(RequestOptions options) handler;
  final List<RequestOptions> requests = [];

  @override
  Future<ResponseBody> fetch(
    RequestOptions options,
    Stream<Uint8List>? requestStream,
    Future<void>? cancelFuture,
  ) async {
    requests.add(options);
    return handler(options);
  }

  @override
  void close({bool force = false}) {}
}

ResponseBody json(int status, Object body) => ResponseBody.fromString(
  jsonEncode(body),
  status,
  headers: {
    Headers.contentTypeHeader: [Headers.jsonContentType],
  },
);

void main() {
  late MemoryTokenStore store;

  setUp(() async {
    store = MemoryTokenStore();
    await store.save('old-access', 'refresh-1');
  });

  test('attaches the bearer token', () async {
    final adapter = FakeAdapter((_) => json(200, {'ok': true}));
    final dio = buildApiClient(store, adapter: adapter);

    await dio.get<dynamic>('/api/me/');

    expect(adapter.requests.single.headers['Authorization'], 'Bearer old-access');
  });

  test('on 401 refreshes once, saves the new token and retries', () async {
    final adapter = FakeAdapter((options) {
      if (options.path.endsWith('/api/auth/token/refresh/')) {
        expect(options.data, {'refresh': 'refresh-1'});
        return json(200, {'access': 'new-access'});
      }
      final auth = options.headers['Authorization'];
      return auth == 'Bearer new-access'
          ? json(200, {'ok': true})
          : json(401, {'detail': 'expired'});
    });
    final dio = buildApiClient(store, adapter: adapter);

    final response = await dio.get<dynamic>('/api/bookings/');

    expect(response.data, {'ok': true});
    expect(await store.access(), 'new-access');
    expect(await store.refresh(), 'refresh-1');
    expect(adapter.requests.where((r) => r.path.endsWith('/refresh/')).length, 1);
  });

  test('a failed refresh clears the tokens and logs out once, even for two 401s', () async {
    var loggedOut = 0;
    final adapter = FakeAdapter((options) async {
      await Future<void>.delayed(const Duration(milliseconds: 5));
      if (options.path.endsWith('/api/auth/token/refresh/')) {
        return json(401, {'detail': 'Token is invalid or expired', 'code': 'token_not_valid'});
      }
      return json(401, {'detail': 'expired'});
    });
    final dio = buildApiClient(store, adapter: adapter, onLoggedOut: () => loggedOut++);

    final results = await Future.wait([
      dio.get<dynamic>('/api/bookings/').then((_) => 'ok', onError: (Object e) => 'error'),
      dio.get<dynamic>('/api/prescriptions/').then((_) => 'ok', onError: (Object e) => 'error'),
    ]);

    expect(results, ['error', 'error']);
    expect(loggedOut, 1);
    expect(await store.access(), isNull);
    expect(await store.refresh(), isNull);
    expect(adapter.requests.where((r) => r.path.endsWith('/refresh/')).length, 1);
  });

  test('a refresh that fails on the network keeps the patient logged in', () async {
    var loggedOut = 0;
    final adapter = FakeAdapter((options) {
      if (options.path.endsWith('/api/auth/token/refresh/')) {
        throw DioException.connectionError(requestOptions: options, reason: 'offline');
      }
      return json(401, {'detail': 'expired'});
    });
    final dio = buildApiClient(store, adapter: adapter, onLoggedOut: () => loggedOut++);

    await expectLater(dio.get<dynamic>('/api/bookings/'), throwsA(isA<DioException>()));

    expect(loggedOut, 0);
    expect(await store.refresh(), 'refresh-1');
  });

  test('a refresh the server answers with 5xx keeps the patient logged in', () async {
    var loggedOut = 0;
    final adapter = FakeAdapter((options) {
      if (options.path.endsWith('/api/auth/token/refresh/')) return json(502, {'detail': 'down'});
      return json(401, {'detail': 'expired'});
    });
    final dio = buildApiClient(store, adapter: adapter, onLoggedOut: () => loggedOut++);

    await expectLater(dio.get<dynamic>('/api/bookings/'), throwsA(isA<DioException>()));

    expect(loggedOut, 0);
    expect(await store.access(), 'old-access');
  });

  test('login requests are not retried through refresh', () async {
    final adapter = FakeAdapter((_) => json(401, {'detail': 'This app is for patients.'}));
    final dio = buildApiClient(store, adapter: adapter);

    await expectLater(
      dio.post<dynamic>('/api/auth/token/', data: {'email': 'a', 'password': 'b'}),
      throwsA(isA<DioException>()),
    );
    expect(adapter.requests.length, 1);
  });

  group('ApiError.fromDio', () {
    DioException errorWith(int status, Object body) => DioException(
      requestOptions: RequestOptions(path: '/x'),
      response: Response<dynamic>(
        requestOptions: RequestOptions(path: '/x'),
        statusCode: status,
        data: body,
      ),
      type: DioExceptionType.badResponse,
    );

    test('reads detail and code', () {
      final error = ApiError.fromDio(errorWith(409, {'detail': 'x', 'code': 'session_full'}));

      expect((error.status, error.code, error.message), (409, 'session_full', 'x'));
    });

    test('reads the first field error of a validation response', () {
      final error = ApiError.fromDio(
        errorWith(400, {
          'symptoms': ['This field may not be blank.'],
        }),
      );

      expect(
        (error.status, error.code, error.message),
        (400, 'invalid', 'This field may not be blank.'),
      );
    });

    test('network failure has a friendly message', () {
      final error = ApiError.fromDio(
        DioException(
          requestOptions: RequestOptions(path: '/x'),
          type: DioExceptionType.connectionError,
        ),
      );

      expect(error.status, isNull);
      expect(error.message, "Can't reach SmartCare. Check your connection.");
    });
  });
}
