import 'dart:async';
import 'package:aegis_ui/aegis_ui.dart';
import 'package:flutter_riverpod/flutter_riverpod.dart';
import '../models/aegis_failure.dart';
import '../services/openapi_client.g.dart';
import 'forensic_providers.dart';

/// Professional Mode navigation tabs (plus Case Home).
enum ProTab { cases, evidence, liveScan, timeline, audit, reports }

/// Active user role in Professional Mode (`auditor` is read-only).
enum ProRole { examiner, auditor, admin }

/// Active theme variant for Professional Mode (defaults to dark).
final proThemeVariantProvider =
    StateProvider<AegisThemeVariant>((ref) => AegisThemeVariant.dark);

/// Active tab in Professional Mode (defaults to Evidence workspace).
final proTabProvider = StateProvider<ProTab>((ref) => ProTab.evidence);

/// Current role (examiner by default; auditor enforces read-only UI).
final proRoleProvider = StateProvider<ProRole>((ref) => ProRole.examiner);

/// Typed OpenAPI client backed by the authenticated ForensicApiService Dio.
final openApiClientProvider = Provider<AegisOpenApiClient>((ref) {
  final api = ref.watch(apiServiceProvider);
  return AegisOpenApiClient(api.client);
});

/// Immutable state snapshot for the Professional Mode forensic workspace.
class ProWorkspaceState {
  final bool isLoading;
  final bool isDisconnected;
  final AegisFailure? error;
  final List<Map<String, dynamic>> cases;
  final Map<String, dynamic>? activeCase;
  final List<Map<String, dynamic>> treeNodes;
  final List<Map<String, dynamic>> artifacts;
  final Map<String, Map<String, int>> facets;
  final int totalArtifacts;
  final Set<String> selectedArtifactIds;
  final String? focusedArtifactId;
  final Map<String, dynamic>? inspectorData;
  final Map<String, dynamic>? hexData;
  final List<Map<String, dynamic>> searchHits;
  final List<Map<String, dynamic>> stringsList;
  final Map<String, dynamic>? sectorMap;
  final List<Map<String, dynamic>> timelineEvents;
  final List<Map<String, dynamic>> auditEntries;
  final Map<String, dynamic>? verificationResult;
  final List<Map<String, dynamic>> reportTemplates;
  final List<Map<String, dynamic>> reportSections;
  final String reportPreviewHtml;
  final String? statusMessage;

  const ProWorkspaceState({
    this.isLoading = false,
    this.isDisconnected = false,
    this.error,
    this.cases = const [],
    this.activeCase,
    this.treeNodes = const [],
    this.artifacts = const [],
    this.facets = const {},
    this.totalArtifacts = 0,
    this.selectedArtifactIds = const {},
    this.focusedArtifactId,
    this.inspectorData,
    this.hexData,
    this.searchHits = const [],
    this.stringsList = const [],
    this.sectorMap,
    this.timelineEvents = const [],
    this.auditEntries = const [],
    this.verificationResult,
    this.reportTemplates = const [],
    this.reportSections = const [],
    this.reportPreviewHtml = '',
    this.statusMessage,
  });

  String? get activeCaseId => activeCase?['case_id'] as String?;

  String? get primaryMediaId {
    final sources = activeCase?['sources'] as List<dynamic>?;
    if (sources == null || sources.isEmpty) return null;
    return (sources.first as Map<String, dynamic>)['media_id'] as String?;
  }

