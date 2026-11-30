import 'package:flutter_test/flutter_test.dart';
import 'package:smartcare_patient/core/directions.dart';

void main() {
  test('directions open Google Maps routing to the hospital', () {
    expect(
      directionsUri(10.5276, 76.2144).toString(),
      'https://www.google.com/maps/dir/?api=1&destination=10.5276,76.2144',
    );
  });
}
