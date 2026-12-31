import 'package:flutter/foundation.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../models/simple_recovery_models.dart';
import 'simple_recovery_providers.dart' show SimpleStep;

/// Detailed outcome status for recovery completion.
enum DoneStatus {
  allOk,
  someFailed,
  allFailed,
  cancelled,
}

/// Abstract base class for all session states in Simple Mode.
@immutable
sealed class SessionState {
  const SessionState();

  SimpleStep get step;
}

/// Idle: Waiting for user to select a location.
class SessionIdle extends SessionState {
  const SessionIdle();

  @override
  SimpleStep get step => SimpleStep.chooseLocation;

  @override
  String toString() => 'SessionIdle()';
}

/// LocationChosen: Drive or folder selected with recovery categories.
class SessionLocationChosen extends SessionState {
  final LocationItem location;
  final Set<String> categories;

  const SessionLocationChosen({
    required this.location,
    required this.categories,
  });

  @override
  SimpleStep get step => SimpleStep.chooseLocation;

  @override
  String toString() => 'SessionLocationChosen(location: ${location.displayName}, categories: $categories)';
}

/// Scanning: Active recovery scan running against the backend.
class SessionScanning extends SessionState {
  final LocationItem location;
  final String recoveryId;
  final Set<String> categories;
  final RecoveryStatus? status;
  final List<RecoveredFileItem> items;
  final bool isPaused;

  const SessionScanning({
    required this.location,
    required this.recoveryId,
    required this.categories,
    this.status,
    this.items = const [],
    this.isPaused = false,
  });

  SessionScanning copyWith({
    RecoveryStatus? status,
    List<RecoveredFileItem>? items,
    bool? isPaused,
  }) {
    return SessionScanning(
      location: location,
      recoveryId: recoveryId,
      categories: categories,
      status: status ?? this.status,
      items: items ?? this.items,
      isPaused: isPaused ?? this.isPaused,
    );
  }

  @override
  SimpleStep get step => SimpleStep.scanAndReview;

  @override
  String toString() => 'SessionScanning(recoveryId: $recoveryId, stage: ${status?.stage}, items: ${items.length})';
}

/// ScanComplete: Scan finished. Ready to inspect results.
class SessionScanComplete extends SessionState {
  final LocationItem location;
  final String recoveryId;
  final Set<String> categories;
  final RecoveryStatus? status;
  final List<RecoveredFileItem> items;
  final bool hasResults;

  const SessionScanComplete({
    required this.location,
    required this.recoveryId,
    required this.categories,
    this.status,
    required this.items,
    required this.hasResults,
  });

  @override
  SimpleStep get step => SimpleStep.scanAndReview;

  @override
  String toString() => 'SessionScanComplete(items: ${items.length}, hasResults: $hasResults)';
}

/// Selecting: User is browsing, filtering, and choosing files on the Scan & review screen.
class SessionSelecting extends SessionState {
  final LocationItem location;
  final String recoveryId;
  final Set<String> categories;
  final List<RecoveredFileItem> items;
  final Set<String> selectedItemIds;
  final String destinationPath;

  const SessionSelecting({
    required this.location,
    required this.recoveryId,
    required this.categories,
    required this.items,
    this.selectedItemIds = const {},
    this.destinationPath = r'D:\Recovered',
  });

  SessionSelecting copyWith({
    List<RecoveredFileItem>? items,
    Set<String>? selectedItemIds,
    String? destinationPath,
  }) {
    return SessionSelecting(
      location: location,
      recoveryId: recoveryId,
      categories: categories,
      items: items ?? this.items,
      selectedItemIds: selectedItemIds ?? this.selectedItemIds,
      destinationPath: destinationPath ?? this.destinationPath,
    );
  }

  @override
  SimpleStep get step => SimpleStep.scanAndReview;

  @override
  String toString() => 'SessionSelecting(total: ${items.length}, selected: ${selectedItemIds.length})';
}

/// Recovering: Restoration request in flight to backend.
class SessionRecovering extends SessionState {
  final LocationItem location;
  final String recoveryId;
  final Set<String> categories;
  final List<RecoveredFileItem> items;
  final Set<String> selectedItemIds;
  final String destinationPath;

  const SessionRecovering({
    required this.location,
    required this.recoveryId,
    required this.categories,
    required this.items,
    required this.selectedItemIds,
    required this.destinationPath,
  });

  @override
  SimpleStep get step => SimpleStep.scanAndReview;

