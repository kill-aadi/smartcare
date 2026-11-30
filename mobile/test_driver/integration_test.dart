import 'dart:io';

import 'package:integration_test/integration_test_driver_extended.dart';

/// Saves each `binding.takeScreenshot('m06-…')` to docs/screenshots/.
Future<void> main() => integrationDriver(
  onScreenshot: (name, bytes, [args]) async {
    await File('../docs/screenshots/$name.png').writeAsBytes(bytes);
    return true;
  },
);
