import 'dart:convert';
import 'dart:io';
import 'package:dio/dio.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:aegis_forensic_desktop/models/aegis_failure.dart';
import 'package:aegis_forensic_desktop/services/openapi_client.g.dart';

void main() {
  group('OpenAPI Contract & Failure Mapping', () {
    late Map<String, dynamic> spec;

    setUpAll(() {
      final candidates = [
        File('../api/openapi.json'),
        File('api/openapi.json'),
      ];
      File? specFile;
      for (final f in candidates) {
        if (f.existsSync()) {
          specFile = f;
          break;
        }
      }
      expect(specFile, isNotNull, reason: 'api/openapi.json must exist');
      spec = jsonDecode(specFile!.readAsStringSync()) as Map<String, dynamic>;
    });

    test('generated specVersion matches api/openapi.json', () {
      expect(
        AegisOpenApiMeta.specVersion,
        equals(spec['info']['version']),
      );
    });

    test('generated endpoints match every path & HTTP method in api/openapi.json', () {
      final paths = spec['paths'] as Map<String, dynamic>;
      expect(
        AegisOpenApiMeta.endpoints.keys.toSet(),
        equals(paths.keys.toSet()),
      );

      for (final entry in paths.entries) {
        final expectedMethods = (entry.value as Map<String, dynamic>)
            .keys
            .map((m) => m.toUpperCase())
            .where((m) => ['GET', 'POST', 'PUT', 'PATCH', 'DELETE'].contains(m))
            .toList()
          ..sort();
        expect(
          AegisOpenApiMeta.endpoints[entry.key],
          equals(expectedMethods),
          reason: 'Method mismatch on ${entry.key}',
        );
      }
    });

    test('generated schemas match every component schema in api/openapi.json', () {
      final schemas =
          (spec['components'] as Map<String, dynamic>)['schemas'] as Map<String, dynamic>;
      expect(
        AegisOpenApiMeta.schemas.keys.toSet(),
        equals(schemas.keys.toSet()),
      );
    });

    test('AegisFailure.fromError maps HTTP status codes to plain-language failures', () {
      DioException makeStatus(int code, [String? detail]) => DioException(
            requestOptions: RequestOptions(path: '/api/cases'),
            type: DioExceptionType.badResponse,
            response: Response(
              requestOptions: RequestOptions(path: '/api/cases'),
              statusCode: code,
              data: detail != null ? {'detail': detail} : null,
            ),
          );

      expect(AegisFailure.fromError(makeStatus(401)), isA<AuthFailure>());
      expect(AegisFailure.fromError(makeStatus(403)), isA<PermissionFailure>());
      expect(AegisFailure.fromError(makeStatus(404)), isA<NotFoundFailure>());
      expect(AegisFailure.fromError(makeStatus(422, 'Bad field')), isA<ValidationFailure>());
      expect(AegisFailure.fromError(makeStatus(503)), isA<DeviceDisconnectedFailure>());
      expect(AegisFailure.fromError(makeStatus(500)), isA<ServerFailure>());

      final pydanticListErr = DioException(
        requestOptions: RequestOptions(path: '/api/recoveries'),
        type: DioExceptionType.badResponse,
        response: Response(
          requestOptions: RequestOptions(path: '/api/recoveries'),
          statusCode: 422,
          data: {
            'detail': [
              {
                'type': 'extra_forbidden',
                'loc': ['body', 'path'],
                'msg': 'Extra inputs are not permitted',
                'input': r'E:\',
              }
            ],
          },
        ),
      );
      final parsedList = AegisFailure.fromError(pydanticListErr);
      expect(parsedList, isA<ValidationFailure>());
      expect(parsedList.message, isNot(contains('extra_forbidden')));
      expect(parsedList.message, isNot(contains('[body')));
      expect(parsedList.technicalDetail, contains('extra_forbidden'));

      final structuredMapErr = DioException(
        requestOptions: RequestOptions(path: '/api/locations/custom'),
        type: DioExceptionType.badResponse,
        response: Response(
          requestOptions: RequestOptions(path: '/api/locations/custom'),
          statusCode: 400,
          data: {
            'detail': {
              'error': 'INVALID_DISK_IMAGE',
              'message': 'Unsupported disk image format.',
            },
          },
        ),
      );
      final parsedMap = AegisFailure.fromError(structuredMapErr);
      expect(parsedMap.message, equals('Unsupported disk image format.'));
      expect(parsedMap.message, isNot(contains('INVALID_DISK_IMAGE')));
    });
  });
}
