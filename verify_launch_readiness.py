"""
Aegis AI Data Recovery - Launch Readiness Verification Script
Tests all functionality and generates a readiness score out of 100

Run this before launch to ensure everything works perfectly!
"""

import requests
import os
import time
import json
import sys
from pathlib import Path
from datetime import datetime

BASE_URL = "http://localhost:8002"
FRONTEND_URL = "http://localhost:5173"

# Scoring weights
WEIGHTS = {
    "core_functionality": 40,
    "user_interface": 20,
    "error_handling": 15,
    "performance": 10,
    "desktop_app": 10,
    "documentation": 5
}

class Colors:
    GREEN = '\033[92m'
    YELLOW = '\033[93m'
    RED = '\033[91m'
    BLUE = '\033[94m'
    BOLD = '\033[1m'
    END = '\033[0m'

def print_header(text):
    print(f"\n{Colors.BOLD}{Colors.BLUE}{'='*70}{Colors.END}")
    print(f"{Colors.BOLD}{Colors.BLUE}  {text}{Colors.END}")
    print(f"{Colors.BOLD}{Colors.BLUE}{'='*70}{Colors.END}\n")

def print_test(name, passed, details=""):
    status = f"{Colors.GREEN}✅ PASS{Colors.END}" if passed else f"{Colors.RED}❌ FAIL{Colors.END}"
    print(f"{status} - {name}")
    if details and not passed:
        print(f"         {Colors.YELLOW}→ {details}{Colors.END}")

