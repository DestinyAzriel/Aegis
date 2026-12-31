import 'dart:async';
import 'dart:convert';
import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:web_socket_channel/web_socket_channel.dart';
import '../models/forensic_models.dart';
import '../services/api_service.dart';
import '../services/websocket_service.dart';

// ── API Service singleton ───────────────────────────────
final apiServiceProvider = Provider<ForensicApiService>((ref) {
  return ForensicApiService();
});

// ── WebSocket Service singleton ──────────────────────────
final webSocketServiceProvider = Provider<WebSocketService>((ref) {
  final service = WebSocketService();
  ref.onDispose(() => service.dispose());
  return service;
});

// ── Backend health check ────────────────────────────────
final backendOnlineProvider = StreamProvider<bool>((ref) async* {
  final api = ref.read(apiServiceProvider);
  while (true) {
    yield await api.checkHealth();
    await Future.delayed(const Duration(seconds: 2));
  }
});

// ── Live telemetry (polls /system/stats every 2s) ───────
final telemetryProvider = StreamProvider<TelemetryData>((ref) async* {
  final api = ref.read(apiServiceProvider);
  while (true) {
    try {
      yield await api.getTelemetry();
    } catch (e) {
      yield TelemetryData.empty();
    }
    await Future.delayed(const Duration(seconds: 2));
  }
});

// ── Device list (polls every 30s) ───────────────────────
final devicesProvider = StreamProvider<List<DeviceInfo>>((ref) async* {
  final api = ref.read(apiServiceProvider);
  while (true) {
    try {
      yield await api.getDevices();
    } catch (e) {
      yield [];
    }
    await Future.delayed(const Duration(seconds: 30));
  }
});

// ── Active jobs tracker (Hybrid: Polling + WebSocket) ────
class ActiveJobsNotifier extends StateNotifier<List<ForensicJob>> {
  final ForensicApiService _api;
  final WebSocketService _ws;
  final Map<String, Timer> _pollers = {};
  StreamSubscription? _wsSubscription;

  ActiveJobsNotifier(this._api, this._ws) : super([]) {
    _initWebSocket();
  }

  void _initWebSocket() {
    _wsSubscription = _ws.connect().listen((event) {
      final type = event['type'];
      final jobId = event['job_id'];
      
      if (jobId != null) {
        state = state.map((job) {
          if (job.jobId == jobId) {
            if (type == 'progress') {
              return ForensicJob(
                jobId: job.jobId,
                sessionId: job.sessionId,
                state: 'processing',
                progress: (event['progress'] ?? 0.0).toDouble(),
                artifactsFound: event['artifacts_found'] ?? job.artifactsFound,
                scannedSectors: event['scanned_sectors'] ?? job.scannedSectors,
                errors: job.errors,
              );
            } else if (type == 'completed') {
              return ForensicJob(
                jobId: job.jobId,
                sessionId: job.sessionId,
                state: 'completed',
                progress: 100.0,
                artifactsFound: event['artifacts_found'] ?? job.artifactsFound,
                scannedSectors: job.scannedSectors,
                errors: job.errors,
              );
            } else if (type == 'error') {
              return ForensicJob(
                jobId: job.jobId,
                sessionId: job.sessionId,
                state: 'failed',
                progress: job.progress,
                artifactsFound: job.artifactsFound,
                scannedSectors: job.scannedSectors,
                errors: [...job.errors, event['error'].toString()],
              );
            }
          }
          return job;
        }).toList();
      }
    });
  }

  void addJob(ForensicJob job) {
    if (!state.any((j) => j.jobId == job.jobId)) {
      state = [...state, job];
    }
  }

  void updateJob(String jobId, Map<String, dynamic> telemetry) {
    state = state.map((j) {
      if (j.jobId == jobId) {
        return ForensicJob(
          jobId: telemetry['job_id'] ?? jobId,
          sessionId: telemetry['session_id'] ?? j.sessionId,
          state: telemetry['status']?.toString().toLowerCase() ?? j.state,
          progress: (telemetry['progress_pct'] ?? j.progress).toDouble(),
          artifactsFound: telemetry['artifacts_found'] ?? j.artifactsFound,
          scannedSectors: telemetry['sectors_scanned'] ?? j.scannedSectors,
          errors: telemetry['error_msg'] != null ? [...j.errors, telemetry['error_msg']] : j.errors,
          phase: telemetry['phase'] ?? j.phase,
          phaseLabel: telemetry['phase_label'] ?? j.phaseLabel,
        );
      }
      return j;
    }).toList();
  }

  /// Track a newly started job with WebSocket telemetry (Task 4.5)
  void trackJob(String jobId, String sessionId) {
    // Add job to state if not exists
    if (!state.any((j) => j.jobId == jobId)) {
      final job = ForensicJob(
        jobId: jobId,
        sessionId: sessionId,
        state: 'queued',
        progress: 0,
        artifactsFound: 0,
        scannedSectors: 0,
        errors: [],
      );
      state = [...state, job];
    }

    try {
      final channel = WebSocketChannel.connect(
        Uri.parse('ws://127.0.0.1:8002/ws/jobs/$jobId'),
      );

      channel.stream.listen((event) {
        final data = json.decode(event);
        updateJob(jobId, data);
        
        final updated = state.firstWhere((j) => j.jobId == jobId);
        if (updated.isCompleted || updated.isFailed) {
          channel.sink.close();
        }
      }, onError: (err) {
        debugPrint("WS Job Stream Error: $err");
      }, onDone: () {
        debugPrint("WS Job Stream Closed for $jobId");
      });
    } catch (e) {
      debugPrint("Failed to connect to Job WS: $e");
    }
  }

