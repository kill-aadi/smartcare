import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:smartcare_patient/features/complaints/complaint_repository.dart';
import 'package:smartcare_patient/features/complaints/complaints_screen.dart';
import 'package:smartcare_patient/models/complaint.dart';

class FakeComplaintRepository implements ComplaintRepository {
  final items = <Complaint>[
    Complaint.fromJson({
      'id': 1,
      'message': 'Wrong waiting time',
      'reply': 'Fixed, thanks.',
      'created_at': '2030-01-15T10:00:00+05:30',
      'replied_at': '2030-01-16T10:00:00+05:30',
    }),
  ];

  @override
  Future<List<Complaint>> mine() async => List.of(items);

  @override
  Future<Complaint> file(String message) async {
    final complaint = Complaint.fromJson({
      'id': 2,
      'message': message,
      'reply': '',
      'created_at': '2030-01-17T10:00:00+05:30',
      'replied_at': null,
    });
    items.insert(0, complaint);
    return complaint;
  }
}

void main() {
  testWidgets('lists complaints with replies and files a new one', (tester) async {
    await tester.pumpWidget(
      ProviderScope(
        overrides: [complaintRepositoryProvider.overrideWithValue(FakeComplaintRepository())],
        child: const MaterialApp(home: ComplaintsScreen()),
      ),
    );
    await tester.pumpAndSettle();

    expect(find.text('Fixed, thanks.'), findsOneWidget);

    await tester.enterText(find.byType(TextField), 'App is slow');
    await tester.pump(); // Send enables once there's text
    await tester.tap(find.widgetWithText(FilledButton, 'Send'));
    await tester.pumpAndSettle();

    expect(find.text('App is slow'), findsOneWidget); // in the list; the box was cleared
    expect(find.text('Waiting for a reply'), findsOneWidget);
  });
}
