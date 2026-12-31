import 'package:dio/dio.dart';

/// Sealed plain-language failure hierarchy for Aegis Recover API & engine calls.
/// Never exposes stack traces or raw exception strings in user-facing messages.
sealed class AegisFailure implements Exception {
  final String title;
  final String message;
  final String nextStep;
  final String? technicalDetail;

  const AegisFailure({
    required this.title,
    required this.message,
    required this.nextStep,
    this.technicalDetail,
  });

  /// Maps any [Object] (including [DioException]) into a plain-language [AegisFailure].
  factory AegisFailure.fromError(Object error) {
    if (error is AegisFailure) return error;
    if (error is DioException) {
      final status = error.response?.statusCode;
      final technical = _extractTechnicalDetail(error.response?.data);
      final userMessage = _extractUserDetail(error.response?.data);
      switch (error.type) {
        case DioExceptionType.connectionTimeout:
        case DioExceptionType.receiveTimeout:
        case DioExceptionType.sendTimeout:
          return TimeoutFailure(technicalDetail: technical ?? error.message);
        case DioExceptionType.connectionError:
          return NetworkFailure(technicalDetail: technical ?? error.message);
        case DioExceptionType.badResponse:
          if (status == 401) {
            return AuthFailure(technicalDetail: technical);
          }
          if (status == 403) {
            return PermissionFailure(
              detail: userMessage,
              technicalDetail: technical,
            );
          }
          if (status == 404) {
            return NotFoundFailure(technicalDetail: technical);
          }
          if (status == 409 || status == 422 || status == 400) {
            return ValidationFailure(
              detail: userMessage ?? 'One or more settings could not be verified.',
              technicalDetail: technical,
            );
          }
          if (status == 410 || status == 503) {
            return DeviceDisconnectedFailure(technicalDetail: technical);
          }
          return ServerFailure(
            statusCode: status ?? 500,
            technicalDetail: technical,
          );
        case DioExceptionType.cancel:
          return const CancelledFailure();
        default:
          return UnknownFailure(technicalDetail: error.message);
      }
    }
    return UnknownFailure(technicalDetail: error.toString());
  }

  static String? _extractUserDetail(dynamic data) {
    if (data is Map) {
      final raw = data['detail'] ?? data['message'];
      if (raw is Map && raw['message'] != null) {
        return raw['message'].toString();
      }
      if (raw is String && raw.trim().isNotEmpty) {
        return raw.trim();
      }
      if (raw is List && raw.isNotEmpty) {
        // FastAPI / Pydantic validation list: never leak raw schema dicts to UI.
        return 'The selected location or options could not be validated.';
      }
    }
    if (data is String && data.trim().isNotEmpty && !data.trimLeft().startsWith('<')) {
      return data.trim();
    }
    return null;
  }

  static String? _extractTechnicalDetail(dynamic data) {
    if (data is Map && data['detail'] != null) {
      return data['detail'].toString();
    }
    if (data is String && data.isNotEmpty) return data;
    return null;
  }

  @override
  String toString() => '$title: $message';
}

final class NetworkFailure extends AegisFailure {
  const NetworkFailure({super.technicalDetail})
      : super(
          title: 'Cannot reach the recovery service',
          message:
              'The local Aegis recovery service did not respond on this computer.',
          nextStep: 'Check that the service is running and try again.',
        );
}

final class TimeoutFailure extends AegisFailure {
  const TimeoutFailure({super.technicalDetail})
      : super(
          title: 'Request timed out',
          message: 'The operation took longer than expected to respond.',
          nextStep: 'Wait a moment and try again.',
        );
}

final class AuthFailure extends AegisFailure {
  const AuthFailure({super.technicalDetail})
      : super(
          title: 'Authentication required',
          message: 'The local session token was missing or expired.',
          nextStep: 'Restart Aegis Recover to refresh the local session token.',
        );
}

final class PermissionFailure extends AegisFailure {
  PermissionFailure({String? detail, super.technicalDetail})
      : super(
          title: 'Action not permitted for your role',
          message: detail ??
              'Your current role does not have permission to perform this action.',
          nextStep: 'Switch to an Examiner or Admin session if authorised.',
        );
}

final class NotFoundFailure extends AegisFailure {
  const NotFoundFailure({super.technicalDetail})
      : super(
          title: 'Item not found',
          message: 'The requested case, artifact, or device could not be found.',
          nextStep: 'Refresh the list and select an available item.',
        );
}

final class ValidationFailure extends AegisFailure {
  ValidationFailure({required String detail, super.technicalDetail})
      : super(
          title: 'Check your input',
          message: detail,
          nextStep: 'Adjust the highlighted fields and try again.',
        );
}

final class DeviceDisconnectedFailure extends AegisFailure {
  const DeviceDisconnectedFailure({super.technicalDetail})
      : super(
          title: 'Source device disconnected',
          message:
              'The drive or image is no longer readable. Any work saved before disconnection is preserved.',
          nextStep: 'Reconnect the drive or check cables, then refresh devices.',
        );
}

final class CancelledFailure extends AegisFailure {
  const CancelledFailure()
      : super(
          title: 'Operation cancelled',
          message: 'The request was cancelled before completion.',
          nextStep: 'You can start a new action whenever you are ready.',
        );
}

final class ServerFailure extends AegisFailure {
  final int statusCode;
  const ServerFailure({required this.statusCode, super.technicalDetail})
      : super(
          title: 'Service error',
          message:
              'The recovery service could not complete this step safely.',
          nextStep: 'Try again, or copy details for support if it repeats.',
        );
}

final class UnknownFailure extends AegisFailure {
  const UnknownFailure({super.technicalDetail})
      : super(
          title: 'Unexpected issue',
          message: 'Something interrupted this step.',
          nextStep: 'Try again, or copy details for support.',
        );
}