  /// Cancel a running job
  Future<void> cancelJob(String jobId) async {
    await _api.cancelJob(jobId);
    _pollers[jobId]?.cancel();
    _pollers.remove(jobId);
    state = state.map((j) {
      if (j.jobId == jobId) {
        return ForensicJob(
          jobId: j.jobId,
          sessionId: j.sessionId,
          state: 'cancelled',
          progress: j.progress,
          artifactsFound: j.artifactsFound,
          scannedSectors: j.scannedSectors,
          errors: j.errors,
        );
      }
      return j;
    }).toList();
  }

  @override
  void dispose() {
    _wsSubscription?.cancel();
    for (final timer in _pollers.values) {
      timer.cancel();
    }
    super.dispose();
  }
}

final activeJobsProvider = StateNotifierProvider<ActiveJobsNotifier, List<ForensicJob>>((ref) {
  final api = ref.read(apiServiceProvider);
  final ws = ref.read(webSocketServiceProvider);
  return ActiveJobsNotifier(api, ws);
});

// ── All jobs polling ──────────────────────────────────
final jobsListProvider = StreamProvider<List<ForensicJob>>((ref) async* {
  final api = ref.read(apiServiceProvider);
  while (true) {
    try {
      yield await api.getJobs();
    } catch (e) {
      yield [];
    }
    await Future.delayed(const Duration(seconds: 5));
  }
});


// ── Threat intel ────────────────────────────────────────
final threatIntelProvider = FutureProvider<List<Map<String, dynamic>>>((ref) async {
  final api = ref.read(apiServiceProvider);
  return api.getThreatIntel();
});
// ── Partition map for a specific device ─────────────────
final partitionMapProvider = FutureProvider.family<PartitionMap?, String>((ref, deviceId) async {
  final api = ref.read(apiServiceProvider);
  final data = await api.getPartitionMap(deviceId);
  if (data != null) {
    return PartitionMap.fromJson(data);
  }
  return null;
});
// ── Historical sessions ────────────────────────────────
final sessionsProvider = FutureProvider<List<Map<String, dynamic>>>((ref) async {
  final api = ref.read(apiServiceProvider);
  return api.getSessions();
});

// ── System Health Polling ──────────────────────────────
class SystemHealthNotifier extends StateNotifier<SystemHealth> {
  final ForensicApiService _api;
  Timer? _timer;

  SystemHealthNotifier(this._api) : super(SystemHealth.empty()) {
    _startPolling();
  }

  void _startPolling() {
    _timer?.cancel();
    _timer = Timer.periodic(const Duration(seconds: 2), (_) async {
      state = await _api.getSystemHealth();
    });
  }

  @override
  void dispose() {
    _timer?.cancel();
    super.dispose();
  }
}

final systemHealthProvider = StateNotifierProvider<SystemHealthNotifier, SystemHealth>((ref) {
  return SystemHealthNotifier(ref.watch(apiServiceProvider));
});

final clustersProvider = FutureProvider.family<List<ArtifactCluster>, String?>((ref, sessionId) async {
  final api = ref.watch(apiServiceProvider);
  return await api.getClusters(sessionId: sessionId);
});



// ── Cases ─────────────────────────────────────────────
final casesProvider = StreamProvider<List<ForensicCase>>((ref) async* {
  final api = ref.read(apiServiceProvider);
  while (true) {
    yield await api.getCases();
    await Future.delayed(const Duration(seconds: 30));
  }
});

final caseDetailsProvider = FutureProvider.family<Map<String, dynamic>?, String>((ref, caseId) async {
  final api = ref.read(apiServiceProvider);
  return api.getCaseDetails(caseId);
});

// ── Settings ──────────────────────────────────────────
final settingsProvider = StateNotifierProvider<SettingsNotifier, AsyncValue<ForensicSettings>>((ref) {
  return SettingsNotifier(ref.read(apiServiceProvider));
});

class SettingsNotifier extends StateNotifier<AsyncValue<ForensicSettings>> {
  final ForensicApiService _api;

  SettingsNotifier(this._api) : super(const AsyncValue.loading()) {
    loadSettings();
  }

  Future<void> loadSettings() async {
    state = const AsyncValue.loading();
    final data = await _api.getSettings();
    if (data != null) {
      state = AsyncValue.data(ForensicSettings.fromJson(data));
    } else {
      state = AsyncValue.error('Failed to load settings', StackTrace.current);
    }
  }

  Future<bool> saveSettings(ForensicSettings settings) async {
    final data = await _api.updateSettings(settings.toJson());
    if (data != null) {
      state = AsyncValue.data(ForensicSettings.fromJson(data));
      return true;
    }
    return false;
  }
}

// ── Artifacts Polling ────────────────────────────────
final artifactsProvider = StreamProvider<List<ForensicArtifact>>((ref) async* {
  final api = ref.read(apiServiceProvider);
  while (true) {
    try {
      yield await api.getArtifacts(limit: 500);
    } catch (e) {
      yield [];
    }
    await Future.delayed(const Duration(seconds: 5));
  }
});


