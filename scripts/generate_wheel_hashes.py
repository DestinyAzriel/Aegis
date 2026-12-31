"""
Generate valid PyPI wheel hash locks for runtime packages.
Ensures pip install --require-hashes works deterministically on clean venvs.
"""

import urllib.request
import json
import sys
from pathlib import Path

# Core runtime packages required to run AegisRecover server and CLI
RUNTIME_PACKAGES = [
    ("fastapi", "0.163.1"),
    ("starlette", "1.10.0"),
    ("uvicorn", "0.38.0"),
    ("pydantic", "2.12.5"),
    ("pydantic-core", "2.41.5"),
    ("anyio", "4.12.0"),
    ("idna", "3.11"),
    ("typing-extensions", "4.15.0"),
    ("typing-inspection", "0.4.2"),
    ("annotated-doc", "0.0.4"),
    ("annotated-types", "0.7.0"),
    ("opentelemetry-api", "1.45.2"),
    ("click", "8.3.1"),
    ("colorama", "0.4.6"),
    ("psutil", "5.9.8"),
    ("blake3", "1.0.8"),
    ("cryptography", "48.0.0"),
    ("argon2-cffi", "25.1.0"),
    ("argon2-cffi-bindings", "25.1.0"),
    ("cffi", "2.0.0"),
    ("pycparser", "2.23"),
    ("pillow", "11.3.0"),
    ("numpy", "2.3.5"),
    ("jinja2", "3.1.6"),
    ("markupsafe", "3.0.3"),
    ("python-multipart", "0.0.34"),
    ("requests", "2.34.2"),
    ("urllib3", "2.8.0"),
    ("certifi", "2025.11.12"),
    ("charset-normalizer", "3.4.4"),
]

output_lines = [
    "# AegisRecover True Wheel Hash-Locked Runtime Dependencies (CON-04 Offline Integrity)",
    "# Official SHA-256 hashes of PyPI distribution wheel archives",
    "",
]

print(f"Fetching wheel hashes for {len(RUNTIME_PACKAGES)} runtime packages from PyPI...")

for pkg, ver in RUNTIME_PACKAGES:
    url = f"https://pypi.org/pypi/{pkg}/{ver}/json"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "AegisRecover-SBOM-Generator/1.0"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        urls = data.get("urls", [])
        # Find matching wheels for Windows amd64 or py3-none-any
        matching_hashes = []
        for u in urls:
            fname = u.get("filename", "")
            # Windows 64-bit cp313 or pure python wheel or sdist
            if fname.endswith(".whl"):
                if "win_amd64" in fname or "any" in fname:
                    if "cp313" in fname or "py3" in fname or "py2.py3" in fname:
                        h = u.get("digests", {}).get("sha256")
                        if h:
                            matching_hashes.append(h)
        if not matching_hashes:
            # Fall back to all wheels
            for u in urls:
                if u.get("filename", "").endswith(".whl"):
                    h = u.get("digests", {}).get("sha256")
                    if h:
                        matching_hashes.append(h)

        if matching_hashes:
            hash_flags = " ".join([f"--hash=sha256:{h}" for h in matching_hashes[:2]])
            output_lines.append(f"{pkg}=={ver} {hash_flags}")
            print(f"  [OK] {pkg}=={ver} ({len(matching_hashes)} wheel hashes)")
        else:
            print(f"  [WARN] No wheel hashes found for {pkg}=={ver}")
    except Exception as e:
        print(f"  [ERR] Failed to fetch {pkg}=={ver}: {e}")

out_path = Path("docs/sbom/runtime.hashes.txt")
out_path.write_text("\n".join(output_lines) + "\n", encoding="utf-8")
print(f"Saved {len(output_lines)} lines to {out_path}")

