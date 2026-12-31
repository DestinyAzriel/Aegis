"""
Backend to Frontend Integration Audit
Checks which backend endpoints are used by the frontend
"""

import os
import re
from pathlib import Path

# Backend endpoints
BACKEND_ENDPOINTS = {
    "GET /health": "Health check",
    "GET /devices": "List physical devices",
    "GET /images": "List disk images",
    "GET /system/stats": "System statistics",
    "POST /start_scan": "Start recovery scan",
    "GET /device/{id}/read": "Read raw device bytes",
    "GET /device/{id}/partition_map": "Get partition structure",
    "GET /job/{id}": "Get job status",
    "POST /job/{id}/cancel": "Cancel job",
    "GET /session/{id}/manifest": "Get session artifacts",
    "POST /session/{id}/recover": "Recover artifacts",
    "GET /artifact/{sid}/{aid}/preview": "Preview artifact",
    "GET /artifact/{sid}/{aid}/content": "Download artifact",
    "GET /cluster/status": "Cluster status",
    "GET /metrics": "Prometheus metrics",
    "WS /ws/{id}": "WebSocket connection"
}

# Search patterns for each endpoint
SEARCH_PATTERNS = {
    "GET /health": [r"/health"],
    "GET /devices": [r"/devices"],
    "GET /images": [r"/images"],
    "GET /system/stats": [r"/system/stats"],
    "POST /start_scan": [r"/start_scan"],
    "GET /device/{id}/read": [r"/device/.*?/read"],
    "GET /device/{id}/partition_map": [r"/device/.*?/partition_map"],
    "GET /job/{id}": [r"/job/"],
    "POST /job/{id}/cancel": [r"/job/.*?/cancel"],
    "GET /session/{id}/manifest": [r"/session/.*?/manifest"],
    "POST /session/{id}/recover": [r"/session/.*?/recover"],
    "GET /artifact/{sid}/{aid}/preview": [r"/artifact/.*?/preview"],
    "GET /artifact/{sid}/{aid}/content": [r"/artifact/.*?/content"],
    "GET /cluster/status": [r"/cluster/status"],
    "GET /metrics": [r"/metrics"],
    "WS /ws/{id}": [r"/ws/", r"WebSocket"]
}

def search_in_file(filepath, patterns):
    """Search for patterns in a file"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
            for pattern in patterns:
                if re.search(pattern, content):
                    return True
    except Exception:
        pass
    return False

def scan_frontend():
    """Scan frontend directory for endpoint usage"""
    frontend_dir = Path("./frontend/src")
    
    if not frontend_dir.exists():
        print("❌ Frontend directory not found")
        return
    
    # Get all Vue and JS files
    files = list(frontend_dir.rglob("*.vue")) + list(frontend_dir.rglob("*.js"))
    
    print("="*70)
    print("  BACKEND TO FRONTEND INTEGRATION AUDIT")
    print("="*70)
    print(f"\nScanning {len(files)} frontend files...\n")
    
    results = {}
    
    for endpoint, description in BACKEND_ENDPOINTS.items():
        patterns = SEARCH_PATTERNS.get(endpoint, [])
        used = False
        used_in = []
        
        for file in files:
            if search_in_file(file, patterns):
                used = True
                used_in.append(file.name)
        
        results[endpoint] = {
            "description": description,
            "used": used,
            "files": used_in
        }
    
    # Print results
    print("✅ INTEGRATED ENDPOINTS:")
    print("-" * 70)
    for endpoint, info in results.items():
        if info["used"]:
            files_str = ", ".join(info["files"][:3])
            if len(info["files"]) > 3:
                files_str += f" +{len(info["files"])-3} more"
            print(f"  {endpoint}")
            print(f"    → {info['description']}")
            print(f"    → Used in: {files_str}")
            print()
    
    print("\n❌ UNUSED ENDPOINTS:")
    print("-" * 70)
    unused = [e for e, i in results.items() if not i["used"]]
    if unused:
        for endpoint in unused:
            print(f"  {endpoint}")
            print(f"    → {results[endpoint]['description']}")
            print()
    else:
        print("  None! All endpoints are integrated. ✅")
    
    # Summary
    used_count = sum(1 for i in results.values() if i["used"])
    total = len(results)
    percentage = (used_count / total) * 100
    
    print("\n" + "="*70)
    print(f"  SUMMARY: {used_count}/{total} endpoints integrated ({percentage:.0f}%)")
    print("="*70)
    
    if percentage == 100:
        print("\n🎉 PERFECT! All backend features are integrated in the frontend!")
    elif percentage >= 80:
        print(f"\n✅ GOOD! Most features integrated. {total-used_count} endpoint(s) unused.")
    else:
        print(f"\n⚠️  WARNING: {total-used_count} endpoints not integrated in frontend.")

if __name__ == "__main__":
    scan_frontend()
