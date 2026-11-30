import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:smartcare_patient/app.dart';
import 'package:smartcare_patient/core/api_error.dart';
import 'package:smartcare_patient/core/auth_session.dart';
import 'package:smartcare_patient/features/auth/auth_repository.dart';

const staffMessage = 'This app is for patients. Staff should use the web dashboard.';

class FakeAuthRepository implements AuthRepository {
  FakeAuthRepository(this.session, {this.error});

  final AuthSession session;
  final ApiError? error;
  final logins = <(String, String)>[];

  @override
  Future<void> login(String email, String password) async {
    logins.add((email, password));
    if (error != null) throw error!;
    session.markLoggedIn();
  }

  @override
  Future<void> register(RegisterData data) async {}

  @override
  Future<void> logout() async => session.markLoggedOut();
}

Future<FakeAuthRepository> pumpApp(WidgetTester tester, {ApiError? error}) async {
  final session = AuthSession(loggedIn: false);
  final repository = FakeAuthRepository(session, error: error);
  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        authSessionProvider.overrideWithValue(session),
        authRepositoryProvider.overrideWithValue(repository),
      ],
      child: const SmartCareApp(),
    ),
  );
  await tester.pumpAndSettle();
  return repository;
}

Future<void> logIn(WidgetTester tester) async {
  await tester.enterText(find.widgetWithText(TextFormField, 'Email'), 'patient@smartcare.test');
  await tester.enterText(find.widgetWithText(TextFormField, 'Password'), 'demo-pass-123');
  await tester.tap(find.widgetWithText(FilledButton, 'Log in'));
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('without a token the app opens on the login screen', (tester) async {
    await pumpApp(tester);

    expect(find.widgetWithText(FilledButton, 'Log in'), findsOneWidget);
  });

  testWidgets('staff credentials show the server message and stay on login', (tester) async {
    final repository = await pumpApp(
      tester,
      error: const ApiError(status: 401, code: 'not_a_patient', message: staffMessage),
    );

    await logIn(tester);

    expect(repository.logins.single, ('patient@smartcare.test', 'demo-pass-123'));
    expect(find.text(staffMessage), findsOneWidget);
    expect(find.text('Symptom check'), findsNothing);
  });

  testWidgets('a successful login goes to home', (tester) async {
    await pumpApp(tester);

    await logIn(tester);

    for (final tile in [
      'Symptom check',
      'Find hospitals',
      'My bookings',
      'Prescriptions',
      'Complaints',
    ]) {
      expect(find.text(tile), findsOneWidget);
    }
  });

  testWidgets('empty fields are caught before calling the server', (tester) async {
    final repository = await pumpApp(tester);

    await tester.tap(find.widgetWithText(FilledButton, 'Log in'));
    await tester.pumpAndSettle();

    expect(repository.logins, isEmpty);
    expect(find.text('Enter your email'), findsOneWidget);
  });
}
