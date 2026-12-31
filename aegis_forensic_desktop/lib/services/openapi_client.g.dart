// GENERATED CODE - DO NOT MODIFY BY HAND.
// Generated from api/openapi.json by scripts/generate_openapi_client.py

import 'package:dio/dio.dart';
import '../models/aegis_failure.dart';

/// OpenAPI contract metadata used by both runtime client and contract tests.
class AegisOpenApiMeta {
  AegisOpenApiMeta._();

  static const String specVersion = '2.1.0';

  /// Map of every API path in api/openapi.json to its HTTP methods.
  static const Map<String, List<String>> endpoints = {
    '/api/artifacts': ['GET'],
    '/api/artifacts/{artifact_id}/preview': ['GET'],
    '/api/artifacts/{artifact_id}/repair': ['POST'],
    '/api/artifacts/{artifact_id}/repairs': ['GET'],
    '/api/artifacts/{artifact_id}/restore': ['POST'],
    '/api/artifacts/{artifact_id}/verify': ['GET'],
    '/api/audit': ['GET'],
    '/api/audit/note': ['POST'],
    '/api/audit/verify': ['GET'],
    '/api/auth/revoke': ['POST'],
    '/api/auth/token': ['POST'],
    '/api/cases': ['GET', 'POST'],
    '/api/cases/{case_id}': ['GET', 'PATCH'],
    '/api/cases/{case_id}/report': ['POST'],
    '/api/cases/{case_id}/restore-all': ['POST'],
    '/api/debug/artifact-inspect/{artifact_id}': ['GET'],
    '/api/debug/scan-test': ['POST'],
    '/api/device/{device_id}/read': ['GET'],
    '/api/device/{device_id}/sector_map': ['GET'],
    '/api/devices': ['GET'],
    '/api/devices/refresh': ['POST'],
    '/api/forensics/cluster': ['POST'],
    '/api/forensics/generate-report': ['POST'],
    '/api/health': ['GET'],
    '/api/images': ['GET'],
    '/api/intel/global-threats': ['GET'],
    '/api/jobs': ['GET', 'POST'],
    '/api/jobs/{job_id}': ['GET'],
    '/api/jobs/{job_id}/cancel': ['POST'],
    '/api/jobs/{job_id}/pause': ['POST'],
    '/api/jobs/{job_id}/resume': ['POST'],
    '/api/locations': ['GET'],
    '/api/locations/custom': ['POST'],
    '/api/locations/{location_id}/health': ['POST'],
    '/api/lockdown/nonce': ['POST'],
    '/api/lockdown/release': ['POST'],
    '/api/pro/cases': ['GET', 'POST'],
    '/api/pro/cases/{case_id}': ['GET', 'PATCH'],
    '/api/pro/cases/{case_id}/artifacts': ['GET'],
    '/api/pro/cases/{case_id}/artifacts/bulk': ['POST'],
    '/api/pro/cases/{case_id}/artifacts/saved-filters': ['GET', 'POST'],
    '/api/pro/cases/{case_id}/artifacts/{artifact_id}/inspector': ['GET'],
    '/api/pro/cases/{case_id}/artifacts/{artifact_id}/preview': ['GET'],
    '/api/pro/cases/{case_id}/audit': ['GET'],
    '/api/pro/cases/{case_id}/audit/export': ['GET'],
    '/api/pro/cases/{case_id}/audit/verifier-bundle': ['POST'],
    '/api/pro/cases/{case_id}/audit/verify': ['POST'],
    '/api/pro/cases/{case_id}/media/{media_id}/hex': ['GET'],
    '/api/pro/cases/{case_id}/media/{media_id}/search': ['GET'],
    '/api/pro/cases/{case_id}/media/{media_id}/sectormap': ['GET'],
    '/api/pro/cases/{case_id}/media/{media_id}/strings': ['GET'],
    '/api/pro/cases/{case_id}/reports/generate': ['POST'],
    '/api/pro/cases/{case_id}/reports/preview': ['POST'],
    '/api/pro/cases/{case_id}/reports/templates': ['GET'],
    '/api/pro/cases/{case_id}/scan/start': ['POST'],
    '/api/pro/cases/{case_id}/scan/{action}': ['POST'],
    '/api/pro/cases/{case_id}/sources': ['POST'],
    '/api/pro/cases/{case_id}/tree': ['GET'],
    '/api/pro/cases/{case_id}/tree/timeline': ['GET'],
    '/api/recoveries': ['GET', 'POST'],
    '/api/recoveries/{recovery_id}': ['GET'],
    '/api/recoveries/{recovery_id}/cancel': ['POST'],
    '/api/recoveries/{recovery_id}/destination/validate': ['POST'],
    '/api/recoveries/{recovery_id}/items': ['GET'],
    '/api/recoveries/{recovery_id}/items/{item_id}/preview': ['GET'],
    '/api/recoveries/{recovery_id}/items/{item_id}/thumbnail': ['GET'],
    '/api/recoveries/{recovery_id}/pause': ['POST'],
    '/api/recoveries/{recovery_id}/restore': ['POST'],
    '/api/recoveries/{recovery_id}/resume': ['POST'],
    '/api/reports/download': ['GET'],
    '/api/session/{session_id}/fs/children': ['GET'],
    '/api/session/{session_id}/fs/node/{node_id}': ['GET'],
    '/api/session/{session_id}/fs/restore': ['POST'],
    '/api/session/{session_id}/fs/timeline': ['GET'],
    '/api/session/{session_id}/fs/volumes': ['GET'],
    '/api/session/{session_id}/manifest': ['GET'],
    '/api/sessions/{session_id}/fs/children': ['GET'],
    '/api/sessions/{session_id}/fs/node/{node_id}': ['GET'],
    '/api/sessions/{session_id}/fs/restore': ['POST'],
    '/api/sessions/{session_id}/fs/timeline': ['GET'],
    '/api/sessions/{session_id}/fs/volumes': ['GET'],
    '/api/settings': ['GET', 'POST'],
    '/api/settings/verify': ['GET'],
    '/api/system/audit': ['GET'],
    '/api/system/config': ['GET', 'POST'],
    '/api/system/health': ['GET'],
    '/api/system/stats': ['GET'],
    '/artifact/{session_id}/{artifact_id}/content': ['GET'],
    '/artifact/{session_id}/{artifact_id}/preview': ['GET'],
    '/cluster/status': ['GET'],
    '/device/{device_id}/partition_map': ['GET'],
    '/device/{device_id}/read': ['GET'],
    '/devices': ['GET'],
    '/images': ['GET'],
    '/job/{job_id}': ['GET'],
    '/job/{job_id}/cancel': ['POST'],
    '/metrics': ['GET'],
    '/session/{session_id}/manifest': ['GET'],
    '/session/{session_id}/recover': ['POST'],
    '/sessions': ['GET'],
    '/start_scan': ['POST'],
    '/system/lockdown': ['POST'],
    '/system/open_folder': ['POST'],
    '/system/stats': ['GET'],
  };