  ProWorkspaceState copyWith({
    bool? isLoading,
    bool? isDisconnected,
    AegisFailure? error,
    bool clearError = false,
    List<Map<String, dynamic>>? cases,
    Map<String, dynamic>? activeCase,
    bool clearActiveCase = false,
    List<Map<String, dynamic>>? treeNodes,
    List<Map<String, dynamic>>? artifacts,
    Map<String, Map<String, int>>? facets,
    int? totalArtifacts,
    Set<String>? selectedArtifactIds,
    String? focusedArtifactId,
    Map<String, dynamic>? inspectorData,
    Map<String, dynamic>? hexData,
    List<Map<String, dynamic>>? searchHits,
    List<Map<String, dynamic>>? stringsList,
    Map<String, dynamic>? sectorMap,
    List<Map<String, dynamic>>? timelineEvents,
    List<Map<String, dynamic>>? auditEntries,
    Map<String, dynamic>? verificationResult,
    List<Map<String, dynamic>>? reportTemplates,
    List<Map<String, dynamic>>? reportSections,
    String? reportPreviewHtml,
    String? statusMessage,
  }) {
    return ProWorkspaceState(
      isLoading: isLoading ?? this.isLoading,
      isDisconnected: isDisconnected ?? this.isDisconnected,
      error: clearError ? null : (error ?? this.error),
      cases: cases ?? this.cases,
      activeCase: clearActiveCase ? null : (activeCase ?? this.activeCase),
      treeNodes: treeNodes ?? this.treeNodes,
      artifacts: artifacts ?? this.artifacts,
      facets: facets ?? this.facets,
      totalArtifacts: totalArtifacts ?? this.totalArtifacts,
      selectedArtifactIds: selectedArtifactIds ?? this.selectedArtifactIds,
      focusedArtifactId: focusedArtifactId ?? this.focusedArtifactId,
      inspectorData: inspectorData ?? this.inspectorData,
      hexData: hexData ?? this.hexData,
      searchHits: searchHits ?? this.searchHits,
      stringsList: stringsList ?? this.stringsList,
      sectorMap: sectorMap ?? this.sectorMap,
      timelineEvents: timelineEvents ?? this.timelineEvents,
      auditEntries: auditEntries ?? this.auditEntries,
      verificationResult: verificationResult ?? this.verificationResult,
      reportTemplates: reportTemplates ?? this.reportTemplates,
      reportSections: reportSections ?? this.reportSections,
      reportPreviewHtml: reportPreviewHtml ?? this.reportPreviewHtml,
      statusMessage: statusMessage ?? this.statusMessage,
    );
  }
}

class ProWorkspaceNotifier extends StateNotifier<ProWorkspaceState> {
  final AegisOpenApiClient _client;
  Timer? _scanPollTimer;

  ProWorkspaceNotifier(this._client) : super(const ProWorkspaceState());

  @override
  void dispose() {
    _scanPollTimer?.cancel();
    super.dispose();
  }

  void _stopScanPolling() {
    _scanPollTimer?.cancel();
    _scanPollTimer = null;
  }

  void _ensureScanPolling(String caseId) {
    if (_scanPollTimer != null) return;
    _scanPollTimer = Timer.periodic(const Duration(milliseconds: 750), (_) async {
      try {
        final resp = await _client.getProCaseApiProCasesCaseIdGet(caseId: caseId);
        final c = resp.data as Map<String, dynamic>;
        final scanState = (c['scan_state'] as Map<String, dynamic>? ?? const {});
        final status = scanState['status'] as String? ?? 'idle';
        state = state.copyWith(activeCase: c, isDisconnected: false);
        final mid = state.primaryMediaId;
        if (mid != null) {
          await loadSectorMap(caseId, mid);
        }
        if (status != 'running' && status != 'paused') {
          _stopScanPolling();
          await openCase(caseId);
        }
      } catch (_) {}
    });
  }

  Future<void> loadCases({bool includeArchived = false}) async {
    state = state.copyWith(isLoading: true, clearError: true);
    try {
      final resp = await _client.listProCasesApiProCasesGet(
        queryParameters: {'include_archived': includeArchived},
      );
      final data = resp.data as Map<String, dynamic>;
      final list = (data['cases'] as List<dynamic>? ?? [])
          .cast<Map<String, dynamic>>();
      state = state.copyWith(
        isLoading: false,
        isDisconnected: false,
        cases: list,
      );
    } catch (e) {
      final failure = AegisFailure.fromError(e);
      state = state.copyWith(
        isLoading: false,
        isDisconnected: failure is NetworkFailure || failure is TimeoutFailure,
        error: failure,
      );
    }
  }

