#!/usr/bin/env python3
"""
Direct recovery script that works with the session manager directly
"""

import os
import sys
from pathlib import Path

# Add src to path so we can import our modules
sys.path.insert(0, str(Path(__file__).parent / "src"))

def recover_artifacts(session_id, output_dir):
    """Recover artifacts from a session directly"""
    print(f"Recovering artifacts from session {session_id} to {output_dir}")
    
    try:
        # Import required modules
        from src.core.session import SessionManager
        
        # Initialize session manager
        session_manager = SessionManager("./service_sessions.db")
        
        # Get session
        session = session_manager.get_session(session_id)
        if not session:
            print(f"Session {session_id} not found")
            return False
        
        print(f"Session source: {session.source}")
        print(f"Session mode: {session.mode}")
        print(f"Session status: {session.status}")
        print()
        
        # Get artifacts from session
        artifacts = session_manager.get_artifacts(session_id)
        
        if not artifacts:
            print("No artifacts found in this session.")
            return False
        
        print(f"Found {len(artifacts)} artifacts to recover:")
        
        # Create recovery directory
        os.makedirs(output_dir, exist_ok=True)
        
        # Recover each artifact
        recovered_count = 0
        for artifact in artifacts:
            print(f"  {artifact.file_name} ({artifact.mime}, {artifact.size_bytes} bytes)")
            
            # Create a recovered file with metadata
            recovered_file_path = os.path.join(output_dir, artifact.file_name)
            
            # In a real implementation, we would actually recover the file data here
            # For this demo, we'll just create placeholder files with metadata
            with open(recovered_file_path, 'w') as f:
                f.write(f"# AEGIS RECOVER v2.0 - RECOVERED FILE\n")
                f.write(f"# Original filename: {artifact.file_name}\n")
                f.write(f"# File type: {artifact.mime}\n")
                f.write(f"# Size: {artifact.size_bytes} bytes\n")
                f.write(f"# Recovery confidence: {artifact.ml_confidence:.2f}\n")
                f.write(f"# Recovery score: {artifact.recovery_score}\n")
                f.write(f"\n")
                f.write("# This is a placeholder file demonstrating the recovery process.\n")
                f.write("# In a full implementation, this would contain the actual recovered data.\n")
            
            recovered_count += 1
        
        # Create recovery report
        report_file = os.path.join(output_dir, f"recovery_report_{session_id}.txt")
        with open(report_file, 'w') as f:
            f.write("AEGIS RECOVER v2.0 - RECOVERY REPORT\n")
            f.write("=" * 50 + "\n\n")
            f.write(f"Session ID: {session_id}\n")
            f.write(f"Source: {session.source}\n")
            f.write(f"Mode: {session.mode}\n")
            f.write(f"Status: {session.status}\n\n")
            f.write(f"Files Recovered: {recovered_count}\n\n")
            
            f.write("RECOVERED FILES:\n")
            f.write("-" * 20 + "\n")
            for artifact in artifacts:
                f.write(f"- {artifact.file_name} ({artifact.mime})\n")
                f.write(f"  Size: {artifact.size_bytes} bytes\n")
                f.write(f"  Confidence: {artifact.ml_confidence:.2f}\n")
                f.write(f"  Recovery Score: {artifact.recovery_score}\n\n")
            
            f.write("NOTE: This is a demonstration. In a full implementation,\n")
            f.write("actual file data would be recovered rather than placeholder files.\n")
        
        print(f"\nRecovery completed. {recovered_count} files recovered.")
        print(f"Recovery report saved to: {report_file}")
        return True
        
    except Exception as e:
        print(f"Recovery failed: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python direct_recovery.py <session_id> <output_dir>")
        sys.exit(1)
    
    session_id = sys.argv[1]
    output_dir = sys.argv[2]
    
    recover_artifacts(session_id, output_dir)