  @override
  String toString() => 'SessionRecovering(restoring: ${selectedItemIds.length} to $destinationPath)';
}

/// Done: Restoration completed with verifiable results from backend.
class SessionDone extends SessionState {
  final LocationItem location;
  final String recoveryId;
  final String destinationPath;
  final DoneStatus status;
  final int totalRequested;
  final int fullyRecovered;
  final int repairedCount;
  final int failedCount;
  final String? reportPath;
  final List<Map<String, dynamic>> results;

  const SessionDone({
    required this.location,
    required this.recoveryId,
    required this.destinationPath,
    required this.status,
    required this.totalRequested,
    required this.fullyRecovered,
    required this.repairedCount,
    required this.failedCount,
    this.reportPath,
    this.results = const [],
  });

  @override
  SimpleStep get step => SimpleStep.recover;

  @override
  String toString() => 'SessionDone(status: $status, recovered: $fullyRecovered, repaired: $repairedCount, failed: $failedCount)';
}

/// Error: An operational error occurred; preserves previous state to allow retry or back navigation.
class SessionError extends SessionState {
  final String message;
  final String? recommendation;
  final SessionState previousState;

  const SessionError({
    required this.message,
    this.recommendation,
    required this.previousState,
  });

  @override
  SimpleStep get step => previousState.step;

  @override
  String toString() => 'SessionError(message: $message, previous: $previousState)';
}

// ─────────────────────────────────────────────────────────────────────────────
// STATE NOTIFIER
// ─────────────────────────────────────────────────────────────────────────────

class SessionStateNotifier extends StateNotifier<SessionState> {
  SessionStateNotifier() : super(const SessionIdle());

  /// Transition: select a location and category filters.
  void selectLocation(LocationItem location, Set<String> categories) {
    if (categories.isEmpty) {
      throw ArgumentError('Categories cannot be empty when selecting a location.');
    }
    state = SessionLocationChosen(location: location, categories: categories);
  }

  /// Transition: update categories while on location screen.
  void updateCategories(Set<String> categories) {
    final current = state;
    if (current is SessionLocationChosen) {
      state = SessionLocationChosen(location: current.location, categories: categories);
    }
  }

  /// Transition: deselect location back to Idle.
  void clearLocation() {
    state = const SessionIdle();
  }

  /// Transition: start a recovery scan with a confirmed recovery_id from backend.
  void startScan(String recoveryId) {
    final current = state;
    if (current is! SessionLocationChosen) {
      throw StateError('Cannot start scan from state: ${current.runtimeType}. A location must be chosen first.');
    }
    if (recoveryId.trim().isEmpty) {
      throw StateError('Cannot scan without a valid recovery_id from the backend.');
    }
    if (current.categories.isEmpty) {
      throw StateError('Cannot start scan with empty categories.');
    }

    state = SessionScanning(
      location: current.location,
      recoveryId: recoveryId,
      categories: current.categories,
    );
  }

  /// Update live scanning telemetry from polling.
  void updateScanTelemetry(RecoveryStatus status, List<RecoveredFileItem> items) {
    final current = state;
    if (current is SessionScanning) {
      state = current.copyWith(status: status, items: items);
      if (status.stage == 'completed' || status.percent >= 100.0) {
        markScanComplete();
      }
    }
  }

  /// Toggle pause state during scan.
  void setScanPaused(bool isPaused) {
    final current = state;
    if (current is SessionScanning) {
      state = current.copyWith(isPaused: isPaused);
    }
  }

  /// Transition: scan finished (all stages complete).
  void markScanComplete() {
    final current = state;
    if (current is SessionScanning) {
      state = SessionScanComplete(
        location: current.location,
        recoveryId: current.recoveryId,
        categories: current.categories,
        status: current.status,
        items: current.items,
        hasResults: current.items.isNotEmpty,
      );
    }
  }

  /// Transition: navigate from Scan to Results view.
  void viewResults() {
    final current = state;
    if (current is SessionScanning) {
      state = SessionSelecting(
        location: current.location,
        recoveryId: current.recoveryId,
        categories: current.categories,
        items: current.items,
      );
    } else if (current is SessionScanComplete) {
      state = SessionSelecting(
        location: current.location,
        recoveryId: current.recoveryId,
        categories: current.categories,
        items: current.items,
      );
    } else {
      throw StateError('Cannot view results from state: ${current.runtimeType}');
    }
  }