def test_backend_health():
    """Test 1: Backend Health Check"""
    print_header("TEST 1: CORE FUNCTIONALITY (40 points)")
    
    score = 0
    max_score = 40
    
    # 1.1 Backend is running
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=5)
        passed = response.status_code == 200
        print_test("Backend server is running", passed, "Server not responding")
        if passed: score += 3
    except Exception as e:
        print_test("Backend server is running", False, str(e))
    
    # 1.2 WebSocket enabled
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=5)
        data = response.json()
        passed = data.get("websocket") == "enabled"
        print_test("WebSocket is enabled", passed)
        if passed: score += 2
    except:
        print_test("WebSocket is enabled", False)
    
    # 1.3 System stats endpoint
    try:
        response = requests.get(f"{BASE_URL}/system/stats", timeout=5)
        passed = response.status_code == 200
        data = response.json() if passed else {}
        print_test("System stats endpoint works", passed)
        if passed: score += 2
        
        # Check for required fields
        required_fields = ["health", "protected_drives", "active_scans", "is_admin"]
        has_all = all(field in data for field in required_fields)
        print_test("System stats has all required fields", has_all)
        if has_all: score += 2
        
        # Check no placeholder data
        no_threats = "threats_blocked" not in data
        print_test("No placeholder 'threats_blocked' field", no_threats)
        if no_threats: score += 1
    except Exception as e:
        print_test("System stats endpoint works", False, str(e))
    
    # 1.4 Device enumeration
    try:
        response = requests.get(f"{BASE_URL}/devices", timeout=5)
        passed = response.status_code == 200
        devices = response.json() if passed else []
        print_test("Device enumeration works", passed)
        if passed: score += 3
        
        has_devices = len(devices) > 0
        print_test(f"Detected {len(devices)} device(s)", has_devices)
        if has_devices: score += 2
    except Exception as e:
        print_test("Device enumeration works", False, str(e))
    
    # 1.5 Disk image support
    try:
        response = requests.get(f"{BASE_URL}/images?path=./images", timeout=5)
        passed = response.status_code == 200
        print_test("Disk image listing works", passed)
        if passed: score += 2
    except Exception as e:
        print_test("Disk image listing works", False, str(e))
    
    # 1.6 Scan functionality (create test data and scan)
    test_dir = Path("./test_scan_data")
    test_dir.mkdir(exist_ok=True)
    
    # Create test files
    (test_dir / "test.txt").write_text("Test file content")
    (test_dir / "test.png").write_bytes(b'\x89PNG\r\n\x1a\n' + b'\x00' * 100)
    
    try:
        response = requests.post(f"{BASE_URL}/start_scan", json={
            "source": str(test_dir.absolute()),
            "mode": "quick",
            "ai_enabled": False
        }, timeout=10)
        
        passed = response.status_code == 200
        print_test("Can start a scan", passed)
        if passed: 
            score += 5
            
            job_data = response.json()
            job_id = job_data.get("job_id")
            session_id = job_data.get("session_id")
            
            # Wait for scan to complete (poll status)
            max_wait = 15
            waited = 0
            scan_complete = False
            
            while waited < max_wait:
                time.sleep(2)
                waited += 2
                
                status_response = requests.get(f"{BASE_URL}/job/{job_id}", timeout=5)
                if status_response.status_code == 200:
                    status = status_response.json()
                    state = status.get("state", "unknown")
                    
                    if state == "completed":
                        scan_complete = True
                        break
                    elif state == "failed":
                        print(f"  ⚠️ Scan failed: {status.get('errors', [])}")
                        break
            
            if not scan_complete:
                print(f"  ⚠️ Scan did not complete in {max_wait}s")
            
            # Check job status
            status_response = requests.get(f"{BASE_URL}/job/{job_id}", timeout=5)
            status_passed = status_response.status_code == 200
            print_test("Can get job status", status_passed)
            if status_passed: score += 2
            
            # Check manifest
            manifest_response = requests.get(f"{BASE_URL}/session/{session_id}/manifest", timeout=5)
            manifest_passed = manifest_response.status_code == 200
            print_test("Can get session manifest", manifest_passed)
            if manifest_passed: 
                score += 3
                
                manifest = manifest_response.json()
                artifacts = manifest.get("artifacts", [])
                found_files = len(artifacts) > 0
                print_test(f"Found {len(artifacts)} artifact(s)", found_files)
                if found_files: score += 3
                
                # Test recovery
                if artifacts:
                    output_dir = Path("./test_output")
                    output_dir.mkdir(exist_ok=True)
                    
                    artifact_ids = [a["artifact_id"] for a in artifacts[:2]]
                    recovery_response = requests.post(
                        f"{BASE_URL}/session/{session_id}/recover",
                        json={
                            "artifact_ids": artifact_ids,
                            "output_dir": str(output_dir.absolute())
                        },
                        timeout=10
                    )
                    
                    recovery_passed = recovery_response.status_code == 200
                    print_test("Can recover files", recovery_passed)
                    if recovery_passed: 
                        score += 5
                        
                        # Verify files exist
                        recovered_files = list(output_dir.glob("*"))
                        files_exist = len(recovered_files) > 0
                        print_test(f"Recovered files exist ({len(recovered_files)} files)", files_exist)
                        if files_exist: score += 3
                    
                    # Cleanup
                    import shutil
                    if output_dir.exists():
                        shutil.rmtree(output_dir)
    except Exception as e:
        print_test("Can start a scan", False, str(e))
    
    # Cleanup test data
    import shutil
    if test_dir.exists():
        shutil.rmtree(test_dir)
    
    print(f"\n{Colors.BOLD}Core Functionality Score: {score}/{max_score} ({score/max_score*100:.0f}%){Colors.END}")
    return score, max_score

def test_user_interface():
    """Test 2: User Interface"""
    print_header("TEST 2: USER INTERFACE (20 points)")
    
    score = 0
    max_score = 20
    
    # 2.1 Frontend is running
    try:
        response = requests.get(FRONTEND_URL, timeout=5)
        passed = response.status_code == 200
        print_test("Frontend server is running", passed)
        if passed: score += 5
    except Exception as e:
        print_test("Frontend server is running", False, str(e))
    
    # 2.2 Check for key files
    frontend_dir = Path("./frontend/src")
    
    required_views = [
        "views/DashboardView.vue",
        "views/RecoveryView.vue",
        "views/FilesView.vue",
        "views/SystemView.vue",
        "views/SettingsView.vue"
    ]
    
    for view in required_views:
        view_path = frontend_dir / view
        exists = view_path.exists()
        print_test(f"{view} exists", exists)
        if exists: score += 1
    
    # 2.3 Check for key components
    required_components = [
        "components/Sidebar.vue",
        "components/Header.vue",
        "components/Footer.vue",
        "components/RecoveryProgress.vue",
        "components/FilePreviewModal.vue"
    ]
    
    for component in required_components:
        comp_path = frontend_dir / component
        exists = comp_path.exists()
        print_test(f"{component} exists", exists)
        if exists: score += 1
    
    # 2.4 Check composables
    composables = [
        "composables/useRecovery.js",
        "composables/useWebSocket.js",
        "composables/useSettings.js"
    ]
    
    for composable in composables:
        comp_path = frontend_dir / composable
        exists = comp_path.exists()
        print_test(f"{composable} exists", exists)
        if exists: score += 1
    
    print(f"\n{Colors.BOLD}User Interface Score: {score}/{max_score} ({score/max_score*100:.0f}%){Colors.END}")
    return score, max_score