  /// Map of every schema in api/openapi.json to its declared property keys.
  static const Map<String, List<String>> schemas = {
    'AttachSourceRequest': ['acquisition_hash', 'geometry', 'label', 'serial', 'source_path', 'verification_hash'],
    'AuditNoteRequest': ['actor', 'note', 'session_id'],
    'BulkArtifactActionRequest': ['action', 'artifact_ids', 'bookmarked', 'destination_dir', 'tag'],
    'CreateCaseRequest': ['case_id', 'examiner', 'notes', 'organisation', 'title'],
    'CreateRecoveryRequest': ['categories', 'depth', 'location_id'],
    'CreateRecoveryResponse': ['location_id', 'message', 'recovery_id', 'stage'],
    'CustomLocationRequest': ['folder_path'],
    'HTTPValidationError': ['detail'],
    'HealthVerdict': [],
    'LocationHealthResponse': ['action_recommendation', 'can_proceed', 'location_id', 'message', 'verdict'],
    'LocationInfo': ['display_name', 'expert_device_path', 'filesystem', 'free_bytes', 'health_verdict', 'id', 'is_removable', 'is_ssd', 'is_system', 'size_bytes', 'subtitle', 'type'],
    'LocationType': [],
    'LockdownRequest': ['action', 'admin_pin', 'agent', 'confirmation', 'nonce', 'reason'],
    'RecoverabilityState': [],
    'RecoveryItem': ['category', 'created_date', 'display_name', 'experimental', 'expert_details', 'id', 'is_truncated', 'modified_date', 'original_path', 'overwritten_percent', 'reason', 'recoverability', 'repaired', 'size_bytes', 'validation_score'],
    'RecoveryItemsResponse': ['cursor', 'has_more', 'items', 'total_count'],
    'RecoveryRequest': ['artifact_ids', 'output_dir'],
    'RecoveryStatusResponse': ['bytes_scanned', 'category_counts', 'errors', 'eta_formatted', 'eta_seconds', 'files_found', 'location_id', 'percent', 'recovery_id', 'stage', 'total_bytes'],
    'ReportGenerateRequest': ['destination_dir', 'examiner', 'format', 'organisation', 'sections', 'template_id'],
    'ReportPreviewRequest': ['examiner', 'organisation', 'sections', 'template_id'],
    'RestoreFileResult': ['bytes_written', 'item_id', 'original_name', 'reason', 'restored_path', 'sha256', 'status'],
    'RestoreFsNodeRequest': ['destination_path', 'node_id'],
    'RestoreRequest': ['destination', 'item_ids', 'layout', 'selection_filter'],
    'RestoreResponse': ['damaged_count', 'destination', 'failed_count', 'recovered_count', 'results', 'total_requested'],
    'SavedFilterRequest': ['filters', 'name'],
    'ScanRequest': ['ai_enabled', 'case_id', 'chunk_size', 'end_offset', 'mode', 'out_dir', 'policy', 'source', 'start_offset'],
    'ScanStartRequest': ['include_carving', 'include_filesystem', 'media_id'],
    'TokenIssueRequest': ['actor', 'role', 'session_id', 'ttl_seconds'],
    'TokenRevokeRequest': ['token_id'],
    'UpdateCaseRequest': ['archived', 'examiner', 'notes', 'organisation', 'title'],
    'ValidateDestinationRequest': ['destination_path', 'selected_bytes'],
    'ValidateDestinationResponse': ['free_bytes', 'is_low_space', 'is_safe_different_drive', 'is_system_drive', 'reason', 'valid'],
    'ValidationError': ['ctx', 'input', 'loc', 'msg', 'type'],
  };
}

