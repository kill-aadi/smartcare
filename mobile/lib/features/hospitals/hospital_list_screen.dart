import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:go_router/go_router.dart';
import 'package:material_ui/material_ui.dart';

import '../../core/api_error.dart';
import '../../core/location.dart';
import '../../models/hospital.dart';
import '../../widgets/error_text.dart';
import 'hospital_repository.dart';

class HospitalListScreen extends ConsumerStatefulWidget {
  const HospitalListScreen({super.key});

  @override
  ConsumerState<HospitalListScreen> createState() => _HospitalListScreenState();
}

class _HospitalListScreenState extends ConsumerState<HospitalListScreen> {
  final _search = TextEditingController();
  bool _nearby = true;
  bool _noLocation = false;
  bool _loading = false;
  String? _error;
  List<Hospital> _hospitals = const [];

  @override
  void initState() {
    super.initState();
    _load();
  }

  @override
  void dispose() {
    _search.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    setState(() {
      _loading = true;
      _error = null;
    });
    final here = _nearby ? await ref.read(locationProvider)() : null;
    try {
      final hospitals = await ref
          .read(hospitalRepositoryProvider)
          .hospitals(search: _search.text, lat: here?.lat, lng: here?.lng);
      if (mounted) {
        setState(() {
          _hospitals = hospitals;
          _noLocation = _nearby && here == null;
        });
      }
    } on ApiError catch (error) {
      if (mounted) setState(() => _error = error.message);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: const Text('Find hospitals')),
      body: RefreshIndicator(
        onRefresh: _load,
        child: ListView(
          padding: const EdgeInsets.all(16),
          children: [
            TextField(
              controller: _search,
              textInputAction: TextInputAction.search,
              onSubmitted: (_) => _load(),
              decoration: const InputDecoration(
                prefixIcon: Icon(Icons.search),
                labelText: 'Search by name or town',
              ),
            ),
            SwitchListTile(
              contentPadding: EdgeInsets.zero,
              title: const Text('Nearby first'),
              value: _nearby,
              onChanged: (value) {
                setState(() => _nearby = value);
                _load();
              },
            ),
            if (_noLocation) const Text('Turn on location to sort by distance.'),
            ErrorText(_error),
            if (_loading) const LinearProgressIndicator(),
            for (final hospital in _hospitals)
              Card(
                child: ListTile(
                  title: Text(hospital.name),
                  subtitle: Text(_subtitle(hospital)),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () => context.push('/hospitals/${hospital.id}'),
                ),
              ),
            if (!_loading && _hospitals.isEmpty && _error == null)
              const Padding(padding: EdgeInsets.all(16), child: Text('No hospitals found.')),
          ],
        ),
      ),
    );
  }

  static String _subtitle(Hospital hospital) => [
    hospital.place,
    if (hospital.distanceKm != null)
      '${hospital.distanceKm!.toStringAsFixed(1)} km · ~${hospital.straightLineMinutes} min '
          '(straight-line estimate)',
  ].join(' · ');
}
