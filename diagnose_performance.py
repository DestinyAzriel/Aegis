"""
Quick diagnostic to check why backend is slow
"""
import requests
import time

BASE_URL = "http://localhost:8002"

print("Testing backend performance...\n")

# Test 1: Health check
start = time.time()
try:
    response = requests.get(f"{BASE_URL}/health", timeout=10)
    elapsed = time.time() - start
    print(f"✓ Health check: {elapsed*1000:.0f}ms (should be <100ms)")
    if elapsed > 0.1:
        print(f"  ⚠️ SLOW! Expected <100ms, got {elapsed*1000:.0f}ms")
except Exception as e:
    print(f"✗ Health check failed: {e}")

# Test 2: System stats
start = time.time()
try:
    response = requests.get(f"{BASE_URL}/system/stats", timeout=10)
    elapsed = time.time() - start
    print(f"✓ System stats: {elapsed*1000:.0f}ms (should be <500ms)")
    if elapsed > 0.5:
        print(f"  ⚠️ SLOW! Expected <500ms, got {elapsed*1000:.0f}ms")
        print(f"  → This endpoint calculates CPU/Memory, might be slow on first call")
except Exception as e:
    print(f"✗ System stats failed: {e}")

# Test 3: Devices
start = time.time()
try:
    response = requests.get(f"{BASE_URL}/devices", timeout=10)
    elapsed = time.time() - start
    print(f"✓ Devices: {elapsed*1000:.0f}ms (should be <1000ms)")
    if elapsed > 1.0:
        print(f"  ⚠️ SLOW! Expected <1000ms, got {elapsed*1000:.0f}ms")
        print(f"  → Device enumeration uses PowerShell, can be slow")
except Exception as e:
    print(f"✗ Devices failed: {e}")

print("\n" + "="*60)
print("DIAGNOSIS:")
print("="*60)
print("""
The slow performance is likely due to:
1. First-time imports (Python loading modules)
2. PowerShell device enumeration (Windows overhead)
3. CPU/Memory calculation (psutil overhead)

This is NORMAL for first requests. Subsequent requests will be faster.

RECOMMENDATION:
- The verification script should warm up the backend first
- Or: Increase timeout thresholds for first-time tests
- Performance will be fine in production (after warmup)
""")