/// Typed Dio-backed client generated from api/openapi.json with
/// plain-language [AegisFailure] error mapping.
class AegisOpenApiClient {
  final Dio _dio;

  const AegisOpenApiClient(this._dio);

  Future<Response<dynamic>> request(
    String method,
    String path, {
    Map<String, dynamic>? queryParameters,
    Object? data,
    Options? options,
  }) async {
    try {
      return await _dio.request<dynamic>(
        path,
        data: data,
        queryParameters: queryParameters,
        options: (options ?? Options()).copyWith(method: method),
      );
    } catch (e) {
      throw AegisFailure.fromError(e);
    }
  }

  Future<Response<dynamic>> getForensicArtifactsApiArtifactsGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/artifacts', queryParameters: queryParameters);
  Future<Response<dynamic>> getArtifactPreviewApiArtifactsArtifactIdPreviewGet({required String artifactId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/artifacts/$artifactId/preview', queryParameters: queryParameters);
  Future<Response<dynamic>> repairArtifactEndpointApiArtifactsArtifactIdRepairPost({required String artifactId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/artifacts/$artifactId/repair', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> getArtifactRepairsApiArtifactsArtifactIdRepairsGet({required String artifactId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/artifacts/$artifactId/repairs', queryParameters: queryParameters);
  Future<Response<dynamic>> restoreArtifactApiArtifactsArtifactIdRestorePost({required String artifactId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/artifacts/$artifactId/restore', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> verifyArtifactIntegrityApiArtifactsArtifactIdVerifyGet({required String artifactId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/artifacts/$artifactId/verify', queryParameters: queryParameters);
  Future<Response<dynamic>> getAuditApiAuditGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/audit', queryParameters: queryParameters);
  Future<Response<dynamic>> addAuditNoteApiAuditNotePost({Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/audit/note', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> verifyAuditIntegrityApiAuditVerifyGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/audit/verify', queryParameters: queryParameters);
  Future<Response<dynamic>> revokeScopedTokenApiAuthRevokePost({Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/auth/revoke', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> issueScopedTokenApiAuthTokenPost({Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/auth/token', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> listCasesApiCasesGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/cases', queryParameters: queryParameters);
  Future<Response<dynamic>> createCaseApiCasesPost({Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/cases', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> getCaseApiCasesCaseIdGet({required String caseId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/cases/$caseId', queryParameters: queryParameters);
  Future<Response<dynamic>> updateCaseApiCasesCaseIdPatch({required String caseId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('PATCH', '/api/cases/$caseId', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> generateReportEndpointApiCasesCaseIdReportPost({required String caseId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/cases/$caseId/report', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> restoreAllArtifactsApiCasesCaseIdRestoreAllPost({required String caseId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/cases/$caseId/restore-all', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> inspectArtifactApiDebugArtifactInspectArtifactIdGet({required String artifactId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/debug/artifact-inspect/$artifactId', queryParameters: queryParameters);
  Future<Response<dynamic>> debugScanTestApiDebugScanTestPost({Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/debug/scan-test', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> readDeviceApiDeviceDeviceIdReadGet({required String deviceId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/device/$deviceId/read', queryParameters: queryParameters);
  Future<Response<dynamic>> getDeviceSectorMapApiDeviceDeviceIdSectorMapGet({required String deviceId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/device/$deviceId/sector_map', queryParameters: queryParameters);
  Future<Response<dynamic>> getDevicesApiDevicesGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/devices', queryParameters: queryParameters);
  Future<Response<dynamic>> refreshDevicesApiDevicesRefreshPost({Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/devices/refresh', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> getArtifactClustersApiForensicsClusterPost({Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/forensics/cluster', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> generateForensicReportApiForensicsGenerateReportPost({Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/forensics/generate-report', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> healthCheckApiHealthGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/health', queryParameters: queryParameters);
  Future<Response<dynamic>> listDiskImagesApiImagesGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/images', queryParameters: queryParameters);
  Future<Response<dynamic>> getGlobalThreatsApiIntelGlobalThreatsGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/intel/global-threats', queryParameters: queryParameters);
  Future<Response<dynamic>> listJobsApiJobsGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/jobs', queryParameters: queryParameters);
  Future<Response<dynamic>> createJobEndpointApiJobsPost({Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/jobs', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> getJobStatusApiJobsJobIdGet({required String jobId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/jobs/$jobId', queryParameters: queryParameters);
  Future<Response<dynamic>> cancelJobEndpointApiJobsJobIdCancelPost({required String jobId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/jobs/$jobId/cancel', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> pauseJobEndpointApiJobsJobIdPausePost({required String jobId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/jobs/$jobId/pause', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> resumeJobEndpointApiJobsJobIdResumePost({required String jobId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/jobs/$jobId/resume', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> getLocationsApiLocationsGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/locations', queryParameters: queryParameters);
  Future<Response<dynamic>> registerCustomLocationApiLocationsCustomPost({Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/locations/custom', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> checkLocationHealthApiLocationsLocationIdHealthPost({required String locationId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/locations/$locationId/health', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> getLockdownNonceApiLockdownNoncePost({Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/lockdown/nonce', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> releaseLockdownEndpointApiLockdownReleasePost({Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/lockdown/release', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> listProCasesApiProCasesGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/pro/cases', queryParameters: queryParameters);
  Future<Response<dynamic>> createProCaseApiProCasesPost({Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/pro/cases', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> getProCaseApiProCasesCaseIdGet({required String caseId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/pro/cases/$caseId', queryParameters: queryParameters);
  Future<Response<dynamic>> updateProCaseApiProCasesCaseIdPatch({required String caseId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('PATCH', '/api/pro/cases/$caseId', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> queryCaseArtifactsApiProCasesCaseIdArtifactsGet({required String caseId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/pro/cases/$caseId/artifacts', queryParameters: queryParameters);
  Future<Response<dynamic>> bulkArtifactActionApiProCasesCaseIdArtifactsBulkPost({required String caseId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/pro/cases/$caseId/artifacts/bulk', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> listSavedFiltersApiProCasesCaseIdArtifactsSavedFiltersGet({required String caseId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/pro/cases/$caseId/artifacts/saved-filters', queryParameters: queryParameters);
  Future<Response<dynamic>> createSavedFilterApiProCasesCaseIdArtifactsSavedFiltersPost({required String caseId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/pro/cases/$caseId/artifacts/saved-filters', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> getArtifactInspectorApiProCasesCaseIdArtifactsArtifactIdInspectorGet({required String caseId, required String artifactId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/pro/cases/$caseId/artifacts/$artifactId/inspector', queryParameters: queryParameters);
  Future<Response<dynamic>> getArtifactPreviewApiProCasesCaseIdArtifactsArtifactIdPreviewGet({required String caseId, required String artifactId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/pro/cases/$caseId/artifacts/$artifactId/preview', queryParameters: queryParameters);
  Future<Response<dynamic>> getCaseAuditApiProCasesCaseIdAuditGet({required String caseId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/pro/cases/$caseId/audit', queryParameters: queryParameters);
  Future<Response<dynamic>> exportCaseAuditJsonlApiProCasesCaseIdAuditExportGet({required String caseId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/pro/cases/$caseId/audit/export', queryParameters: queryParameters);
  Future<Response<dynamic>> exportVerifierBundleApiProCasesCaseIdAuditVerifierBundlePost({required String caseId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/pro/cases/$caseId/audit/verifier-bundle', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> verifyCaseIntegrityApiProCasesCaseIdAuditVerifyPost({required String caseId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/pro/cases/$caseId/audit/verify', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> readMediaHexApiProCasesCaseIdMediaMediaIdHexGet({required String caseId, required String mediaId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/pro/cases/$caseId/media/$mediaId/hex', queryParameters: queryParameters);
  Future<Response<dynamic>> searchMediaBytesApiProCasesCaseIdMediaMediaIdSearchGet({required String caseId, required String mediaId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/pro/cases/$caseId/media/$mediaId/search', queryParameters: queryParameters);
  Future<Response<dynamic>> getSectormapLodApiProCasesCaseIdMediaMediaIdSectormapGet({required String caseId, required String mediaId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/pro/cases/$caseId/media/$mediaId/sectormap', queryParameters: queryParameters);
  Future<Response<dynamic>> extractMediaStringsApiProCasesCaseIdMediaMediaIdStringsGet({required String caseId, required String mediaId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/pro/cases/$caseId/media/$mediaId/strings', queryParameters: queryParameters);
  Future<Response<dynamic>> generateCaseReportApiProCasesCaseIdReportsGeneratePost({required String caseId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/pro/cases/$caseId/reports/generate', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> previewCaseReportApiProCasesCaseIdReportsPreviewPost({required String caseId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/pro/cases/$caseId/reports/preview', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> listReportTemplatesApiProCasesCaseIdReportsTemplatesGet({required String caseId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/pro/cases/$caseId/reports/templates', queryParameters: queryParameters);
  Future<Response<dynamic>> startCaseScanApiProCasesCaseIdScanStartPost({required String caseId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/pro/cases/$caseId/scan/start', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> controlCaseScanApiProCasesCaseIdScanActionPost({required String caseId, required String action, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/pro/cases/$caseId/scan/$action', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> attachCaseSourceApiProCasesCaseIdSourcesPost({required String caseId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/pro/cases/$caseId/sources', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> getEvidenceTreeApiProCasesCaseIdTreeGet({required String caseId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/pro/cases/$caseId/tree', queryParameters: queryParameters);
  Future<Response<dynamic>> getCaseTimelineApiProCasesCaseIdTreeTimelineGet({required String caseId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/pro/cases/$caseId/tree/timeline', queryParameters: queryParameters);
  Future<Response<dynamic>> listRecoveriesApiRecoveriesGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/recoveries', queryParameters: queryParameters);
  Future<Response<dynamic>> createRecoveryApiRecoveriesPost({Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/recoveries', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> getRecoveryStatusApiRecoveriesRecoveryIdGet({required String recoveryId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/recoveries/$recoveryId', queryParameters: queryParameters);
  Future<Response<dynamic>> cancelRecoveryApiRecoveriesRecoveryIdCancelPost({required String recoveryId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/recoveries/$recoveryId/cancel', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> validateDestinationApiRecoveriesRecoveryIdDestinationValidatePost({required String recoveryId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/recoveries/$recoveryId/destination/validate', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> getRecoveryItemsApiRecoveriesRecoveryIdItemsGet({required String recoveryId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/recoveries/$recoveryId/items', queryParameters: queryParameters);
  Future<Response<dynamic>> getItemPreviewApiRecoveriesRecoveryIdItemsItemIdPreviewGet({required String recoveryId, required String itemId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/recoveries/$recoveryId/items/$itemId/preview', queryParameters: queryParameters);
  Future<Response<dynamic>> getItemThumbnailApiRecoveriesRecoveryIdItemsItemIdThumbnailGet({required String recoveryId, required String itemId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/recoveries/$recoveryId/items/$itemId/thumbnail', queryParameters: queryParameters);
  Future<Response<dynamic>> pauseRecoveryApiRecoveriesRecoveryIdPausePost({required String recoveryId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/recoveries/$recoveryId/pause', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> restoreItemsApiRecoveriesRecoveryIdRestorePost({required String recoveryId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/recoveries/$recoveryId/restore', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> resumeRecoveryApiRecoveriesRecoveryIdResumePost({required String recoveryId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/recoveries/$recoveryId/resume', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> downloadReportApiReportsDownloadGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/reports/download', queryParameters: queryParameters);
  Future<Response<dynamic>> getSessionFsChildrenApiSessionSessionIdFsChildrenGet({required String sessionId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/session/$sessionId/fs/children', queryParameters: queryParameters);
  Future<Response<dynamic>> getSessionFsNodeApiSessionSessionIdFsNodeNodeIdGet({required String sessionId, required String nodeId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/session/$sessionId/fs/node/$nodeId', queryParameters: queryParameters);
  Future<Response<dynamic>> restoreSessionFsNodeApiSessionSessionIdFsRestorePost({required String sessionId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/session/$sessionId/fs/restore', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> getSessionFsTimelineApiSessionSessionIdFsTimelineGet({required String sessionId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/session/$sessionId/fs/timeline', queryParameters: queryParameters);
  Future<Response<dynamic>> getSessionFsVolumesApiSessionSessionIdFsVolumesGet({required String sessionId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/session/$sessionId/fs/volumes', queryParameters: queryParameters);
  Future<Response<dynamic>> getSessionManifestApiSessionSessionIdManifestGet({required String sessionId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/session/$sessionId/manifest', queryParameters: queryParameters);
  Future<Response<dynamic>> getSessionFsChildrenApiSessionsSessionIdFsChildrenGet({required String sessionId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/sessions/$sessionId/fs/children', queryParameters: queryParameters);
  Future<Response<dynamic>> getSessionFsNodeApiSessionsSessionIdFsNodeNodeIdGet({required String sessionId, required String nodeId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/sessions/$sessionId/fs/node/$nodeId', queryParameters: queryParameters);
  Future<Response<dynamic>> restoreSessionFsNodeApiSessionsSessionIdFsRestorePost({required String sessionId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/sessions/$sessionId/fs/restore', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> getSessionFsTimelineApiSessionsSessionIdFsTimelineGet({required String sessionId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/sessions/$sessionId/fs/timeline', queryParameters: queryParameters);
  Future<Response<dynamic>> getSessionFsVolumesApiSessionsSessionIdFsVolumesGet({required String sessionId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/sessions/$sessionId/fs/volumes', queryParameters: queryParameters);
  Future<Response<dynamic>> getSettingsEndpointApiSettingsGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/settings', queryParameters: queryParameters);
  Future<Response<dynamic>> updateSettingsEndpointApiSettingsPost({Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/settings', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> verifySettingsEndpointApiSettingsVerifyGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/settings/verify', queryParameters: queryParameters);
  Future<Response<dynamic>> getForensicAuditApiSystemAuditGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/system/audit', queryParameters: queryParameters);
  Future<Response<dynamic>> getSystemConfigApiSystemConfigGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/system/config', queryParameters: queryParameters);
  Future<Response<dynamic>> updateSystemConfigApiSystemConfigPost({Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/api/system/config', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> getSystemHealthApiSystemHealthGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/system/health', queryParameters: queryParameters);
  Future<Response<dynamic>> getSystemStatsApiSystemStatsGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/api/system/stats', queryParameters: queryParameters);
  Future<Response<dynamic>> getArtifactContentArtifactSessionIdArtifactIdContentGet({required String sessionId, required String artifactId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/artifact/$sessionId/$artifactId/content', queryParameters: queryParameters);
  Future<Response<dynamic>> getArtifactPreviewArtifactSessionIdArtifactIdPreviewGet({required String sessionId, required String artifactId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/artifact/$sessionId/$artifactId/preview', queryParameters: queryParameters);
  Future<Response<dynamic>> clusterStatusClusterStatusGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/cluster/status', queryParameters: queryParameters);
  Future<Response<dynamic>> getPartitionMapDeviceDeviceIdPartitionMapGet({required String deviceId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/device/$deviceId/partition_map', queryParameters: queryParameters);
  Future<Response<dynamic>> readDeviceDeviceDeviceIdReadGet({required String deviceId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/device/$deviceId/read', queryParameters: queryParameters);
  Future<Response<dynamic>> listDevicesDevicesGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/devices', queryParameters: queryParameters);
  Future<Response<dynamic>> listDiskImagesImagesGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/images', queryParameters: queryParameters);
  Future<Response<dynamic>> getJobStatusJobJobIdGet({required String jobId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/job/$jobId', queryParameters: queryParameters);
  Future<Response<dynamic>> cancelJobJobJobIdCancelPost({required String jobId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/job/$jobId/cancel', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> metricsEndpointMetricsGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/metrics', queryParameters: queryParameters);
  Future<Response<dynamic>> getSessionManifestSessionSessionIdManifestGet({required String sessionId, Map<String, dynamic>? queryParameters}) =>
      request('GET', '/session/$sessionId/manifest', queryParameters: queryParameters);
  Future<Response<dynamic>> recoverArtifactsSessionSessionIdRecoverPost({required String sessionId, Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/session/$sessionId/recover', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> listForensicSessionsSessionsGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/sessions', queryParameters: queryParameters);
  Future<Response<dynamic>> startScanStartScanPost({Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/start_scan', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> handleLockdownSystemLockdownPost({Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/system/lockdown', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> openRecoveryFolderSystemOpenFolderPost({Object? body, Map<String, dynamic>? queryParameters}) =>
      request('POST', '/system/open_folder', queryParameters: queryParameters, data: body);
  Future<Response<dynamic>> getSystemStatsSystemStatsGet({Map<String, dynamic>? queryParameters}) =>
      request('GET', '/system/stats', queryParameters: queryParameters);
}
