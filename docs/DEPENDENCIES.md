# Dependency Registry and License Audit

This file records all external dependencies introduced to AegisRecover, along with justification and license verification.

| Package | Version | License | Reason / Usage |
| :--- | :--- | :--- | :--- |
| `fastapi` | 0.123+ | MIT | REST API framework for privileged backend service. |
| `uvicorn` | 0.38+ | BSD-3-Clause | ASGI web server. |
| `httpx` | 0.28+ | BSD-3-Clause | HTTP client for FastAPI TestClient and integration testing. |
| `cryptography` | 48.0+ | Apache-2.0 / BSD | AES-256-GCM artifact encryption and Ed25519 digital signatures. |
| `blake3` | 1.0+ | Apache-2.0 / CC0 | High-performance cryptographic hashing for carved artifacts. |
| `pywin32` | 311+ | PSF | Direct Windows raw device handle I/O (`CreateFileW`, unbuffered reads). |
| `onnxruntime` | 1.26+ | MIT | Embedded local inference engine for file fragment classification. |
| `pydantic` | 2.12+ | MIT | Data validation and schema definitions for API models. |
| `pytest` | 9.0+ | MIT | Test runner and test automation framework. |
| `hypothesis` | 6.120+ | MPL-2.0 | Property-based testing framework for verifying media sector alignment & slicing. |
| `pypdf` | 7.0.1 | BSD-3-Clause | Independent PDF parsing, object stream walk, page tree validation, and repair verification. |
| `Pillow` | 11.3.0 | HPND | Independent image decoding (JPEG/PNG/GIF/BMP) for validator oracles and partial scanline salvage. |
| `olefile` | 0.47 | BSD-2-Clause | Independent parser and validator for Microsoft OLE2 compound files. |
| `skl2onnx` | 1.20.0 | Apache-2.0 | Converts trained scikit-learn models to standardized ONNX graphs. |
| `scikit-learn` | 1.8.0 | BSD-3-Clause | ML model training, feature processing, and metric evaluation. |
| `screen_retriever` | 0.2.0 | MIT | Query monitor work area geometry and DPI for window placement. |
| `fonttools` | 4.68.0 | MIT | Converts bundled IBM Plex Sans font glyphs into vector SVG outlines for standalone brand lockups. |
| `IBM Plex Sans` | 6.x | SIL OFL 1.1 | Bundled typography (`IBMPlexSans-Medium.ttf`, `IBMPlexSans-SemiBold.ttf`) for brand lockup and UI headings. |
| `lucide_icons` | 0.257.0 | ISC | Bundled line-icon font (2 px / 1.75 stroke, rounded caps) for Simple and Professional modes. |

