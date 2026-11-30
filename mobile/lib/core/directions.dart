import 'package:url_launcher/url_launcher.dart';

/// Google Maps directions from wherever the phone is to [lat],[lng]. No API key: it's a deep link
/// that opens the Maps app (or the browser). See ADR 0010.
Uri directionsUri(double lat, double lng) =>
    Uri.parse('https://www.google.com/maps/dir/?api=1&destination=$lat,$lng');

Future<bool> openDirections(double lat, double lng) =>
    launchUrl(directionsUri(lat, lng), mode: LaunchMode.externalApplication);
