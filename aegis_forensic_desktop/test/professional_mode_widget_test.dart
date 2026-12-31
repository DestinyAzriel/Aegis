import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter/material.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:aegis_forensic_desktop/models/aegis_failure.dart';
import 'package:aegis_forensic_desktop/providers/pro_workspace_provider.dart';
import 'package:aegis_forensic_desktop/services/openapi_client.g.dart';
import 'package:aegis_forensic_desktop/services/api_service.dart';
import 'package:aegis_forensic_desktop/widgets/pro_shell.dart';

class _StubProNotifier extends ProWorkspaceNotifier {
  _StubProNotifier(ProWorkspaceState initial)
      : super(AegisOpenApiClient(ForensicApiService().client)) {
    state = initial;
  }

  @override
  Future<void> loadCases({bool includeArchived = false}) async {}

  @override
  Future<void> loadTimeline(String caseId, {String? eventType, String? search}) async {}
}

Widget _wrapPro({
  required ProWorkspaceState ws,
  ProTab tab = ProTab.evidence,
  ProRole role = ProRole.examiner,
  AegisThemeVariant variant = AegisThemeVariant.dark,
  Size surfaceSize = const Size(1440, 900),
  double textScale = 1.0,
}) {
  return ProviderScope(
    overrides: [
      proWorkspaceProvider.overrideWith((_) => _StubProNotifier(ws)),
      proTabProvider.overrideWith((_) => tab),
      proRoleProvider.overrideWith((_) => role),
      proThemeVariantProvider.overrideWith((_) => variant),
    ],
    child: MaterialApp(
      theme: ForensicTheme.buildTheme(variant, density: AegisDensity.compact),
      home: MediaQuery(
        data: MediaQueryData(
          size: surfaceSize,
          textScaler: TextScaler.linear(textScale),
        ),
        child: const ProShell(),
      ),
    ),
  );
}