  Future<void> createCase({
    required String title,
    required String examiner,
    String organisation = '',
    String notes = '',
  }) async {
    state = state.copyWith(isLoading: true, clearError: true);
    try {
      final resp = await _client.createProCaseApiProCasesPost(
        body: {
          'title': title,
          'examiner': examiner,
          'organisation': organisation,
          'notes': notes,
        },
      );
      final created = resp.data as Map<String, dynamic>;
      await loadCases();
      await openCase(created['case_id'] as String);
    } catch (e) {
      state = state.copyWith(
        isLoading: false,
        error: AegisFailure.fromError(e),
      );
    }
  }

  Future<void> openCase(String caseId) async {
    state = state.copyWith(isLoading: true, clearError: true);
    try {
      final resp = await _client.getProCaseApiProCasesCaseIdGet(caseId: caseId);
      final c = resp.data as Map<String, dynamic>;
      state = state.copyWith(
        isLoading: false,
        isDisconnected: false,
        activeCase: c,
        selectedArtifactIds: {},
      );
      await Future.wait([
        loadTree(caseId),
        queryArtifacts(caseId),
        loadAudit(caseId),
        loadReportTemplates(caseId),
      ]);
      final mid = state.primaryMediaId;
      if (mid != null) {
        await loadSectorMap(caseId, mid);
        await readHex(caseId, mid, offset: 0, length: 512);
      }
    } catch (e) {
      final failure = AegisFailure.fromError(e);
      state = state.copyWith(
        isLoading: false,
        isDisconnected: failure is NetworkFailure || failure is TimeoutFailure,
        error: failure,
      );
    }
  }

  Future<void> attachSource(
    String caseId, {
    required String sourcePath,
    String? label,
    String? acquisitionHash,
  }) async {
    state = state.copyWith(isLoading: true, clearError: true);
    try {
      await _client.attachCaseSourceApiProCasesCaseIdSourcesPost(
        caseId: caseId,
        body: {
          'source_path': sourcePath,
          if (label != null && label.isNotEmpty) 'label': label,
          if (acquisitionHash != null && acquisitionHash.isNotEmpty)
            'acquisition_hash': acquisitionHash,
        },
      );
      await openCase(caseId);
    } catch (e) {
      state = state.copyWith(
        isLoading: false,
        error: AegisFailure.fromError(e),
      );
    }
  }

  Future<void> startScan(String caseId) async {
    state = state.copyWith(isLoading: true, clearError: true);
    try {
      final resp = await _client.startCaseScanApiProCasesCaseIdScanStartPost(
        caseId: caseId,
        body: {'include_carving': true, 'include_filesystem': true},
      );
      final scanState = resp.data as Map<String, dynamic>?;
      final status = scanState?['status'] as String? ?? 'running';
      if (state.activeCase != null && scanState != null) {
        final updatedCase = Map<String, dynamic>.from(state.activeCase!);
        updatedCase['scan_state'] = scanState;
        state = state.copyWith(isLoading: false, activeCase: updatedCase);
      } else {
        state = state.copyWith(isLoading: false);
      }
      if (status == 'running' || status == 'paused') {
        _ensureScanPolling(caseId);
      } else {
        await openCase(caseId);
      }
    } catch (e) {
      state = state.copyWith(
        isLoading: false,
        error: AegisFailure.fromError(e),
      );
    }
  }