  /// Transition: Back button from Results to Scan view.
  void backToScan() {
    final current = state;
    if (current is SessionSelecting) {
      state = SessionScanning(
        location: current.location,
        recoveryId: current.recoveryId,
        categories: current.categories,
        items: current.items,
      );
    } else {
      throw StateError('Cannot go back to scan from state: ${current.runtimeType}');
    }
  }

  /// Toggle item selection.
  void toggleSelectItem(String itemId) {
    final current = state;
    if (current is SessionSelecting) {
      final next = Set<String>.from(current.selectedItemIds);
      if (next.contains(itemId)) {
        next.remove(itemId);
      } else {
        next.add(itemId);
      }
      state = current.copyWith(selectedItemIds: next);
    }
  }

  /// Set selection to a specific set of IDs.
  void setSelection(Set<String> itemIds) {
    final current = state;
    if (current is SessionSelecting) {
      state = current.copyWith(selectedItemIds: itemIds);
    }
  }

  /// Update destination folder.
  void setDestinationPath(String path) {
    final current = state;
    if (current is SessionSelecting) {
      state = current.copyWith(destinationPath: path);
    }
  }

  /// Transition: Begin restoration of selected files.
  void startRestore(String destination) {
    final current = state;
    if (current is! SessionSelecting) {
      throw StateError('Cannot start restore from state: ${current.runtimeType}');
    }
    if (current.selectedItemIds.isEmpty) {
      throw StateError('Cannot start recovery with zero items selected.');
    }
    if (destination.trim().isEmpty) {
      throw StateError('Cannot start recovery without a destination folder.');
    }

    state = SessionRecovering(
      location: current.location,
      recoveryId: current.recoveryId,
      categories: current.categories,
      items: current.items,
      selectedItemIds: current.selectedItemIds,
      destinationPath: destination,
    );
  }

  /// Transition: Restoration finished with verified backend result.
  void finishRestore(Map<String, dynamic> response) {
    final current = state;
    if (current is! SessionRecovering) {
      throw StateError('Cannot transition to Done without an active recovery in progress.');
    }

    final totalReq = response['total_requested'] as int? ?? current.selectedItemIds.length;
    final fullyRec = response['recovered_count'] as int? ?? 0;
    final repaired = response['damaged_count'] as int? ?? 0;
    final failed = response['failed_count'] as int? ?? 0;
    final dest = response['destination'] as String? ?? current.destinationPath;
    final report = response['report_path'] as String?;
    final rawResults = (response['results'] as List<dynamic>?)
            ?.map((e) => Map<String, dynamic>.from(e as Map))
            .toList() ??
        [];

    final DoneStatus doneStatus;
    if (failed == 0 && (fullyRec > 0 || repaired > 0)) {
      doneStatus = DoneStatus.allOk;
    } else if (fullyRec > 0 || repaired > 0) {
      doneStatus = DoneStatus.someFailed;
    } else {
      doneStatus = DoneStatus.allFailed;
    }

    state = SessionDone(
      location: current.location,
      recoveryId: current.recoveryId,
      destinationPath: dest,
      status: doneStatus,
      totalRequested: totalReq,
      fullyRecovered: fullyRec,
      repairedCount: repaired,
      failedCount: failed,
      reportPath: report,
      results: rawResults,
    );
  }

  /// Transition: Return from Done to Selecting ("Recover more").
  void recoverMore() {
    final current = state;
    if (current is! SessionDone) {
      throw StateError('Cannot recover more from state: ${current.runtimeType}');
    }
    // Return to selecting with previous location, recoveryId, and cleared selection
    state = SessionSelecting(
      location: current.location,
      recoveryId: current.recoveryId,
      categories: const {'photos', 'videos', 'documents'},
      items: const [],
      selectedItemIds: const {},
      destinationPath: current.destinationPath,
    );
  }

  /// Transition: Reset everything to Idle.
  void startOver() {
    state = const SessionIdle();
  }

  /// Transition: Cancel scan and return to Idle.
  void cancelScan() {
    state = const SessionIdle();
  }

  /// Transition: Surface an honest error while preserving context.
  void fail(String message, [String? recommendation]) {
    state = SessionError(
      message: message,
      recommendation: recommendation,
      previousState: state,
    );
  }

  /// Dismiss error banner and restore previous state.
  void dismissError() {
    final current = state;
    if (current is SessionError) {
      state = current.previousState;
    }
  }
}

final sessionStateProvider = StateNotifierProvider<SessionStateNotifier, SessionState>((ref) {
  return SessionStateNotifier();
});
