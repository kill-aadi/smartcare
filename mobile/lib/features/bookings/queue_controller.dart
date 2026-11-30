import 'dart:async';

import 'package:material_ui/material_ui.dart';

/// Calls [onTick] now and every [interval] while the app is in the foreground.
///
/// Owned by a widget's State: start it in initState, dispose it in dispose. Leaving the screen
/// disposes it (no more requests); backgrounding the app pauses it and resuming polls at once.
class QueuePoller {
  QueuePoller({required this.onTick, this.interval = const Duration(seconds: 15)});

  final Future<void> Function() onTick;
  final Duration interval;
  Timer? _timer;
  AppLifecycleListener? _lifecycle;

  void start() {
    _lifecycle = AppLifecycleListener(onResume: _resume, onPause: _pause, onHide: _pause);
    _resume();
  }

  void _resume() {
    _timer?.cancel();
    onTick();
    _timer = Timer.periodic(interval, (_) => onTick());
  }

  void _pause() {
    _timer?.cancel();
    _timer = null;
  }

  void dispose() {
    _pause();
    _lifecycle?.dispose();
  }
}