  Future<void> controlScan(String caseId, String action) async {
    try {
      final resp = await _client.controlCaseScanApiProCasesCaseIdScanActionPost(
        caseId: caseId,
        action: action,
      );
      final scanState = resp.data as Map<String, dynamic>?;
      if (state.activeCase != null && scanState != null) {
        final updatedCase = Map<String, dynamic>.from(state.activeCase!);
        updatedCase['scan_state'] = scanState;
        state = state.copyWith(activeCase: updatedCase);
      }
      if (action == 'resume') {
        _ensureScanPolling(caseId);
      } else if (action == 'stop') {
        _stopScanPolling();
        await openCase(caseId);
      }
    } catch (e) {
      state = state.copyWith(error: AegisFailure.fromError(e));
    }
  }

  Future<void> loadTree(String caseId, {String? parentId, String stateFilter = 'all'}) async {
    try {
      final resp = await _client.getEvidenceTreeApiProCasesCaseIdTreeGet(
        caseId: caseId,
        queryParameters: {
          if (parentId != null) 'parent_id': parentId,
          'state': stateFilter,
        },
      );
      final list = ((resp.data as Map<String, dynamic>)['nodes'] as List<dynamic>? ?? [])
          .cast<Map<String, dynamic>>();
      state = state.copyWith(treeNodes: list);
    } catch (e) {
      state = state.copyWith(error: AegisFailure.fromError(e));
    }
  }

  Future<void> queryArtifacts(
    String caseId, {
    String? stateFilter,
    String? recoverability,
    String? fileType,
    String? search,
    String sortBy = 'name',
    String sortDir = 'asc',
  }) async {
    try {
      final resp = await _client.queryCaseArtifactsApiProCasesCaseIdArtifactsGet(
        caseId: caseId,
        queryParameters: {
          if (stateFilter != null) 'state': stateFilter,
          if (recoverability != null) 'recoverability': recoverability,
          if (fileType != null) 'file_type': fileType,
          if (search != null && search.isNotEmpty) 'search': search,
          'sort_by': sortBy,
          'sort_dir': sortDir,
          'limit': 200,
        },
      );
      final data = resp.data as Map<String, dynamic>;
      final items = (data['items'] as List<dynamic>? ?? [])
          .cast<Map<String, dynamic>>();
      final rawFacets = (data['facets'] as Map<String, dynamic>? ?? {});
      final parsedFacets = <String, Map<String, int>>{};
      for (final entry in rawFacets.entries) {
        final inner = (entry.value as Map<String, dynamic>? ?? {});
        parsedFacets[entry.key] = inner.map((k, v) => MapEntry(k, (v as num).toInt()));
      }
      state = state.copyWith(
        artifacts: items,
        totalArtifacts: (data['total_count'] as num?)?.toInt() ?? items.length,
        facets: parsedFacets,
      );
    } catch (e) {
      state = state.copyWith(error: AegisFailure.fromError(e));
    }
  }

  void toggleArtifactSelection(String id, {bool multi = true}) {
    final next = Set<String>.from(state.selectedArtifactIds);
    if (!multi) {
      next
        ..clear()
        ..add(id);
    } else if (next.contains(id)) {
      next.remove(id);
    } else {
      next.add(id);
    }
    state = state.copyWith(selectedArtifactIds: next, focusedArtifactId: id);
  }

  Future<void> inspectArtifact(String caseId, String artifactId) async {
    state = state.copyWith(focusedArtifactId: artifactId);
    try {
      final resp = await _client
          .getArtifactInspectorApiProCasesCaseIdArtifactsArtifactIdInspectorGet(
        caseId: caseId,
        artifactId: artifactId,
      );
      final data = resp.data as Map<String, dynamic>;
      state = state.copyWith(inspectorData: data);
      final art = data['artifact'] as Map<String, dynamic>?;
      final mid = art?['media_id'] as String?;
      final offset = (art?['source_offset'] as num?)?.toInt() ?? 0;
      if (mid != null) {
        await readHex(caseId, mid, offset: offset, length: 512);
      }
    } catch (e) {
      state = state.copyWith(error: AegisFailure.fromError(e));
    }
  }

