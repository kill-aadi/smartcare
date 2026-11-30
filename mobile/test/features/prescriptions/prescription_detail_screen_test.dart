import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:smartcare_patient/features/prescriptions/prescription_detail_screen.dart';
import 'package:smartcare_patient/features/prescriptions/prescription_repository.dart';
import 'package:smartcare_patient/models/booking.dart';
import 'package:smartcare_patient/models/pharmacy_request.dart';
import 'package:smartcare_patient/models/prescription.dart';

Prescription prescription(List<Map<String, dynamic>> requests) => Prescription.fromJson({
  'id': 12,
  'booking_id': 7,
  'created_at': '2030-01-15T10:00:00+05:30',
  'doctor': {
    'id': 2,
    'name': 'Dr Rx',
    'specialization': {'id': 1, 'name': 'General Physician'},
  },
  'hospital': {'id': 3, 'name': 'Riverside'},
  'symptoms': 'Fever',
  'diagnosis': 'Viral fever',
  'notes': 'Rest',
  'items': [
    {
      'medicine': 'Paracetamol 500 mg',
      'dosage': '1 tablet',
      'frequency': '3 times a day',
      'duration': '5 days',
    },
  ],
  'requests': requests,
});

Map<String, dynamic> request(String status, {String? amount, int id = 30}) => {
  'id': id,
  'pharmacy': {'id': 4, 'name': 'Riverside Pharmacy'},
  'status': status,
  'amount': amount,
};

class FakePrescriptionRepository implements PrescriptionRepository {
  FakePrescriptionRepository(this.current);

  Prescription current;
  final paid = <int>[];
  final forwarded = <(int, int)>[];

  @override
  Future<List<Prescription>> list() async => [current];

  @override
  Future<Prescription> detail(int id) async => current;

  @override
  Future<List<PharmacyOption>> pharmacies(int hospitalId) async => [
    const PharmacyOption(id: 4, name: 'Riverside Pharmacy', phone: '0487 1'),
  ];

  @override
  Future<PharmacyRequest> forward(int prescriptionId, int pharmacyId) async {
    forwarded.add((prescriptionId, pharmacyId));
    current = prescription([request('pending', id: 31)]);
    return PharmacyRequest.fromJson({
      'id': 31,
      'prescription_id': prescriptionId,
      'pharmacy': {'id': pharmacyId, 'name': 'Riverside Pharmacy', 'phone': '0487 1'},
      'status': 'pending',
      'amount': null,
      'created_at': '2030-01-15T10:00:00+05:30',
      'responded_at': null,
      'paid_at': null,
      'collected_at': null,
    });
  }

  @override
  Future<Payment> payRequest(int requestId) async {
    paid.add(requestId);
    current = prescription([request('paid', amount: '250.00')]);
    return const Payment(reference: 'SIM-1', amount: '250.00', provider: 'simulated');
  }
}

Future<FakePrescriptionRepository> pump(WidgetTester tester, Prescription p) async {
  final repository = FakePrescriptionRepository(p);
  await tester.pumpWidget(
    ProviderScope(
      overrides: [prescriptionRepositoryProvider.overrideWithValue(repository)],
      child: const MaterialApp(home: PrescriptionDetailScreen(prescriptionId: 12)),
    ),
  );
  await tester.pumpAndSettle();
  return repository;
}

Finder get forwardButton => find.widgetWithText(FilledButton, 'Send to a pharmacy');

void main() {
  testWidgets('shows the medicines', (tester) async {
    await pump(tester, prescription([]));

    expect(find.text('Paracetamol 500 mg'), findsOneWidget);
    expect(find.textContaining('1 tablet'), findsOneWidget);
  });

  testWidgets('an accepted request offers Pay with the amount and the simulated copy', (
    tester,
  ) async {
    final repository = await pump(tester, prescription([request('accepted', amount: '250.00')]));

    await tester.tap(find.widgetWithText(FilledButton, 'Pay ₹250.00'));
    await tester.pumpAndSettle();

    expect(repository.paid, [30]);
    expect(find.text(simulatedPaymentCopy), findsNothing); // paid now
  });

  testWidgets('accepted shows the simulated-payment copy under Pay', (tester) async {
    await pump(tester, prescription([request('accepted', amount: '250.00')]));

    expect(find.text(simulatedPaymentCopy), findsOneWidget);
  });

  testWidgets('pending waits for the pharmacy and cannot be sent again', (tester) async {
    await pump(tester, prescription([request('pending')]));

    expect(find.text('Waiting for the pharmacy'), findsOneWidget);
    expect(forwardButton, findsNothing);
  });

  testWidgets('rejected can be sent to another pharmacy', (tester) async {
    final repository = await pump(tester, prescription([request('rejected')]));

    expect(find.text('Rejected — you can send it to another pharmacy'), findsOneWidget);
    expect(tester.widget<FilledButton>(forwardButton).onPressed, isNotNull);

    await tester.tap(forwardButton);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Riverside Pharmacy').last);
    await tester.pumpAndSettle();

    expect(repository.forwarded, [(12, 4)]);
    expect(find.text('Waiting for the pharmacy'), findsOneWidget);
  });
}
