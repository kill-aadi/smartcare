// End-to-end walk through the patient app against a real backend with the demo data.
//
//   docker compose up -d && docker compose exec web python manage.py seed_demo --flush
//   cd mobile && flutter drive --driver=test_driver/integration_test.dart \
//     --target=integration_test/demo_flow_test.dart -d emulator-5554 \
//     --dart-define=API_BASE_URL=http://10.0.2.2:8000
//
// It books (and pays for) a real session, so reseed afterwards. Screenshots land in
// docs/screenshots/. The phone's location is fixed to Thrissur so distances are repeatable and no
// permission dialog appears.
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:smartcare_patient/app.dart';
import 'package:smartcare_patient/core/api_client.dart';
import 'package:smartcare_patient/core/auth_session.dart';
import 'package:smartcare_patient/core/location.dart';
import 'package:smartcare_patient/core/token_store.dart';
import 'package:smartcare_patient/features/bookings/book_sheet.dart';

const thrissur = (lat: 10.5276, lng: 76.2144);

void main() {
  final binding = IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  /// Pumps until [finder] shows up (real network calls take a moment).
  Future<void> waitFor(WidgetTester tester, Finder finder, {int seconds = 20}) async {
    for (var i = 0; i < seconds * 10; i++) {
      await tester.pump(const Duration(milliseconds: 100));
      if (finder.hitTestable().evaluate().isNotEmpty) return; // on the top screen, not underneath
    }
    throw TestFailure('Timed out waiting for $finder');
  }

  Future<void> shot(WidgetTester tester, String name) async {
    FocusManager.instance.primaryFocus?.unfocus(); // hide the keyboard
    for (var i = 0; i < 15; i++) {
      await tester.pump(const Duration(milliseconds: 100)); // let page transitions finish
    }
    await binding.takeScreenshot(name);
  }

  Future<void> back(WidgetTester tester) async {
    await tester.pageBack();
    await tester.pump(const Duration(milliseconds: 600));
  }

  testWidgets('patient demo flow', (tester) async {
    await binding.convertFlutterSurfaceToImage();
    final store = SecureTokenStore();
    await store.clear(); // start logged out

    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          tokenStoreProvider.overrideWithValue(store),
          authSessionProvider.overrideWithValue(AuthSession(loggedIn: false)),
          locationProvider.overrideWithValue(() async => thrissur),
        ],
        child: const SmartCareApp(),
      ),
    );
    await waitFor(tester, find.widgetWithText(FilledButton, 'Log in'));
    await tester.enterText(find.widgetWithText(TextFormField, 'Email'), 'patient@smartcare.test');
    await tester.enterText(find.widgetWithText(TextFormField, 'Password'), 'demo-pass-123');
    await shot(tester, 'm06-login');
    await tester.tap(find.widgetWithText(FilledButton, 'Log in'));
    await waitFor(tester, find.text('Symptom check'));
    await shot(tester, 'm06-home');

    // 1. Symptom check → AI suggestion → a dermatologist's sessions → book → pay.
    await tester.tap(find.text('Symptom check'));
    await waitFor(tester, find.text('Suggest a doctor'));
    await tester.enterText(
      find.byType(TextField),
      'itchy red scaly patches on my elbows and scalp',
    );
    await tester.pump();
    await tester.tap(find.widgetWithText(FilledButton, 'Suggest a doctor'));
    await waitFor(tester, find.textContaining('Dermatology '));
    await shot(tester, 'm06-symptom-check');
    final firstDoctor = find.byIcon(Icons.chevron_right).first;
    FocusManager.instance.primaryFocus?.unfocus();
    await tester.pump(const Duration(milliseconds: 800));
    await tester.ensureVisible(firstDoctor);
    await shot(tester, 'm06-symptom-doctors');
    await tester.tap(firstDoctor);
    await waitFor(tester, find.textContaining('seats left'));
    await shot(tester, 'm06-doctor-sessions');
    await tester.tap(find.widgetWithText(FilledButton, 'Book').first);
    await waitFor(tester, find.widgetWithText(FilledButton, 'Book').last);
    await tester.pump(const Duration(milliseconds: 600)); // sheet slides up
    await tester.enterText(
      find.descendant(of: find.byType(BookSheet), matching: find.byType(TextField)),
      'Itchy scaly patches for two weeks',
    );
    await tester.tap(find.widgetWithText(FilledButton, 'Book').last);
    await waitFor(tester, find.textContaining('Your token:'));
    await shot(tester, 'm06-booked-token');
    await tester.tap(find.textContaining('Pay ₹'));
    await waitFor(tester, find.textContaining('SIM-'));
    await shot(tester, 'm06-paid');
    await tester.tapAt(const Offset(20, 40)); // close the sheet
    await tester.pump(const Duration(milliseconds: 600));
    await back(tester);
    await back(tester);

    // 2. My bookings with the live queue.
    await tester.tap(find.text('My bookings'));
    await waitFor(tester, find.textContaining('token'));
    await waitFor(tester, find.textContaining(RegExp(r'Now serving|your turn|finished|Starts')));
    await shot(tester, 'm06-my-bookings');
    await back(tester);

    // 3. Prescriptions: the one the pharmacy has priced.
    await tester.tap(find.text('Prescriptions'));
    await waitFor(tester, find.textContaining('Ready to pay'));
    await shot(tester, 'm06-prescriptions');
    await tester.tap(find.textContaining('Ready to pay'));
    await waitFor(tester, find.textContaining('Pay ₹'));
    await shot(tester, 'm06-prescription-pay');
    await back(tester);
    await back(tester);

    // 4. Complaints and hospitals nearby.
    await tester.tap(find.text('Complaints'));
    await waitFor(tester, find.text('Admin replied:'));
    await shot(tester, 'm06-complaints');
    await back(tester);
    await tester.tap(find.text('Find hospitals'));
    await waitFor(tester, find.textContaining('straight-line estimate'));
    await shot(tester, 'm06-hospitals-nearby');
  });
}
