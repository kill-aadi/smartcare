import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_error.dart';
import '../../core/directions.dart';
import '../../models/doctor.dart';
import '../../models/hospital.dart';
import '../../widgets/error_text.dart';
import 'hospital_repository.dart';

class HospitalDetailScreen extends ConsumerStatefulWidget {
  const HospitalDetailScreen({required this.hospitalId, super.key});

  final int hospitalId;

  @override
  ConsumerState<HospitalDetailScreen> createState() => _HospitalDetailScreenState();
}

class _HospitalDetailScreenState extends ConsumerState<HospitalDetailScreen> {
  Hospital? _hospital;
  List<Doctor> _doctors = const [];
  String? _error;

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final repository = ref.read(hospitalRepositoryProvider);
    try {
      final results = await Future.wait([
        repository.hospital(widget.hospitalId),
        repository.doctorsAt(widget.hospitalId),
      ]);
      if (mounted) {
        setState(() {
          _hospital = results[0] as Hospital;
          _doctors = results[1] as List<Doctor>;
        });
      }
    } on ApiError catch (error) {
      if (mounted) setState(() => _error = error.message);
    }
  }

  @override
  Widget build(BuildContext context) {
    final hospital = _hospital;
    return Scaffold(
      appBar: AppBar(title: Text(hospital?.name ?? 'Hospital')),
      body: hospital == null
          ? Center(child: _error == null ? const CircularProgressIndicator() : ErrorText(_error))
          : ListView(
              padding: const EdgeInsets.all(16),
              children: [
                Text('${hospital.place} · ${hospital.phone}'),
                const SizedBox(height: 8),
                OutlinedButton.icon(
                  icon: const Icon(Icons.directions),
                  label: const Text('Directions'),
                  onPressed: () => openDirections(hospital.latitude, hospital.longitude),
                ),
                const SizedBox(height: 16),
                Text('Doctors', style: Theme.of(context).textTheme.titleMedium),
                for (final doctor in _doctors)
                  Card(
                    child: ListTile(
                      title: Text(doctor.name),
                      subtitle: Text(
                        '${doctor.specialization} · ${doctor.qualification} · '
                        '${doctor.experienceYears} yrs',
                      ),
                      trailing: const Icon(Icons.chevron_right),
                      onTap: () =>
                          context.push('/doctors/${doctor.id}/sessions', extra: doctor.name),
                    ),
                  ),
                if (_doctors.isEmpty) const Text('No doctors listed yet.'),
              ],
            ),
    );
  }
}