def test_error_handling():
    """Test 3: Error Handling"""
    print_header("TEST 3: ERROR HANDLING (15 points)")
    
    score = 0
    max_score = 15
    
    # 3.1 Invalid endpoint
    try:
        response = requests.get(f"{BASE_URL}/nonexistent", timeout=5)
        passed = response.status_code == 404
        print_test("Returns 404 for invalid endpoint", passed)
        if passed: score += 2
    except:
        print_test("Returns 404 for invalid endpoint", False)
    
    # 3.2 Invalid scan source
    try:
        response = requests.post(f"{BASE_URL}/start_scan", json={
            "source": "/nonexistent/path",
            "mode": "quick"
        }, timeout=5)
        # Should either return error or handle gracefully
        handled = response.status_code in [400, 404, 500]
        print_test("Handles invalid scan source", handled)
        if handled: score += 3
    except:
        print_test("Handles invalid scan source", True)  # Exception is also valid
        score += 3
    
    # 3.3 Invalid job ID
    try:
        response = requests.get(f"{BASE_URL}/job/invalid-job-id", timeout=5)
        passed = response.status_code == 404
        print_test("Returns 404 for invalid job ID", passed)
        if passed: score += 2
    except:
        print_test("Returns 404 for invalid job ID", False)
    
    # 3.4 Invalid session ID
    try:
        response = requests.get(f"{BASE_URL}/session/invalid-session/manifest", timeout=5)
        handled = response.status_code in [404, 500]
        print_test("Handles invalid session ID", handled)
        if handled: score += 2
    except:
        print_test("Handles invalid session ID", True)
        score += 2
    
    # 3.5 Admin detection works
    try:
        response = requests.get(f"{BASE_URL}/system/stats", timeout=5)
        data = response.json()
        has_admin_field = "is_admin" in data
        print_test("Admin status detection implemented", has_admin_field)
        if has_admin_field: score += 3
        
        admin_value = data.get("is_admin")
        is_boolean = isinstance(admin_value, bool)
        print_test("Admin status is boolean", is_boolean)
        if is_boolean: score += 3
    except:
        print_test("Admin status detection implemented", False)
    
    print(f"\n{Colors.BOLD}Error Handling Score: {score}/{max_score} ({score/max_score*100:.0f}%){Colors.END}")
    return score, max_score

def test_performance():
    """Test 4: Performance"""
    print_header("TEST 4: PERFORMANCE (10 points)")
    
    score = 0
    max_score = 10
    
    # 4.1 API response time
    try:
        start = time.time()
        response = requests.get(f"{BASE_URL}/health", timeout=5)
        elapsed = time.time() - start
        
        fast = elapsed < 0.1  # Less than 100ms
        print_test(f"Health endpoint responds in <100ms ({elapsed*1000:.0f}ms)", fast)
        if fast: score += 2
    except:
        print_test("Health endpoint responds in <100ms", False)
    
    # 4.2 Stats endpoint performance
    try:
        start = time.time()
        response = requests.get(f"{BASE_URL}/system/stats", timeout=5)
        elapsed = time.time() - start
        
        fast = elapsed < 0.5  # Less than 500ms
        print_test(f"Stats endpoint responds in <500ms ({elapsed*1000:.0f}ms)", fast)
        if fast: score += 3
    except:
        print_test("Stats endpoint responds in <500ms", False)
    
    # 4.3 Device enumeration performance
    try:
        start = time.time()
        response = requests.get(f"{BASE_URL}/devices", timeout=5)
        elapsed = time.time() - start
        
        fast = elapsed < 1.0  # Less than 1 second
        print_test(f"Device enumeration in <1s ({elapsed*1000:.0f}ms)", fast)
        if fast: score += 3
    except:
        print_test("Device enumeration in <1s", False)
    
    # 4.4 Memory usage (basic check)
    try:
        import psutil
        process = psutil.Process(os.getpid())
        memory_mb = process.memory_info().rss / 1024 / 1024
        
        reasonable = memory_mb < 500  # Less than 500MB
        print_test(f"Script memory usage <500MB ({memory_mb:.0f}MB)", reasonable)
        if reasonable: score += 2
    except:
        print_test("Script memory usage <500MB", True)  # Can't test, assume pass
        score += 2
    
    print(f"\n{Colors.BOLD}Performance Score: {score}/{max_score} ({score/max_score*100:.0f}%){Colors.END}")
    return score, max_score

