import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:material_ui/material_ui.dart';

void main() {
  runApp(const ProviderScope(child: SmartCareApp()));
}

/// Placeholder shell; the router and screens arrive with the auth feature.
class SmartCareApp extends StatelessWidget {
  const SmartCareApp({super.key});

  @override
  Widget build(BuildContext context) {
    return MaterialApp(
      title: 'SmartCare',
      theme: ThemeData(colorSchemeSeed: const Color(0xFF0D6EFD), useMaterial3: true),
      home: const Scaffold(body: Center(child: Text('SmartCare'))),
    );
  }
}
