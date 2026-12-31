"""
Deterministic OpenAPI -> Dart client & schema registry generator.

Reads `api/openapi.json` and writes:
  `aegis_forensic_desktop/lib/services/openapi_client.g.dart`

Run from repo root:
  .venv\\Scripts\\python.exe scripts/generate_openapi_client.py
"""

import json
import re
from pathlib import Path

ROOT = Path(".")
OPENAPI_PATH = ROOT / "api" / "openapi.json"
OUT_PATH = (
    ROOT
    / "aegis_forensic_desktop"
    / "lib"
    / "services"
    / "openapi_client.g.dart"
)


def _camel(name: str) -> str:
    parts = re.split(r"[^a-zA-Z0-9]+", name)
    parts = [p for p in parts if p]
    if not parts:
        return "call"
    first = parts[0].lower()
    rest = [p[:1].upper() + p[1:] for p in parts[1:]]
    out = first + "".join(rest)
    if out in {"continue", "default", "switch", "case", "class", "in", "is"}:
        out += "Op"
    return out


def generate() -> None:
    spec = json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))
    version = spec.get("info", {}).get("version", "0.0.0")
    paths = spec.get("paths", {})
    schemas = spec.get("components", {}).get("schemas", {})

    lines: list[str] = [
        "// GENERATED CODE - DO NOT MODIFY BY HAND.",
        "// Generated from api/openapi.json by scripts/generate_openapi_client.py",
        "",
        "import 'package:dio/dio.dart';",
        "import '../models/aegis_failure.dart';",
        "",
        "/// OpenAPI contract metadata used by both runtime client and contract tests.",
        "class AegisOpenApiMeta {",
        "  AegisOpenApiMeta._();",
        "",
        f"  static const String specVersion = '{version}';",
        "",
        "  /// Map of every API path in api/openapi.json to its HTTP methods.",
        "  static const Map<String, List<String>> endpoints = {",
    ]

    for path_key in sorted(paths.keys()):
        methods = sorted(
            m.upper()
            for m in paths[path_key].keys()
            if m.lower() in {"get", "post", "put", "patch", "delete"}
        )
        m_list = ", ".join(f"'{m}'" for m in methods)
        lines.append(f"    '{path_key}': [{m_list}],")

    lines.extend([
        "  };",
        "",
        "  /// Map of every schema in api/openapi.json to its declared property keys.",
        "  static const Map<String, List<String>> schemas = {",
    ])

    for schema_name in sorted(schemas.keys()):
        props = sorted(schemas[schema_name].get("properties", {}).keys())
        p_list = ", ".join(f"'{p}'" for p in props)
        lines.append(f"    '{schema_name}': [{p_list}],")

    lines.extend([
        "  };",
        "}",
        "",
        "/// Typed Dio-backed client generated from api/openapi.json with",
        "/// plain-language [AegisFailure] error mapping.",
        "class AegisOpenApiClient {",
        "  final Dio _dio;",
        "",
        "  const AegisOpenApiClient(this._dio);",
        "",
        "  Future<Response<dynamic>> request(",
        "    String method,",
        "    String path, {",
        "    Map<String, dynamic>? queryParameters,",
        "    Object? data,",
        "    Options? options,",
        "  }) async {",
        "    try {",
        "      return await _dio.request<dynamic>(",
        "        path,",
        "        data: data,",
        "        queryParameters: queryParameters,",
        "        options: (options ?? Options()).copyWith(method: method),",
        "      );",
        "    } catch (e) {",
        "      throw AegisFailure.fromError(e);",
        "    }",
        "  }",
        "",
    ])

    seen_methods: set[str] = set()
    for path_key in sorted(paths.keys()):
        for method, meta in sorted(paths[path_key].items()):
            if method.lower() not in {"get", "post", "put", "patch", "delete"}:
                continue
            op_id = meta.get("operationId") or f"{method}_{path_key}"
            dart_name = _camel(op_id)
            if dart_name in seen_methods:
                dart_name = f"{dart_name}{len(seen_methods)}"
            seen_methods.add(dart_name)

            path_params = re.findall(r"\{([^}]+)\}", path_key)
            sig_params = [f"required String {_camel(p)}" for p in path_params]
            if method.lower() in {"post", "put", "patch"}:
                sig_params.append("Object? body")
            sig_params.append("Map<String, dynamic>? queryParameters")
            sig_str = ", ".join(sig_params)

            resolved_path = path_key
            for p in path_params:
                resolved_path = resolved_path.replace(
                    "{" + p + "}", "$" + _camel(p)
                )

            lines.append(
                f"  Future<Response<dynamic>> {dart_name}({{{sig_str}}}) =>"
            )
            lines.append(
                f"      request('{method.upper()}', '{resolved_path}', "
                f"queryParameters: queryParameters"
                + (", data: body" if method.lower() in {"post", "put", "patch"} else "")
                + ");"
            )

    lines.extend(["}", ""])
    OUT_PATH.write_text("\n".join(lines), encoding="utf-8")
    print(f"Generated {OUT_PATH} ({len(paths)} paths, {len(schemas)} schemas)")


if __name__ == "__main__":
    generate()