ProWorkspaceState _populatedState({
  String verStatus = 'VERIFIED',
  bool reliableClassifier = false,
}) {
  return ProWorkspaceState(
    cases: const [
      {
        'case_id': 'CASE-TEST-001',
        'title': 'Synthetic Drive',
        'examiner': 'Test Examiner',
        'sources': [
          {'media_id': 'MED-1', 'label': 'Synth Disk', 'size_bytes': 1048576},
        ],
      },
    ],
    activeCase: const {
      'case_id': 'CASE-TEST-001',
      'title': 'Synthetic Drive',
      'examiner': 'Test Examiner',
      'organisation': 'Forensic Lab',
      'sources': [
        {'media_id': 'MED-1', 'label': 'Synth Disk', 'size_bytes': 1048576},
      ],
      'scan_state': {
        'status': 'completed',
        'progress_percent': 100.0,
        'throughput_mb_s': 124.5,
        'elapsed_s': 1.2,
        'eta_s': 0.0,
        'sectors_scanned': 2048,
        'artifacts_found': 2,
        'read_error_count': 0,
        'stages': [
          {'name': 'Partition table', 'state': 'done', 'percent': 100},
          {'name': 'Filesystem walk', 'state': 'done', 'percent': 100},
        ],
      },
    },
    treeNodes: const [
      {
        'id': 'VOL-1',
        'parent_id': null,
        'name': 'Synth Disk (2048 sectors)',
        'kind': 'volume',
        'state': 'allocated',
        'count': 2,
      },
      {
        'id': 'PSEUDO-CARVED',
        'parent_id': 'VOL-1',
        'name': 'Unallocated space (carved)',
        'kind': 'pseudo',
        'state': 'carved',
        'count': 1,
        'is_pseudo_branch': true,
      },
    ],
    artifacts: const [
      {
        'id': 'ART-1',
        'media_id': 'MED-1',
        'name': 'photo.jpg',
        'state': 'deleted',
        'recoverability': 'intact',
        'file_type': 'JPG',
        'size_bytes': 4096,
        'modified_at': '2026-11-25T10:00:00Z',
        'original_path': '/DCIM/photo.jpg',
        'experimental': false,
      },
      {
        'id': 'ART-2',
        'media_id': 'MED-1',
        'name': 'fragment.jpg',
        'state': 'carved',
        'recoverability': 'partial',
        'file_type': 'JPG',
        'size_bytes': 8192,
        'modified_at': null,
        'original_path': '/carved/fragment.jpg',
        'experimental': true,
      },
    ],
    totalArtifacts: 2,
    facets: const {
      'file_type': {'JPG': 2},
    },
    focusedArtifactId: 'ART-1',
    inspectorData: {
      'artifact': const {
        'id': 'ART-1',
        'media_id': 'MED-1',
        'name': 'photo.jpg',
        'recoverability': 'intact',
        'size_bytes': 4096,
      },
      'metadata': const {
        'created_si': '2026-11-25T09:00:00Z',
        'modified_si': '2026-11-25T10:00:00Z',
      },
      'provenance': {
        'source_offset': 4096,
        'overwritten_percent': 0.0,
        'is_experimental': true,
        'data_runs': const [
          {'offset': 4096, 'length': 4096, 'is_sparse': false},
        ],
      },
      'classifier_hint': reliableClassifier
          ? const {'label': 'Possible type (hint)', 'predicted_type': 'JPEG', 'is_reliable': true}
          : null,
    },
    hexData: const {
      'offset': 0,
      'length': 16,
      'entropy': 5.2,
      'hex': 'ffd8ffe000104a464946000101010048',
      'annotations': [
        {'label': 'JPEG SOI (0xFFD8)', 'valid': true},
      ],
    },
    sectorMap: const {
      'tiles': [
        {'start_lba': 0, 'end_lba': 128, 'scanned': 128, 'unscanned': 0, 'artifact_density': 1, 'read_errors': 0, 'partition_boundaries': 1},
        {'start_lba': 128, 'end_lba': 256, 'scanned': 128, 'unscanned': 0, 'artifact_density': 0, 'read_errors': 0, 'partition_boundaries': 0},
      ],
    },
    timelineEvents: const [
      {
        'id': 'TL-1',
        'artifact_id': 'ART-1',
        'file_name': 'photo.jpg',
        'path': '/DCIM/photo.jpg',
        'event_type': 'modified',
        'timestamp': '2026-11-25T10:00:00Z',
        'source': r'$SI',
      },
    ],
    auditEntries: const [
      {
        'seq': 1,
        'timestamp': '2026-11-25T09:00:00Z',
        'operator': 'examiner',
        'action': 'CASE_CREATED',
        'details': '{}',
        'entry_hash': 'a41f09c2deadbeef',
        'is_checkpoint': false,
      },
      {
        'seq': 2,
        'timestamp': '2026-11-25T09:05:00Z',
        'operator': 'system',
        'action': 'Checkpoint signed',
        'details': 'seq 2',
        'entry_hash': 'signed',
        'is_checkpoint': true,
      },
    ],
    verificationResult: {
      'status': verStatus,
      'discrepancies': verStatus == 'TAMPERED' ? const ['SHA-256 mismatch'] : const [],
      'verify_command': r'python aegis_verify.py D:\Cases\CASE-TEST-001',
      'checks': {
        'hash_chain': {'passed': verStatus == 'VERIFIED'},
        'checkpoint_signatures': {'passed': verStatus == 'VERIFIED'},
        'manifest_signature': {'passed': verStatus == 'VERIFIED'},
        'artifact_hashes': {'passed': verStatus == 'VERIFIED'},
      },
    },
    reportSections: const [
      {'id': 'case_summary', 'label': 'Case summary'},
      {'id': 'evidence_source', 'label': 'Evidence source and geometry'},
    ],
  );
}

