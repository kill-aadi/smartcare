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
  bool _running = false;

  void start() {
    _lifecycle = AppLifecycleListener(onResume: _resume, onPause: _pause, onHide: _pause);
    _resume();
  }

  void _resume() {
    _timer?.cancel();
    _tick();
    _timer = Timer.periodic(interval, (_) => _tick());
  }

  /// Skips a tick while the previous request is still running, so an old answer can't arrive
  /// after a newer one.
  Future<void> _tick() async {
    if (_running) return;
    _running = true;
    try {
      await onTick();
    } finally {
      _running = false;
    }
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
