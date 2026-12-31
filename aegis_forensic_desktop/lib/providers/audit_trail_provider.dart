import 'dart:async';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../models/forensic_models.dart';
import 'forensic_providers.dart';

class AuditTrailNotifier extends StateNotifier<AsyncValue<List<AuditLogEntry>>> {
  final Ref _ref;
  Timer? _pollingTimer;

  AuditTrailNotifier(this._ref) : super(const AsyncValue.loading()) {
    fetch();
    _startPolling();
  }

  void _startPolling() {
    _pollingTimer?.cancel();
    _pollingTimer = Timer.periodic(const Duration(seconds: 5), (_) => fetch());
  }

  Future<void> fetch() async {
    try {
      final api = _ref.read(apiServiceProvider);
      final response = await api.getAuditTrail();
      state = AsyncValue.data(response);
    } catch (e, st) {
      state = AsyncValue.error(e, st);
    }
  }

  Future<Map<String, dynamic>?> verifyIntegrity() async {
    try {
      final api = _ref.read(apiServiceProvider);
      return await api.verifyAuditTrail();
    } catch (e) {
      return null;
    }
  }

  Future<bool> addNote(String actor, String note, {String? sessionId}) async {
    try {
      final api = _ref.read(apiServiceProvider);
      final success = await api.addAuditNote(actor, note, sessionId: sessionId);
      if (success) {
        await fetch();
      }
      return success;
    } catch (e) {
      return false;
    }
  }

  @override
  void dispose() {
    _pollingTimer?.cancel();
    super.dispose();
  }
}

final auditTrailProvider = StateNotifierProvider<AuditTrailNotifier, AsyncValue<List<AuditLogEntry>>>((ref) {
  return AuditTrailNotifier(ref);
});