  Future<void> readHex(
    String caseId,
    String mediaId, {
    int offset = 0,
    int length = 512,
  }) async {
    try {
      final resp = await _client.readMediaHexApiProCasesCaseIdMediaMediaIdHexGet(
        caseId: caseId,
        mediaId: mediaId,
        queryParameters: {'offset': offset, 'length': length},
      );
      state = state.copyWith(hexData: resp.data as Map<String, dynamic>);
    } catch (e) {
      state = state.copyWith(error: AegisFailure.fromError(e));
    }
  }

  Future<void> searchHex(
    String caseId,
    String mediaId, {
    required String query,
    String encoding = 'ascii',
  }) async {
    try {
      final resp = await _client.searchMediaBytesApiProCasesCaseIdMediaMediaIdSearchGet(
        caseId: caseId,
        mediaId: mediaId,
        queryParameters: {'query': query, 'encoding': encoding},
      );
      final hits = ((resp.data as Map<String, dynamic>)['hits'] as List<dynamic>? ?? [])
          .cast<Map<String, dynamic>>();
      state = state.copyWith(searchHits: hits);
    } catch (e) {
      state = state.copyWith(error: AegisFailure.fromError(e));
    }
  }

  Future<void> loadStrings(String caseId, String mediaId, {int offset = 0}) async {
    try {
      final resp = await _client.extractMediaStringsApiProCasesCaseIdMediaMediaIdStringsGet(
        caseId: caseId,
        mediaId: mediaId,
        queryParameters: {'offset': offset, 'length': 65536},
      );
      final strs = ((resp.data as Map<String, dynamic>)['strings'] as List<dynamic>? ?? [])
          .cast<Map<String, dynamic>>();
      state = state.copyWith(stringsList: strs);
    } catch (e) {
      state = state.copyWith(error: AegisFailure.fromError(e));
    }
  }

  Future<void> loadSectorMap(String caseId, String mediaId, {int zoom = 0}) async {
    try {
      final resp = await _client.getSectormapLodApiProCasesCaseIdMediaMediaIdSectormapGet(
        caseId: caseId,
        mediaId: mediaId,
        queryParameters: {'zoom': zoom, 'tile_count': 128},
      );
      state = state.copyWith(sectorMap: resp.data as Map<String, dynamic>);
    } catch (e) {
      state = state.copyWith(error: AegisFailure.fromError(e));
    }
  }

  Future<void> loadTimeline(String caseId, {String? eventType, String? search}) async {
    try {
      final resp = await _client.getCaseTimelineApiProCasesCaseIdTreeTimelineGet(
        caseId: caseId,
        queryParameters: {
          if (eventType != null) 'event_type': eventType,
          if (search != null && search.isNotEmpty) 'search': search,
        },
      );
      final evs = ((resp.data as Map<String, dynamic>)['events'] as List<dynamic>? ?? [])
          .cast<Map<String, dynamic>>();
      state = state.copyWith(timelineEvents: evs);
    } catch (e) {
      state = state.copyWith(error: AegisFailure.fromError(e));
    }
  }

  Future<void> loadAudit(String caseId, {String? action, String? operatorName}) async {
    try {
      final resp = await _client.getCaseAuditApiProCasesCaseIdAuditGet(
        caseId: caseId,
        queryParameters: {
          if (action != null && action.isNotEmpty) 'action': action,
          if (operatorName != null && operatorName.isNotEmpty) 'operator': operatorName,
        },
      );
      final entries = ((resp.data as Map<String, dynamic>)['entries'] as List<dynamic>? ?? [])
          .cast<Map<String, dynamic>>();
      state = state.copyWith(auditEntries: entries);
    } catch (e) {
      state = state.copyWith(error: AegisFailure.fromError(e));
    }
  }

  Future<void> verifyAudit(String caseId) async {
    try {
      final resp = await _client.verifyCaseIntegrityApiProCasesCaseIdAuditVerifyPost(
        caseId: caseId,
      );
      state = state.copyWith(verificationResult: resp.data as Map<String, dynamic>);
    } catch (e) {
      state = state.copyWith(error: AegisFailure.fromError(e));
    }
  }