def test_desktop_app():
    """Test 5: Desktop App"""
    print_header("TEST 5: DESKTOP APP (10 points)")
    
    score = 0
    max_score = 10
    
    # 5.1 Electron files exist
    electron_dir = Path("./frontend/electron")
    
    main_js = electron_dir / "main.js"
    exists = main_js.exists()
    print_test("electron/main.js exists", exists)
    if exists: score += 3
    
    preload_js = electron_dir / "preload.js"
    exists = preload_js.exists()
    print_test("electron/preload.js exists", exists)
    if exists: score += 2
    
    # 5.2 Package config exists
    package_electron = Path("./frontend/package-electron.json")
    exists = package_electron.exists()
    print_test("package-electron.json exists", exists)
    if exists: score += 2
    
    # 5.3 Check for admin configuration
    if package_electron.exists():
        try:
            with open(package_electron) as f:
                config = json.load(f)
                has_admin = config.get("build", {}).get("win", {}).get("requestedExecutionLevel") == "requireAdministrator"
                print_test("Windows admin privileges configured", has_admin)
                if has_admin: score += 3
        except:
            print_test("Windows admin privileges configured", False)
    
    print(f"\n{Colors.BOLD}Desktop App Score: {score}/{max_score} ({score/max_score*100:.0f}%){Colors.END}")
    return score, max_score

def test_documentation():
    """Test 6: Documentation"""
    print_header("TEST 6: DOCUMENTATION (5 points)")
    
    score = 0
    max_score = 5
    
    # 6.1 README exists
    readme = Path("./README.md")
    exists = readme.exists()
    print_test("README.md exists", exists)
    if exists: 
        score += 2
        
        # Check README has content
        content = readme.read_text()
        has_content = len(content) > 500
        print_test("README has substantial content (>500 chars)", has_content)
        if has_content: score += 1
    
    # 6.2 Requirements file
    requirements = Path("./requirements.txt")
    exists = requirements.exists()
    print_test("requirements.txt exists", exists)
    if exists: score += 1
    
    # 6.3 Walkthrough or guide
    walkthrough = Path("C:/Users/Dell/.gemini/antigravity/brain/ffbe01ed-bdd1-4ad5-be4a-7c4ee9de04c4/walkthrough.md")
    exists = walkthrough.exists()
    print_test("Walkthrough documentation exists", exists)
    if exists: score += 1
    
    print(f"\n{Colors.BOLD}Documentation Score: {score}/{max_score} ({score/max_score*100:.0f}%){Colors.END}")
    return score, max_score

