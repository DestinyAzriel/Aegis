// Professional Mode golden screenshot capture test.
// Renders all 6 Professional Mode screens + Dark, Light, High-Contrast, 150%
// text scale, and Audit Tamper Alert states into docs/screenshots/.
import 'dart:io';
import 'dart:ui' as ui;

import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter/material.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import 'package:flutter_test/flutter_test.dart';

import 'package:aegis_forensic_desktop/providers/pro_workspace_provider.dart';
import 'package:aegis_forensic_desktop/services/api_service.dart';
import 'package:aegis_forensic_desktop/services/openapi_client.g.dart';
import 'package:aegis_forensic_desktop/widgets/pro_shell.dart';

class _GoldenStubProNotifier extends ProWorkspaceNotifier {
  _GoldenStubProNotifier(ProWorkspaceState initial)
      : super(AegisOpenApiClient(ForensicApiService().client)) {
    state = initial;
  }

  @override
  Future<void> loadCases({bool includeArchived = false}) async {}

  @override
  Future<void> loadTimeline(
    String caseId, {
    String? eventType,
    String? search,
  }) async {}
}

ProWorkspaceState _goldenState({String verStatus = 'VERIFIED'}) {
  return ProWorkspaceState(
    cases: const [
      {
        'case_id': 'CASE-SYNTH-001',
        'title': 'Synthetic FAT32 Evidence',
        'examiner': 'Examiner A',
        'organisation': 'Forensic Lab',
        'sources': [
          {'media_id': 'MED-1', 'label': 'Synth Disk 1', 'size_bytes': 1048576},
        ],
      },
    ],
    activeCase: const {
      'case_id': 'CASE-SYNTH-001',
      'title': 'Synthetic FAT32 Evidence',
      'examiner': 'Examiner A',
      'organisation': 'Forensic Lab',
      'sources': [
        {'media_id': 'MED-1', 'label': 'Synth Disk 1', 'size_bytes': 1048576},
      ],
      'scan_state': {
        'status': 'completed',
        'progress_percent': 100.0,
        'throughput_mb_s': 142.8,
        'elapsed_s': 4.2,
        'eta_s': 0.0,
        'sectors_scanned': 2048,
        'artifacts_found': 2,
        'read_error_count': 0,
        'stages': [
          {'name': 'Partition table', 'state': 'done', 'percent': 100},
          {'name': 'Filesystem walk', 'state': 'done', 'percent': 100},
          {'name': 'Signature carving', 'state': 'done', 'percent': 100},
          {'name': 'Validation and hashing', 'state': 'done', 'percent': 100},
          {'name': 'Manifest and signing', 'state': 'done', 'percent': 100},
        ],
      },
    },
    treeNodes: const [
      {
        'id': 'VOL-1',
        'parent_id': null,
        'name': 'Synth Disk 1 (2048 sectors)',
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
    inspectorData: const {
      'artifact': {
        'id': 'ART-1',
        'media_id': 'MED-1',
        'name': 'photo.jpg',
        'recoverability': 'intact',
        'size_bytes': 4096,
      },
      'metadata': {
        'created_si': '2026-11-25T09:00:00Z',
        'modified_si': '2026-11-25T10:00:00Z',
      },
      'provenance': {
        'source_offset': 4096,
        'overwritten_percent': 0.0,
        'is_experimental': false,
        'data_runs': [
          {'offset': 4096, 'length': 4096, 'is_sparse': false},
        ],
      },
      'classifier_hint': {
        'label': 'Possible type (hint)',
        'predicted_type': 'JPEG',
        'is_reliable': true,
      },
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
        {
          'start_lba': 0,
          'end_lba': 128,
          'scanned': 128,
          'unscanned': 0,
          'artifact_density': 1,
          'read_errors': 0,
          'partition_boundaries': 1,
        },
        {
          'start_lba': 128,
          'end_lba': 256,
          'scanned': 128,
          'unscanned': 0,
          'artifact_density': 0,
          'read_errors': 0,
          'partition_boundaries': 0,
        },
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
      'discrepancies':
          verStatus == 'TAMPERED' ? const ['SHA-256 mismatch on ART-1'] : const [],
      'verify_command': r'python aegis_verify.py D:\Cases\CASE-SYNTH-001',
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
      {'id': 'artifact_inventory', 'label': 'Artifact inventory by type'},
    ],
  );
}

void main() {
  TestWidgetsFlutterBinding.ensureInitialized();

  final screenshotsDir = Directory('../docs/screenshots');
  if (!screenshotsDir.existsSync()) {
    screenshotsDir.createSync(recursive: true);
  }

  Future<void> capturePro({
    required WidgetTester tester,
    required ProWorkspaceState ws,
    required ProTab tab,
    required String filename,
    AegisThemeVariant variant = AegisThemeVariant.dark,
    double textScale = 1.0,
  }) async {
    const size = Size(1440, 900);
    await tester.binding.setSurfaceSize(size);
    addTearDown(() => tester.binding.setSurfaceSize(null));

    final boundaryKey = GlobalKey();
    await tester.pumpWidget(
      ProviderScope(
        overrides: [
          proWorkspaceProvider.overrideWith((_) => _GoldenStubProNotifier(ws)),
          proTabProvider.overrideWith((_) => tab),
          proRoleProvider.overrideWith((_) => ProRole.examiner),
          proThemeVariantProvider.overrideWith((_) => variant),
        ],
        child: RepaintBoundary(
          key: boundaryKey,
          child: MaterialApp(
            debugShowCheckedModeBanner: false,
            theme: ForensicTheme.buildTheme(variant, density: AegisDensity.compact),
            home: MediaQuery(
              data: MediaQueryData(
                size: size,
                textScaler: TextScaler.linear(textScale),
              ),
              child: const ProShell(),
            ),
          ),
        ),
      ),
    );
    await tester.pump(const Duration(milliseconds: 120));

    final boundary =
        boundaryKey.currentContext!.findRenderObject() as RenderRepaintBoundary;
    await tester.runAsync(() async {
      final image = await boundary.toImage(pixelRatio: 1.0);
      final byteData = await image.toByteData(format: ui.ImageByteFormat.png);
      final pngBytes = byteData!.buffer.asUint8List();
      final file = File('${screenshotsDir.path}/$filename.png');
      file.writeAsBytesSync(pngBytes);
      expect(file.existsSync(), isTrue);
    });
  }

  group('Professional Mode Golden Screenshots (1440x900)', () {
    testWidgets('Cases view - Dark 100%', (tester) async {
      await capturePro(
        tester: tester,
        ws: _goldenState(),
        tab: ProTab.cases,
        filename: 'pro_01_cases_dark_100',
      );
    });

    testWidgets('Evidence view - Dark 100%', (tester) async {
      await capturePro(
        tester: tester,
        ws: _goldenState(),
        tab: ProTab.evidence,
        filename: 'pro_02_evidence_dark_100',
      );
    });

    testWidgets('Evidence view - Light 100%', (tester) async {
      await capturePro(
        tester: tester,
        ws: _goldenState(),
        tab: ProTab.evidence,
        variant: AegisThemeVariant.light,
        filename: 'pro_03_evidence_light_100',
      );
    });

    testWidgets('Evidence view - High Contrast 100%', (tester) async {
      await capturePro(
        tester: tester,
        ws: _goldenState(),
        tab: ProTab.evidence,
        variant: AegisThemeVariant.highContrast,
        filename: 'pro_04_evidence_high_contrast_100',
      );
    });

    testWidgets('Evidence view - Dark 150% text scale', (tester) async {
      await capturePro(
        tester: tester,
        ws: _goldenState(),
        tab: ProTab.evidence,
        textScale: 1.5,
        filename: 'pro_05_evidence_dark_150',
      );
    });

    testWidgets('Live scan view - Dark 100%', (tester) async {
      await capturePro(
        tester: tester,
        ws: _goldenState(),
        tab: ProTab.liveScan,
        filename: 'pro_06_live_scan_dark_100',
      );
    });

    testWidgets('Timeline view - Dark 100%', (tester) async {
      await capturePro(
        tester: tester,
        ws: _goldenState(),
        tab: ProTab.timeline,
        filename: 'pro_07_timeline_dark_100',
      );
    });

    testWidgets('Audit verified view - Dark 100%', (tester) async {
      await capturePro(
        tester: tester,
        ws: _goldenState(verStatus: 'VERIFIED'),
        tab: ProTab.audit,
        filename: 'pro_08_audit_verified_dark_100',
      );
    });

    testWidgets('Audit tampered alert view - Dark 100%', (tester) async {
      await capturePro(
        tester: tester,
        ws: _goldenState(verStatus: 'TAMPERED'),
        tab: ProTab.audit,
        filename: 'pro_09_audit_tampered_dark_100',
      );
    });

    testWidgets('Reports view - Dark 100%', (tester) async {
      await capturePro(
        tester: tester,
        ws: _goldenState(),
        tab: ProTab.reports,
        filename: 'pro_10_reports_dark_100',
      );
    });
  });
}