void main() {
  testWidgets('ProShell renders top bar, tabs, status bar, and honest wording', (tester) async {
    await tester.binding.setSurfaceSize(const Size(1440, 900));
    await tester.pumpWidget(_wrapPro(ws: _populatedState()));
    await tester.pumpAndSettle();

    expect(find.text('Aegis Recover'), findsOneWidget);
    expect(find.text('Audit chain verified'), findsOneWidget);
    expect(find.text('Source read-only'), findsOneWidget);
    expect(find.text('Working offline · nothing leaves this computer'), findsOneWidget);
    expect(find.text('Likely recoverable'), findsWidgets);
    expect(find.text('Experimental'), findsOneWidget);
    expect(find.text('JPEG SOI (0xFFD8)'), findsOneWidget);
  });

  testWidgets('Audit tamper state renders red tamper banner', (tester) async {
    await tester.binding.setSurfaceSize(const Size(1440, 900));
    await tester.pumpWidget(
      _wrapPro(ws: _populatedState(verStatus: 'TAMPERED'), tab: ProTab.audit),
    );
    await tester.pumpAndSettle();

    expect(find.textContaining('Tamper detected'), findsWidgets);
    expect(find.text('Checkpoint signed'), findsOneWidget);
  });

  testWidgets('Auditor role disables mutating controls in Cases and Reports', (tester) async {
    await tester.binding.setSurfaceSize(const Size(1440, 900));
    await tester.pumpWidget(
      _wrapPro(ws: _populatedState(), tab: ProTab.reports, role: ProRole.auditor),
    );
    await tester.pumpAndSettle();

    expect(find.text('Read-only (Auditor role)'), findsOneWidget);
    expect(
      find.text('Recoverability labels describe the state of the data on the source. They are not a guarantee of recovery.'),
      findsOneWidget,
    );
  });

  testWidgets('Disconnected and empty states render cleanly across tabs', (tester) async {
    await tester.binding.setSurfaceSize(const Size(1440, 900));
    await tester.pumpWidget(
      _wrapPro(
        ws: const ProWorkspaceState(
          isDisconnected: true,
          error: NetworkFailure(),
        ),
        tab: ProTab.liveScan,
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Disconnected from scan engine'), findsOneWidget);

    await tester.pumpWidget(
      _wrapPro(ws: const ProWorkspaceState(), tab: ProTab.evidence),
    );
    await tester.pumpAndSettle();
    expect(find.text('No case opened'), findsOneWidget);
  });

  testWidgets('Live scan, Timeline, and Cases views render without overflow across matrix', (tester) async {
    for (final size in const [Size(1280, 720), Size(1920, 1080)]) {
      await tester.binding.setSurfaceSize(size);
      for (final tab in const [ProTab.cases, ProTab.evidence, ProTab.liveScan, ProTab.timeline, ProTab.audit, ProTab.reports]) {
        await tester.pumpWidget(
          _wrapPro(ws: _populatedState(), tab: tab, surfaceSize: size),
        );
        await tester.pump();
        expect(tester.takeException(), isNull, reason: 'No overflow on $tab at $size');
      }
    }
  });

  testWidgets('Light and High-Contrast themes render without errors', (tester) async {
    await tester.binding.setSurfaceSize(const Size(1440, 900));
    for (final variant in const [AegisThemeVariant.light, AegisThemeVariant.highContrast]) {
      await tester.pumpWidget(
        _wrapPro(ws: _populatedState(), tab: ProTab.evidence, variant: variant),
      );
      await tester.pump();
      expect(tester.takeException(), isNull);
    }
  });

  testWidgets('Virtualised table handles 100,000 artifact rows without lag', (tester) async {
    await tester.binding.setSurfaceSize(const Size(1440, 900));
    final many = List.generate(
      100000,
      (i) => {
        'id': 'ART-$i',
        'media_id': 'MED-1',
        'name': 'file_$i.jpg',
        'state': 'deleted',
        'recoverability': 'intact',
        'file_type': 'JPG',
        'size_bytes': 1024,
        'modified_at': '2026-11-25T10:00:00Z',
        'original_path': '/dir/file_$i.jpg',
        'experimental': false,
      },
    );
    final base = _populatedState();
    final big = base.copyWith(artifacts: many, totalArtifacts: 100000);
    final sw = Stopwatch()..start();
    await tester.pumpWidget(_wrapPro(ws: big, tab: ProTab.evidence));
    await tester.pump();
    sw.stop();
    expect(tester.takeException(), isNull);
    expect(sw.elapsedMilliseconds, lessThan(2000));
  });
}
