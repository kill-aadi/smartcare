import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../models/suggestion.dart';

/// The answer: three specialisations with bars, the "not sure" banner, and the ranked doctors.
class SuggestionView extends StatelessWidget {
  const SuggestionView(this.result, {super.key});

  final SuggestionResponse result;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final target = result.confident ? result.suggestions.first.name : 'General Physician';
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        if (result.message != null)
          Card(
            color: theme.colorScheme.tertiaryContainer,
            child: Padding(padding: const EdgeInsets.all(12), child: Text(result.message!)),
          ),
        Text('Most likely', style: theme.textTheme.titleMedium),
        const SizedBox(height: 8),
        for (final s in result.suggestions) ...[
          Text('${s.name} ${s.percent}%'),
          const SizedBox(height: 4),
          LinearProgressIndicator(value: s.probability, minHeight: 8),
          const SizedBox(height: 12),
        ],
        Text('Doctors · $target', style: theme.textTheme.titleMedium),
        if (result.doctors.isEmpty)
          Padding(
            padding: const EdgeInsets.symmetric(vertical: 8),
            child: Text('No $target doctors on SmartCare yet — try a General Physician.'),
          ),
        for (final doctor in result.doctors)
          Card(
            child: ListTile(
              title: Text(doctor.name),
              subtitle: Text(_details(doctor)),
              trailing: const Icon(Icons.chevron_right),
              onTap: () => context.push('/doctors/${doctor.id}/sessions', extra: doctor.name),
            ),
          ),
      ],
    );
  }

  static String _details(RankedDoctor doctor) {
    final parts = [
      doctor.hospitalName,
      if (doctor.distanceKm != null) '${doctor.distanceKm!.toStringAsFixed(1)} km',
      if (doctor.nextSession case final session?)
        'Next ${session.date.day}/${session.date.month} ${session.startTime} · ₹${session.fee}'
      else
        'No free sessions',
    ];
    return parts.join(' · ');
  }
}