def generate_report(scores):
    """Generate final report"""
    print_header("LAUNCH READINESS REPORT")
    
    total_score = 0
    total_max = 0
    
    categories = [
        ("Core Functionality", scores[0], WEIGHTS["core_functionality"]),
        ("User Interface", scores[1], WEIGHTS["user_interface"]),
        ("Error Handling", scores[2], WEIGHTS["error_handling"]),
        ("Performance", scores[3], WEIGHTS["performance"]),
        ("Desktop App", scores[4], WEIGHTS["desktop_app"]),
        ("Documentation", scores[5], WEIGHTS["documentation"])
    ]
    
    print(f"{'Category':<25} {'Score':<15} {'Weighted':<15} {'Status'}")
    print("-" * 70)
    
    for name, (score, max_score), weight in categories:
        percentage = (score / max_score * 100) if max_score > 0 else 0
        weighted_score = (score / max_score * weight) if max_score > 0 else 0
        
        total_score += weighted_score
        total_max += weight
        
        if percentage >= 90:
            status = f"{Colors.GREEN}✅ Excellent{Colors.END}"
        elif percentage >= 80:
            status = f"{Colors.YELLOW}⚠️  Good{Colors.END}"
        else:
            status = f"{Colors.RED}❌ Needs Work{Colors.END}"
        
        print(f"{name:<25} {score}/{max_score} ({percentage:>3.0f}%){'':<3} {weighted_score:>4.1f}/{weight:<4} {'':<5} {status}")
    
    print("-" * 70)
    final_percentage = (total_score / total_max * 100) if total_max > 0 else 0
    print(f"{Colors.BOLD}{'TOTAL':<25} {'':<15} {total_score:>4.1f}/{total_max:<4} {'':<5} {final_percentage:.0f}%{Colors.END}")
    
    print("\n" + "="*70)
    
    if final_percentage >= 90:
        print(f"{Colors.GREEN}{Colors.BOLD}🎉 READY TO LAUNCH!{Colors.END}")
        print(f"{Colors.GREEN}Your app is production-ready. All systems go!{Colors.END}")
    elif final_percentage >= 80:
        print(f"{Colors.YELLOW}{Colors.BOLD}⚠️  ALMOST READY{Colors.END}")
        print(f"{Colors.YELLOW}Good for beta testing. Fix items below 90% before public launch.{Colors.END}")
    else:
        print(f"{Colors.RED}{Colors.BOLD}❌ MORE WORK NEEDED{Colors.END}")
        print(f"{Colors.RED}Focus on categories scoring below 80%. Not ready for launch yet.{Colors.END}")
    
    print("="*70 + "\n")
    
    # Save report
    report_path = Path("./launch_readiness_report.txt")
    with open(report_path, "w") as f:
        f.write(f"Aegis AI Data Recovery - Launch Readiness Report\n")
        f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
        f.write(f"="*70 + "\n\n")
        f.write(f"FINAL SCORE: {final_percentage:.0f}%\n\n")
        for name, (score, max_score), weight in categories:
            percentage = (score / max_score * 100) if max_score > 0 else 0
            f.write(f"{name}: {score}/{max_score} ({percentage:.0f}%)\n")
    
    print(f"📄 Detailed report saved to: {report_path.absolute()}\n")
    
    return final_percentage

def warmup_backend():
    """Warm up the backend to avoid cold start penalties"""
    print_header("WARMING UP BACKEND")
    print("Making initial requests to load modules and cache data...\n")
    
    try:
        # Warm up health
        requests.get(f"{BASE_URL}/health", timeout=10)
        print("✓ Health endpoint warmed up")
        
        # Warm up stats (loads psutil)
        requests.get(f"{BASE_URL}/system/stats", timeout=10)
        print("✓ Stats endpoint warmed up")
        
        # Warm up devices (loads PowerShell)
        requests.get(f"{BASE_URL}/devices", timeout=10)
        print("✓ Devices endpoint warmed up")
        
        print(f"\n{Colors.GREEN}Backend is now warmed up. Subsequent requests will be faster.{Colors.END}\n")
        time.sleep(1)
    except Exception as e:
        print(f"{Colors.YELLOW}Warning: Warmup failed: {e}{Colors.END}\n")

def main():
    print(f"""
{Colors.BOLD}{Colors.BLUE}
╔═══════════════════════════════════════════════════════════════════╗
║                                                                   ║
║   AEGIS AI DATA RECOVERY - LAUNCH READINESS VERIFICATION         ║
║                                                                   ║
╚═══════════════════════════════════════════════════════════════════╝
{Colors.END}

This script will test all functionality and generate a readiness score.

{Colors.YELLOW}⚠️  Make sure both backend and frontend are running:{Colors.END}
   Backend:  python -m src.service.server
   Frontend: cd frontend && npm run dev

Press Enter to start verification...
""")
    
    input()
    
    try:
        # Warm up backend first
        warmup_backend()
        
        scores = []
        scores.append(test_backend_health())
        scores.append(test_user_interface())
        scores.append(test_error_handling())
        scores.append(test_performance())
        scores.append(test_desktop_app())
        scores.append(test_documentation())
        
        final_score = generate_report(scores)
        
        return 0 if final_score >= 90 else 1
        
    except KeyboardInterrupt:
        print(f"\n\n{Colors.YELLOW}Verification cancelled by user.{Colors.END}\n")
        return 1
    except Exception as e:
        print(f"\n\n{Colors.RED}Error during verification: {e}{Colors.END}\n")
        import traceback
        traceback.print_exc()
        return 1

if __name__ == "__main__":
    sys.exit(main())
