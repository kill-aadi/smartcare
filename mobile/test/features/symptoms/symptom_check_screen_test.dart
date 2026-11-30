import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:smartcare_patient/core/location.dart';
import 'package:smartcare_patient/features/symptoms/ai_repository.dart';
import 'package:smartcare_patient/features/symptoms/symptom_check_screen.dart';
import 'package:smartcare_patient/models/suggestion.dart';

const disclaimer =
    'Not medical advice. SmartCare suggests which kind of doctor to see; it does not diagnose. '
    'In an emergency, contact your local emergency number.';

Map<String, dynamic> doctorJson(int id, String name, String specialisation) => {
  'id': id,
  'name': name,
  'specialization': {'id': 1, 'name': specialisation},
  'hospital': {'id': 5, 'name': 'Riverside Demo Hospital'},
  'distance_km': 1.2,
  'next_session': {'id': 9, 'date': '2030-01-15', 'start_time': '09:00:00', 'fee': '300.00'},
  'score': 0.9,
};

SuggestionResponse response({required bool confident, List<Map<String, dynamic>>? doctors}) =>
    SuggestionResponse.fromJson({
      'suggestions': [
        {'specialization_id': 2, 'name': 'Dermatology', 'probability': confident ? 0.82 : 0.16},
        {'specialization_id': 1, 'name': 'General Physician', 'probability': 0.12},
        {'specialization_id': 9, 'name': 'Endocrinology', 'probability': 0.03},
      ],
      'confident': confident,
      'message': confident ? null : "We're not sure — consider a General Physician.",
      'doctors': doctors ?? [doctorJson(1, 'Dr Gp', 'General Physician')],
      'disclaimer': disclaimer,
      'model_version': '1.0.0',
    });

class FakeAiRepository implements AiRepository {
  FakeAiRepository(this.answer);

  final SuggestionResponse answer;
  final calls = <String>[];

  @override
  Future<SuggestionResponse> suggest(String symptoms, {double? lat, double? lng}) async {
    calls.add(symptoms);
    return answer;
  }
}

Future<FakeAiRepository> pump(WidgetTester tester, SuggestionResponse answer) async {
  final repository = FakeAiRepository(answer);
  await tester.pumpWidget(
    ProviderScope(
      overrides: [
        aiRepositoryProvider.overrideWithValue(repository),
        locationProvider.overrideWithValue(() async => null), // no GPS in tests
      ],
      child: const MaterialApp(home: SymptomCheckScreen()),
    ),
  );
  return repository;
}

Finder get button => find.widgetWithText(FilledButton, 'Suggest a doctor');

Future<void> ask(WidgetTester tester, String text) async {
  await tester.enterText(find.byType(TextField), text);
  await tester.pump();
  await tester.ensureVisible(button);
  await tester.tap(button);
  await tester.pumpAndSettle();
}

void main() {
  testWidgets('the disclaimer is shown above the button before any input', (tester) async {
    await pump(tester, response(confident: true));

    expect(find.text(disclaimer), findsOneWidget);
    expect(tester.getTopLeft(find.text(disclaimer)).dy, lessThan(tester.getTopLeft(button).dy));
  });

  testWidgets('the button is disabled for empty or whitespace text', (tester) async {
    await pump(tester, response(confident: true));
    expect(tester.widget<FilledButton>(button).onPressed, isNull);

    await tester.enterText(find.byType(TextField), '   ');
    await tester.pump();
    expect(tester.widget<FilledButton>(button).onPressed, isNull);

    await tester.enterText(find.byType(TextField), 'itchy rash');
    await tester.pump();
    expect(tester.widget<FilledButton>(button).onPressed, isNotNull);
  });

  testWidgets('not confident: the GP banner and the doctors are shown', (tester) async {
    final repository = await pump(tester, response(confident: false));

    await ask(tester, 'asdf qwer');

    expect(repository.calls, ['asdf qwer']);
    expect(find.text("We're not sure — consider a General Physician."), findsOneWidget);
    expect(find.text('Dr Gp'), findsOneWidget);
  });

  testWidgets('confident: three bars with percentages', (tester) async {
    await pump(tester, response(confident: true));

    await ask(tester, 'itchy red scaly patches');

    expect(find.text('Dermatology 82%'), findsOneWidget);
    expect(find.text('General Physician 12%'), findsOneWidget);
    expect(find.text('Endocrinology 3%'), findsOneWidget);
    expect(find.byType(LinearProgressIndicator), findsNWidgets(3));
  });

  testWidgets('a confident answer with no doctors suggests a GP instead', (tester) async {
    await pump(tester, response(confident: true, doctors: []));

    await ask(tester, 'itchy red scaly patches');

    expect(
      find.text('No Dermatology doctors on SmartCare yet — try a General Physician.'),
      findsOneWidget,
    );
  });

  testWidgets('the text box allows at most 1000 characters', (tester) async {
    await pump(tester, response(confident: true));

    expect(tester.widget<TextField>(find.byType(TextField)).maxLength, 1000);
  });
}
