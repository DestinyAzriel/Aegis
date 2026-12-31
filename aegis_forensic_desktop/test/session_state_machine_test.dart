import 'package:flutter_test/flutter_test.dart';
import 'package:aegis_forensic_desktop/models/simple_recovery_models.dart';
import 'package:aegis_forensic_desktop/providers/session_state.dart';
import 'package:aegis_forensic_desktop/providers/simple_recovery_providers.dart' show SimpleStep;

void main() {
  group('SessionStateNotifier State Machine', () {
    late SessionStateNotifier notifier;

    const sampleLocation = LocationItem(
      id: 'drive_d',
      type: LocationType.drive,
      displayName: 'Data (D:)',
      subtitle: '100 GB free',
      sizeBytes: 200 * 1024 * 1024 * 1024,
      freeBytes: 100 * 1024 * 1024 * 1024,
    );

    const sampleItem = RecoveredFileItem(
      id: 'item_1',
      displayName: 'vacation_photo_01.jpg',
      category: 'photos',
      sizeBytes: 1024 * 1024,
      recoverability: RecoverabilityState.intact,
      reason: 'Fully intact',
    );

    setUp(() {
      notifier = SessionStateNotifier();
    });

    test('Initial state is SessionIdle', () {
      expect(notifier.state, isA<SessionIdle>());
      expect(notifier.state.step, equals(SimpleStep.chooseLocation));
    });

    test('selectLocation moves from Idle to LocationChosen', () {
      notifier.selectLocation(sampleLocation, {'photos', 'documents'});
      expect(notifier.state, isA<SessionLocationChosen>());
      final s = notifier.state as SessionLocationChosen;
      expect(s.location.id, equals('drive_d'));
      expect(s.categories, contains('photos'));
    });

    test('selectLocation with empty categories throws ArgumentError', () {
      expect(
        () => notifier.selectLocation(sampleLocation, {}),
        throwsArgumentError,
      );
    });

    test('startScan from Idle throws StateError (Defect 1 Guard)', () {
      expect(
        () => notifier.startScan('rec_123'),
        throwsStateError,
      );
    });

    test('startScan with empty recovery_id throws StateError', () {
      notifier.selectLocation(sampleLocation, {'photos'});
      expect(
        () => notifier.startScan(''),
        throwsStateError,
      );
    });

    test('startScan with valid recovery_id moves to SessionScanning', () {
      notifier.selectLocation(sampleLocation, {'photos'});
      notifier.startScan('rec_valid_001');

      expect(notifier.state, isA<SessionScanning>());
      final s = notifier.state as SessionScanning;
      expect(s.recoveryId, equals('rec_valid_001'));
      expect(s.location.id, equals('drive_d'));
      expect(s.step, equals(SimpleStep.scanAndReview));
    });

    test('updateScanTelemetry updates status and items', () {
      notifier.selectLocation(sampleLocation, {'photos'});
      notifier.startScan('rec_valid_001');

      const status = RecoveryStatus(
        recoveryId: 'rec_valid_001',
        locationId: 'drive_d',
        stage: 'quick_scan',
        percent: 25.0,
        bytesScanned: 50000000,
        totalBytes: 200000000,
        etaFormatted: '2 minutes left',
        filesFound: 1,
        categoryCounts: {},
      );

      notifier.updateScanTelemetry(status, [sampleItem]);

      expect(notifier.state, isA<SessionScanning>());
      final s = notifier.state as SessionScanning;
      expect(s.status?.percent, equals(25.0));
      expect(s.items.length, equals(1));
    });

    test('markScanComplete transitions to SessionScanComplete', () {
      notifier.selectLocation(sampleLocation, {'photos'});
      notifier.startScan('rec_valid_001');
      notifier.markScanComplete();

      expect(notifier.state, isA<SessionScanComplete>());
    });

    test('viewResults moves from Scanning to SessionSelecting', () {
      notifier.selectLocation(sampleLocation, {'photos'});
      notifier.startScan('rec_valid_001');
      notifier.viewResults();

      expect(notifier.state, isA<SessionSelecting>());
      expect(notifier.state.step, equals(SimpleStep.scanAndReview));
    });

    test('backToScan moves from Selecting back to Scanning with items preserved', () {
      notifier.selectLocation(sampleLocation, {'photos'});
      notifier.startScan('rec_valid_001');
      notifier.viewResults();
      expect(notifier.state, isA<SessionSelecting>());

      notifier.backToScan();
      expect(notifier.state, isA<SessionScanning>());
    });

    test('startRestore with zero selected items throws StateError (Defect 3 Guard)', () {
      notifier.selectLocation(sampleLocation, {'photos'});
      notifier.startScan('rec_valid_001');
      notifier.viewResults();

      expect(
        () => notifier.startRestore(r'E:\Recovered'),
        throwsStateError,
      );
    });

    test('startRestore with selected items moves to SessionRecovering', () {
      notifier.selectLocation(sampleLocation, {'photos'});
      notifier.startScan('rec_valid_001');
      notifier.viewResults();
      notifier.toggleSelectItem('item_1');

      notifier.startRestore(r'E:\Recovered');
      expect(notifier.state, isA<SessionRecovering>());
      final s = notifier.state as SessionRecovering;
      expect(s.selectedItemIds, contains('item_1'));
      expect(s.destinationPath, equals(r'E:\Recovered'));
    });

    test('finishRestore from non-recovering state throws StateError', () {
      expect(
        () => notifier.finishRestore({}),
        throwsStateError,
      );
    });

    test('finishRestore with all successful items creates SessionDone with allOk', () {
      notifier.selectLocation(sampleLocation, {'photos'});
      notifier.startScan('rec_valid_001');
      notifier.viewResults();
      notifier.toggleSelectItem('item_1');
      notifier.startRestore(r'E:\Recovered');

      notifier.finishRestore({
        'total_requested': 1,
        'recovered_count': 1,
        'damaged_count': 0,
        'failed_count': 0,
        'destination': r'E:\Recovered',
        'report_path': r'E:\Recovered\audit_report.json',
      });

      expect(notifier.state, isA<SessionDone>());
      final s = notifier.state as SessionDone;
      expect(s.status, equals(DoneStatus.allOk));
      expect(s.fullyRecovered, equals(1));
      expect(s.failedCount, equals(0));
      expect(s.step, equals(SimpleStep.recover));
    });

    test('recoverMore returns to SessionSelecting', () {
      notifier.selectLocation(sampleLocation, {'photos'});
      notifier.startScan('rec_valid_001');
      notifier.viewResults();
      notifier.toggleSelectItem('item_1');
      notifier.startRestore(r'E:\Recovered');
      notifier.finishRestore({
        'total_requested': 1,
        'recovered_count': 1,
        'damaged_count': 0,
        'failed_count': 0,
      });

      notifier.recoverMore();
      expect(notifier.state, isA<SessionSelecting>());
      final s = notifier.state as SessionSelecting;
      expect(s.selectedItemIds, isEmpty); // selection reset for next recovery
    });

    test('startOver returns to SessionIdle', () {
      notifier.selectLocation(sampleLocation, {'photos'});
      notifier.startOver();
      expect(notifier.state, isA<SessionIdle>());
    });

    test('fail transitions to SessionError preserving previous state', () {
      notifier.selectLocation(sampleLocation, {'photos'});
      notifier.fail('Disk disconnected', 'Please reconnect the disk');

      expect(notifier.state, isA<SessionError>());
      final s = notifier.state as SessionError;
      expect(s.message, equals('Disk disconnected'));
      expect(s.recommendation, equals('Please reconnect the disk'));
      expect(s.previousState, isA<SessionLocationChosen>());

      notifier.dismissError();
      expect(notifier.state, isA<SessionLocationChosen>());
    });
  });
}
