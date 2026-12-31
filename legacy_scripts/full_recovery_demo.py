#!/usr/bin/env python3
"""
Full recovery demo showing the complete data recovery workflow
"""

import os
import sys
import json
import tempfile
from pathlib import Path
from datetime import datetime

# Add src to path so we can import our modules
sys.path.insert(0, str(Path(__file__).parent / "src"))

def demonstrate_recovery_process():
    """Demonstrate the complete data recovery process"""
    print("=== AEGIS RECOVER v2.0 - DATA RECOVERY DEMO ===")
    print()
    
    try:
        # Import required modules
        from src.core.fragmenter import extract_fragments_with_features
        from src.core.signature_db import get_signature_db
        from src.core.session import SessionManager, ArtifactEntry
        import uuid
        
        # 1. Simulate session creation
        print("1. Creating recovery session...")
        session_manager = SessionManager("./demo_sessions.db")
        session = session_manager.create_session("./test_recovery", mode="deep")
        print(f"   Session ID: {session.session_id}")
        print(f"   Source: {session.source}")
        print(f"   Mode: {session.mode}")
        print(f"   Started: {session.started_at}")
        print()
        
        # 2. Simulate job creation
        print("2. Creating scanning job...")
        job = session_manager.create_job(session.session_id)
        print(f"   Job ID: {job.job_id}")
        print(f"   State: {job.state}")
        print()
        
        # 3. Scan directory for recoverable files
        print("3. Scanning for recoverable files...")
        scan_dir = "test_recovery"
        
        # Collect all files in directory
        files_to_scan = []
        for root, dirs, files in os.walk(scan_dir):
            for file in files:
                file_path = os.path.join(root, file)
                if os.path.isfile(file_path):
                    files_to_scan.append(file_path)
        
        print(f"   Found {len(files_to_scan)} files to analyze")
        print()
        
        # 4. Process each file and extract artifacts
        print("4. Analyzing files for recoverable artifacts...")
        artifacts_found = 0
        
        for file_path in files_to_scan:
            print(f"   Analyzing: {file_path}")
            
            try:
                # Read file data for analysis
                file_size = os.path.getsize(file_path)
                print(f"     Size: {file_size} bytes")
                
                # Read first part of file for signature detection
                with open(file_path, 'rb') as f:
                    data = f.read(8192)  # Read first 8KB
                
                # Try to identify file type
                sig_db = get_signature_db()
                sig_name, confidence = sig_db.match_signature(data)
                
                if confidence > 0.5:  # Lower threshold for better detection
                    print(f"     Detected: {sig_name} file (confidence: {confidence:.2f})")
                    
                    # Create artifact entry
                    artifact = ArtifactEntry(
                        artifact_id=f"art-{str(uuid.uuid4())[:8]}",
                        file_name=os.path.basename(file_path),
                        mime=sig_name or "unknown",
                        size_bytes=file_size,
                        recovery_score=85,  # Medium-high score
                        ml_confidence=confidence,
                        validators={},
                        hash_b3=""  # Would be calculated in full implementation
                    )
                    
                    # Add artifact to session
                    session_manager.add_artifact(session.session_id, artifact)
                    artifacts_found += 1
                    
                    print(f"     Added to recovery session")
                else:
                    print(f"     No recognized signature (confidence: {confidence:.2f})")
                    
            except Exception as e:
                print(f"     Error: {e}")
            
            print()
        
        # 5. Update job status
        print("5. Updating job status...")
        db_job = session_manager.get_job(job.job_id)
        if db_job:
            db_job.state = "completed"
            db_job.progress = 100.0
            session_manager.update_job(db_job)
            print(f"   Job {job.job_id} marked as completed")
        
        # 6. Update session
        print("6. Finalizing session...")
        db_session = session_manager.get_session(session.session_id)
        if db_session:
            db_session.status = "completed"
            session_manager.update_session(db_session)
            print(f"   Session {session.session_id} marked as completed")
        
        print()
        
        # 7. Generate recovery report
        print("7. Generating recovery report...")
        artifacts = session_manager.get_artifacts(session.session_id)
        
        print(f"   RECOVERY REPORT FOR SESSION {session.session_id}")
        print(f"   {'='*50}")
        print(f"   Source: {session.source}")
        print(f"   Mode: {session.mode}")
        print(f"   Started: {session.started_at}")
        print(f"   Artifacts Found: {len(artifacts)}")
        print()
        
        if artifacts:
            print("   DETECTED ARTIFACTS:")
            print("   -------------------")
            for i, artifact in enumerate(artifacts, 1):
                print(f"   {i}. {artifact.file_name}")
                print(f"      Type: {artifact.mime}")
                print(f"      Size: {artifact.size_bytes} bytes")
                print(f"      Confidence: {artifact.ml_confidence:.2f}")
                print(f"      Recovery Score: {artifact.recovery_score}")
                print()
        else:
            print("   No artifacts were detected during this session.")
            print()
        
        # 8. Show next steps
        print("8. NEXT STEPS:")
        print("   To recover these files, use the 'recover' command:")
        print(f"   aegisrecover recover --session {session.session_id} --out ./recovered_files")
        print()
        
        print("=== DEMO COMPLETE ===")
        print(f"Recovered {len(artifacts)} artifacts from {len(files_to_scan)} files")
        return True
        
    except Exception as e:
        print(f"Demo failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    demonstrate_recovery_process()