  Future<void> exportVerifierBundle(String caseId) async {
    try {
      final resp = await _client.exportVerifierBundleApiProCasesCaseIdAuditVerifierBundlePost(
        caseId: caseId,
      );
      final dir = (resp.data as Map<String, dynamic>)['bundle_dir'];
      state = state.copyWith(statusMessage: 'Verifier bundle exported to $dir');
    } catch (e) {
      state = state.copyWith(error: AegisFailure.fromError(e));
    }
  }

  Future<void> bulkAction(
    String caseId, {
    required String action,
    String? destinationDir,
    String? tag,
  }) async {
    if (state.selectedArtifactIds.isEmpty) return;
    try {
      await _client.bulkArtifactActionApiProCasesCaseIdArtifactsBulkPost(
        caseId: caseId,
        body: {
          'artifact_ids': state.selectedArtifactIds.toList(),
          'action': action,
          if (destinationDir != null) 'destination_dir': destinationDir,
          if (tag != null) 'tag': tag,
        },
      );
      state = state.copyWith(statusMessage: 'Bulk action "$action" completed.');
      await queryArtifacts(caseId);
      await loadAudit(caseId);
    } catch (e) {
      state = state.copyWith(error: AegisFailure.fromError(e));
    }
  }

  Future<void> loadReportTemplates(String caseId) async {
    try {
      final resp = await _client.listReportTemplatesApiProCasesCaseIdReportsTemplatesGet(
        caseId: caseId,
      );
      final data = resp.data as Map<String, dynamic>;
      state = state.copyWith(
        reportTemplates: (data['templates'] as List<dynamic>? ?? [])
            .cast<Map<String, dynamic>>(),
        reportSections: (data['sections'] as List<dynamic>? ?? [])
            .cast<Map<String, dynamic>>(),
      );
    } catch (e) {
      state = state.copyWith(error: AegisFailure.fromError(e));
    }
  }

  Future<void> previewReport(
    String caseId, {
    required String templateId,
    required List<String> sections,
    String? examiner,
    String? organisation,
  }) async {
    try {
      final resp = await _client.previewCaseReportApiProCasesCaseIdReportsPreviewPost(
        caseId: caseId,
        body: {
          'template_id': templateId,
          'sections': sections,
          if (examiner != null && examiner.isNotEmpty) 'examiner': examiner,
          if (organisation != null && organisation.isNotEmpty) 'organisation': organisation,
        },
      );
      state = state.copyWith(
        reportPreviewHtml: (resp.data as Map<String, dynamic>)['html'] as String? ?? '',
      );
    } catch (e) {
      state = state.copyWith(error: AegisFailure.fromError(e));
    }
  }

  Future<void> generateReport(
    String caseId, {
    required String templateId,
    required List<String> sections,
    required String format,
    String? examiner,
    String? organisation,
    String? destinationDir,
  }) async {
    try {
      final resp = await _client.generateCaseReportApiProCasesCaseIdReportsGeneratePost(
        caseId: caseId,
        body: {
          'template_id': templateId,
          'sections': sections,
          'format': format,
          if (examiner != null && examiner.isNotEmpty) 'examiner': examiner,
          if (organisation != null && organisation.isNotEmpty) 'organisation': organisation,
          if (destinationDir != null && destinationDir.isNotEmpty)
            'destination_dir': destinationDir,
        },
      );
      final path = (resp.data as Map<String, dynamic>)['report_path'];
      state = state.copyWith(statusMessage: 'Report generated: $path');
      await loadAudit(caseId);
    } catch (e) {
      state = state.copyWith(error: AegisFailure.fromError(e));
    }
  }
}

final proWorkspaceProvider =
    StateNotifierProvider<ProWorkspaceNotifier, ProWorkspaceState>((ref) {
  final client = ref.watch(openApiClientProvider);
  return ProWorkspaceNotifier(client);
});
