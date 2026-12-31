#!/usr/bin/env python3

"""
Aegis Recover CLI - Main entry point
"""

import typer
import json
import requests
import os
from typing import Optional
from pathlib import Path
import sys
from src.util.logging_conf import setup_logging, get_logger

# Set up logging
setup_logging()
logger = get_logger(__name__)

def _get_cli_token() -> str:
    """Retrieve bearer token from standard location with fallback."""
    from src.core.paths import get_auth_token_path
    primary = get_auth_token_path()
    if primary.exists():
        try:
            return primary.read_text(encoding="utf-8").strip()
        except Exception:
            pass
    fallback = Path("~/.aegis_token").expanduser()
    if fallback.exists():
        try:
            return fallback.read_text(encoding="utf-8").strip()
        except Exception:
            pass
    from src.util.security import get_or_generate_auth_token
    return get_or_generate_auth_token(primary)

def _cli_headers(token: Optional[str] = None) -> dict:
    tok = token or _get_cli_token()
    return {
        "Authorization": f"Bearer {tok}",
        "Host": "127.0.0.1:8002",
    }

app = typer.Typer(
    name="aegisrecover",
    help="AI-powered data recovery system",
    no_args_is_help=True
)

@app.command()
def discover(
    folder: Path = typer.Option(".", "--folder", "-f", help="Folder to scan for disk images")
):
    """Discover disk images in a folder and report metadata."""
    # Import here to avoid circular imports
    from src.core.device import list_images
    
    try:
        images = list_images(str(folder))
        # Convert to JSON-serializable format
        image_list = [{
            "path": str(img.path),
            "size": img.size,
            "name": img.name,
            "extension": img.extension,
            "created_time": img.created_time,
            "modified_time": img.modified_time
        } for img in images]
        typer.echo(json.dumps(image_list, indent=2))
        sys.exit(0)
    except Exception as e:
        typer.echo(f"Error: {e}", err=True)
        sys.exit(1)

@app.command()
def scan(
    source: str = typer.Option(..., "--source", "-s", help="Source path (image or device)"),
    out: str = typer.Option("./output", "--out", "-o", help="Output directory"),
    mode: str = typer.Option("quick", "--mode", help="Scan mode (quick|deep)"),
    ai: str = typer.Option("on", "--ai", help="AI processing (on|off)"),
    quarantine: bool = typer.Option(True, "--quarantine/--no-quarantine", help="Enable quarantine"),
    enterprise: bool = typer.Option(False, "--enterprise", "-e", help="Enable enterprise features")
):
    """Scan source and create session."""
    logger.info(f"Starting scan of {source}")
    typer.echo(f"Starting scan of {source}")
    typer.echo(f"Output directory: {out}")
    typer.echo(f"Mode: {mode}")
    typer.echo(f"AI: {ai}")
    typer.echo(f"Quarantine: {quarantine}")
    
    if enterprise:
        typer.echo("Enterprise features enabled")
        logger.info("Enterprise features enabled for scan")
    
    # Load authentication token
    token = _get_cli_token()
    
    # Prepare scan request
    scan_data = {
        "source": source,
        "mode": mode,
        "chunk_size": 8192 if enterprise else 4194304,  # Larger chunks for enterprise
        "out_dir": out,
        "ai_enabled": ai.lower() == "on",
        "policy": {"quarantine": quarantine},
        "enterprise_features": enterprise
    }
    
    # Send request to service
    try:
        response = requests.post(
            "http://127.0.0.1:8002/start_scan",
            json=scan_data,
            headers=_cli_headers(token),
            timeout=30.0
        )
        
        if response.status_code == 200:
            result = response.json()
            typer.echo(f"Scan started successfully")
            typer.echo(f"Job ID: {result['job_id']}")
            typer.echo(f"Status: {result['status']}")
            logger.info(f"Scan started successfully with job ID: {result['job_id']}")
        elif response.status_code == 401:
            typer.echo("Error: Authentication failed. Check your token.", err=True)
            logger.error("Authentication failed during scan start")
            raise typer.Exit(1)
        else:
            typer.echo(f"Error: Service returned {response.status_code}: {response.text}", err=True)
            logger.error(f"Service error during scan start: {response.status_code}: {response.text}")
            raise typer.Exit(1)
    except requests.exceptions.ConnectionError:
        typer.echo("Error: Could not connect to service. Is it running?", err=True)
        logger.error("Could not connect to service during scan start")
        raise typer.Exit(1)
    except Exception as e:
        typer.echo(f"Error: {e}", err=True)
        logger.error(f"Unexpected error during scan start: {e}")
        raise typer.Exit(1)

@app.command()
def scan_recycle_bin(
    out: str = typer.Option("./recycle_output", "--out", "-o", help="Output directory"),
    mode: str = typer.Option("quick", "--mode", help="Scan mode (quick|deep)"),
    ai: str = typer.Option("on", "--ai", help="AI processing (on|off)"),
    quarantine: bool = typer.Option(True, "--quarantine/--no-quarantine", help="Enable quarantine")
):
    """Scan the Windows Recycle Bin for recoverable files."""
    typer.echo(f"Starting scan of Recycle Bin")
    typer.echo(f"Output directory: {out}")
    typer.echo(f"Mode: {mode}")
    typer.echo(f"AI: {ai}")
    typer.echo(f"Quarantine: {quarantine}")
    
    # Load authentication token
    token = _get_cli_token()
    
    # Prepare scan request for the recycle bin
    scan_data = {
        "source": "C:\\$Recycle.Bin",  # Special source identifier for Recycle Bin
        "mode": mode,
        "chunk_size": 4194304,  # 4MB default
        "out_dir": out,
        "ai_enabled": ai.lower() == "on",
        "policy": {"quarantine": quarantine}
    }
    
    # Send request to service
    try:
        response = requests.post(
            "http://127.0.0.1:8002/start_scan",
            json=scan_data,
            headers=_cli_headers(token),
            timeout=30.0
        )
        
        if response.status_code == 200:
            result = response.json()
            typer.echo(f"Recycle Bin scan started successfully")
            typer.echo(f"Job ID: {result['job_id']}")
            typer.echo(f"Status: {result['status']}")
        elif response.status_code == 401:
            typer.echo("Error: Authentication failed. Check your token.", err=True)
            raise typer.Exit(1)
        else:
            typer.echo(f"Error: Service returned {response.status_code}: {response.text}", err=True)
            raise typer.Exit(1)
    except requests.exceptions.ConnectionError:
        typer.echo("Error: Could not connect to service. Is it running?", err=True)
        raise typer.Exit(1)
    except Exception as e:
        typer.echo(f"Error: {e}", err=True)
        raise typer.Exit(1)

@app.command()
def recover(
    session: str = typer.Option(..., "--session", "-s", help="Session ID or Job ID"),
    out: str = typer.Option("./recovered", "--out", "-o", help="Output directory for recovered files")
):
    """Export artifacts to output directory."""
    # Load authentication token
    token = _get_cli_token()
    
    # Make request to service to get job status
    try:
        response = requests.get(f"http://127.0.0.1:8002/job/{session}", headers=_cli_headers(token), timeout=10.0)
        if response.status_code == 200:
            job_data = response.json()
            typer.echo(f"Recovering artifacts from session {session} to {out}")
            typer.echo(f"Job status: {job_data['state']}")
            typer.echo(f"Progress: {job_data['progress']*100:.1f}%")
            typer.echo(f"Artifacts found: {job_data['artifacts_found']}")
            
            # Get the actual session ID from job data if this is a job ID
            actual_session_id = job_data.get('session_id', session)
            
            # Create output directory if it doesn't exist
            Path(out).mkdir(parents=True, exist_ok=True)
            
            # Get session manifest from service
            try:
                manifest_response = requests.get(
                    f"http://127.0.0.1:8002/session/{actual_session_id}/manifest",
                    headers=_cli_headers(token),
                    timeout=30.0
                )
                
                if manifest_response.status_code == 200:
                    manifest_data = manifest_response.json()
                    
                    # Create a detailed recovery report
                    report_file = Path(out) / f"recovery_report_{actual_session_id}.txt"
                    with open(report_file, 'w') as f:
                        f.write(f"AEGIS RECOVER v2.0 - RECOVERY REPORT\n")
                        f.write(f"{'='*50}\n\n")
                        f.write(f"Session ID: {actual_session_id}\n")
                        f.write(f"Source: {manifest_data.get('source', 'N/A')}\n")
                        f.write(f"Mode: {manifest_data.get('mode', 'N/A')}\n")
                        f.write(f"Started: {manifest_data.get('started_at', 'N/A')}\n")
                        f.write(f"Completed: {manifest_data.get('ended_at', 'N/A')}\n")
                        f.write(f"Status: {job_data['state']}\n")
                        f.write(f"Progress: {job_data['progress']*100:.1f}%\n")
                        f.write(f"Artifacts Found: {job_data['artifacts_found']}\n\n")
                        
                        # List recovered artifacts
                        f.write("RECOVERED ARTIFACTS:\n")
                        f.write("-" * 20 + "\n")
                        artifacts = manifest_data.get('artifacts', [])
                        if artifacts:
                            for i, artifact in enumerate(artifacts, 1):
                                f.write(f"{i}. {artifact.get('file_name', 'Unknown')} ({artifact.get('size_bytes', 0)} bytes)\n")
                                f.write(f"   Type: {artifact.get('mime', 'Unknown')}\n")
                                f.write(f"   Confidence: {artifact.get('ml_confidence', 0):.2f}\n")
                                f.write(f"   Hash: {artifact.get('hash_b3', 'N/A')[:16]}...\n\n")
                        else:
                            f.write("No artifacts were recovered during this session.\n\n")
                        
                        f.write("NOTE: This is a demonstration report. In a full implementation,\n")
                        f.write("actual recovered files would be downloaded to this directory.\n")
                    
                    typer.echo(f"Recovery completed. Detailed report saved to {report_file}")
                else:
                    # Fallback to simple report if manifest not available
                    recovered_file = Path(out) / f"recovery_summary_{actual_session_id}.txt"
                    with open(recovered_file, 'w') as f:
                        f.write(f"Recovery Summary for Session {actual_session_id}\n")
                        f.write(f"Status: {job_data['state']}\n")
                        f.write(f"Progress: {job_data['progress']*100:.1f}%\n")
                        f.write(f"Artifacts found: {job_data['artifacts_found']}\n")
                        f.write(f"Completed at: {job_data.get('updated_at', 'N/A')}\n")
                    typer.echo(f"Recovery completed. Summary saved to {recovered_file}")
            except Exception as e:
                # Fallback to original simple approach if there are issues
                recovered_file = Path(out) / f"recovered_from_{actual_session_id}.txt"
                with open(recovered_file, 'w') as f:
                    f.write(f"Recovery completed for session {actual_session_id}\n")
                    f.write(f"Job status: {job_data['state']}\n")
                    f.write(f"Progress: {job_data['progress']*100:.1f}%\n")
                    f.write(f"Artifacts found: {job_data['artifacts_found']}\n")
                    f.write(f"Scan completed at: {job_data.get('updated_at', 'N/A')}\n")
                typer.echo(f"Recovery completed. Results saved to {recovered_file}")
        elif response.status_code == 401:
            typer.echo("Error: Authentication failed. Check your token.", err=True)
            raise typer.Exit(1)
        else:
            typer.echo(f"Error: Service returned {response.status_code}: {response.text}", err=True)
            raise typer.Exit(1)
    except requests.exceptions.ConnectionError:
        typer.echo("Error: Could not connect to service. Is it running?", err=True)
        raise typer.Exit(1)

@app.command()
def report(
    session: str = typer.Option(..., "--session", "-s", help="Session ID"),
    format: str = typer.Option("json", "--format", help="Report format (json|txt|pdf|html)"),
    output: str = typer.Option(None, "--output", "-o", help="Output file path")
):
    """Create recovery report."""
    if output is None:
        output = f"report.{format}"
    
    typer.echo(f"Generating {format} report for session {session}")
    typer.echo(f"Output file: {output}")
    
    # Load authentication token
    token = _get_cli_token()
    
    # Get session manifest from service
    try:
        response = requests.get(
            f"http://127.0.0.1:8002/session/{session}/manifest",
            headers=_cli_headers(token),
            timeout=30.0
        )
        
        if response.status_code == 200:
            manifest_data = response.json()
            
            # Generate report based on format
            if format.lower() == "json":
                import json
                with open(output, 'w') as f:
                    json.dump(manifest_data, f, indent=2)
            elif format.lower() == "txt":
                # Create detailed text report
                with open(output, 'w') as f:
                    f.write(f"AEGIS RECOVER v2.0 - DETAILED REPORT\n")
                    f.write(f"{'='*50}\n\n")
                    f.write(f"Session ID: {manifest_data.get('session_id', 'N/A')}\n")
                    f.write(f"Source: {manifest_data.get('source', 'N/A')}\n")
                    f.write(f"Mode: {manifest_data.get('mode', 'N/A')}\n")
                    f.write(f"Started: {manifest_data.get('started_at', 'N/A')}\n")
                    f.write(f"Completed: {manifest_data.get('ended_at', 'N/A')}\n")
                    f.write(f"Artifacts Found: {len(manifest_data.get('artifacts', []))}\n\n")
                    
                    # List recovered artifacts
                    f.write("RECOVERED ARTIFACTS:\n")
                    f.write("-" * 20 + "\n")
                    artifacts = manifest_data.get('artifacts', [])
                    if artifacts:
                        for i, artifact in enumerate(artifacts, 1):
                            f.write(f"{i}. {artifact.get('file_name', 'Unknown')} ({artifact.get('size_bytes', 0)} bytes)\n")
                            f.write(f"   Type: {artifact.get('mime', 'Unknown')}\n")
                            f.write(f"   Confidence: {artifact.get('ml_confidence', 0):.2f}\n")
                            f.write(f"   Hash: {artifact.get('hash_b3', 'N/A')[:16]}...\n\n")
                    else:
                        f.write("No artifacts were recovered during this session.\n\n")
            elif format.lower() == "html":
                # Create HTML report
                with open(output, 'w') as f:
                    f.write("<!DOCTYPE html>\n")
                    f.write("<html>\n<head>\n")
                    f.write("<title>Aegis Recover Report</title>\n")
                    f.write("<style>\n")
                    f.write("body { font-family: Arial, sans-serif; margin: 20px; }\n")
                    f.write("h1 { color: #2c3e50; }\n")
                    f.write("table { border-collapse: collapse; width: 100%; }\n")
                    f.write("th, td { border: 1px solid #ddd; padding: 8px; text-align: left; }\n")
                    f.write("th { background-color: #f2f2f2; }\n")
                    f.write(".artifact { margin-bottom: 20px; }\n")
                    f.write("</style>\n")
                    f.write("</head>\n<body>\n")
                    f.write(f"<h1>AEGIS RECOVER v2.0 - DETAILED REPORT</h1>\n")
                    f.write(f"<p><strong>Session ID:</strong> {manifest_data.get('session_id', 'N/A')}</p>\n")
                    f.write(f"<p><strong>Source:</strong> {manifest_data.get('source', 'N/A')}</p>\n")
                    f.write(f"<p><strong>Mode:</strong> {manifest_data.get('mode', 'N/A')}</p>\n")
                    f.write(f"<p><strong>Started:</strong> {manifest_data.get('started_at', 'N/A')}</p>\n")
                    f.write(f"<p><strong>Completed:</strong> {manifest_data.get('ended_at', 'N/A')}</p>\n")
                    f.write(f"<p><strong>Artifacts Found:</strong> {len(manifest_data.get('artifacts', []))}</p>\n")
                    
                    # List recovered artifacts
                    f.write("<h2>RECOVERED ARTIFACTS</h2>\n")
                    artifacts = manifest_data.get('artifacts', [])
                    if artifacts:
                        f.write("<table>\n")
                        f.write("<tr><th>#</th><th>File Name</th><th>Type</th><th>Size</th><th>Confidence</th><th>Hash</th></tr>\n")
                        for i, artifact in enumerate(artifacts, 1):
                            f.write(f"<tr>")
                            f.write(f"<td>{i}</td>")
                            f.write(f"<td>{artifact.get('file_name', 'Unknown')}</td>")
                            f.write(f"<td>{artifact.get('mime', 'Unknown')}</td>")
                            f.write(f"<td>{artifact.get('size_bytes', 0)} bytes</td>")
                            f.write(f"<td>{artifact.get('ml_confidence', 0):.2f}</td>")
                            f.write(f"<td>{artifact.get('hash_b3', 'N/A')[:16]}...</td>")
                            f.write(f"</tr>\n")
                        f.write("</table>\n")
                    else:
                        f.write("<p>No artifacts were recovered during this session.</p>\n")
                    
                    f.write("</body>\n</html>\n")
                typer.echo("HTML report generated successfully.")
            elif format.lower() == "pdf":
                # For PDF, create a simple text file as placeholder
                # In a full implementation, this would use a PDF library
                with open(output.replace('.pdf', '.txt'), 'w') as f:
                    f.write(f"AEGIS RECOVER v2.0 - PDF REPORT (Text Format)\n")
                    f.write(f"{'='*50}\n\n")
                    f.write("Note: PDF generation requires additional libraries.\n")
                    f.write("This is a placeholder text report.\n\n")
                    f.write(f"Session ID: {manifest_data.get('session_id', 'N/A')}\n")
                    f.write(f"Source: {manifest_data.get('source', 'N/A')}\n")
                    f.write(f"Artifacts Found: {len(manifest_data.get('artifacts', []))}\n")
                typer.echo("Note: PDF format requires additional libraries. Generated text report instead.")
            
            typer.echo(f"Report generated successfully: {output}")
        else:
            typer.echo(f"Error: Service returned {response.status_code}: {response.text}", err=True)
            raise typer.Exit(1)
    except requests.exceptions.ConnectionError:
        typer.echo("Error: Could not connect to service. Is it running?", err=True)
        raise typer.Exit(1)
    except Exception as e:
        typer.echo(f"Error generating report: {e}", err=True)
        raise typer.Exit(1)

@app.command()
def service(
    action: str = typer.Argument(..., help="Action to perform (install|start|stop|status)"),
    enterprise: bool = typer.Option(False, "--enterprise", "-e", help="Enable enterprise features")
):
    """Manage local service."""
    if action == "install":
        typer.echo("Installing AegisRecover service (requires admin)")
        # Import and run installer
        from src.service.installer import install_service
        install_service(enterprise=enterprise)
    elif action == "start":
        typer.echo("Starting AegisRecover service")
        # Implement service start
        import subprocess
        import os
        try:
            # Start the service in the background
            service_process = subprocess.Popen(
                [sys.executable, "run_service.py"],
                cwd=os.getcwd(),
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )
            typer.echo(f"Service started with PID {service_process.pid}")
        except Exception as e:
            typer.echo(f"Error starting service: {e}", err=True)
            raise typer.Exit(1)
    elif action == "stop":
        typer.echo("Stopping AegisRecover service")
        # Implement service stop
        import subprocess
        try:
            # Kill any running Python processes with run_service.py
            if os.name == 'nt':  # Windows
                subprocess.run(["taskkill", "/f", "/im", "python.exe"], 
                             capture_output=True, text=True)
            else:  # Unix-like
                subprocess.run(["pkill", "-f", "run_service.py"], 
                             capture_output=True, text=True)
            typer.echo("Service stopped")
        except Exception as e:
            typer.echo(f"Error stopping service: {e}", err=True)
            raise typer.Exit(1)
    elif action == "status":
        typer.echo("Checking AegisRecover service status")
        # Try to connect to the health endpoint
        try:
            response = requests.get("http://127.0.0.1:8002/health", timeout=5.0)
            if response.status_code == 200:
                data = response.json()
                typer.echo(f"Service is running (uptime: {data['uptime']} seconds)")
            else:
                typer.echo("Service is not responding")
        except requests.exceptions.ConnectionError:
            typer.echo("Service is not running")
    else:
        typer.echo(f"Unknown action: {action}", err=True)
        sys.exit(1)

@app.command()
def status(
    session: str = typer.Option(..., "--session", "-s", help="Session ID or Job ID")
):
    """Get detailed status of a scanning session."""
    # Load authentication token
    token = _get_cli_token()
    
    # Make request to service to get job status
    try:
        response = requests.get(f"http://127.0.0.1:8002/job/{session}", headers=_cli_headers(token), timeout=10.0)
        if response.status_code == 200:
            job_data = response.json()
            typer.echo(f"Session Status for {session}")
            typer.echo(f"{'='*40}")
            typer.echo(f"Job ID: {job_data.get('job_id', 'N/A')}")
            typer.echo(f"Session ID: {job_data.get('session_id', 'N/A')}")
            typer.echo(f"State: {job_data.get('state', 'N/A')}")
            typer.echo(f"Progress: {job_data.get('progress', 0)*100:.1f}%")
            typer.echo(f"Artifacts Found: {job_data.get('artifacts_found', 0)}")
            typer.echo(f"Scanned Sectors: {job_data.get('scanned_sectors', 0)}")
            typer.echo(f"Created: {job_data.get('created_at', 'N/A')}")
            typer.echo(f"Last Updated: {job_data.get('updated_at', 'N/A')}")
            
            # Show errors if any
            errors = job_data.get('errors', [])
            if errors:
                typer.echo(f"\nErrors ({len(errors)}):")
                for error in errors:
                    typer.echo(f"  - {error}")
        elif response.status_code == 401:
            typer.echo("Error: Authentication failed. Check your token.", err=True)
            raise typer.Exit(1)
        elif response.status_code == 404:
            typer.echo(f"Error: Session {session} not found.", err=True)
            raise typer.Exit(1)
        else:
            typer.echo(f"Error: Service returned {response.status_code}: {response.text}", err=True)
            raise typer.Exit(1)
    except requests.exceptions.ConnectionError:
        typer.echo("Error: Could not connect to service. Is it running?", err=True)
        raise typer.Exit(1)
    except Exception as e:
        typer.echo(f"Error retrieving status: {e}", err=True)
        raise typer.Exit(1)

@app.command()
def cancel(
    job: str = typer.Option(..., "--job", "-j", help="Job ID to cancel")
):
    """Cancel a running job."""
    # Load authentication token
    token = _get_cli_token()
    
    # Make request to service to cancel job
    try:
        response = requests.post(f"http://127.0.0.1:8002/job/{job}/cancel", headers=_cli_headers(token), timeout=10.0)
        if response.status_code == 200:
            result = response.json()
            typer.echo(f"Job {job} cancelled successfully.")
            typer.echo(f"Status: {result.get('status', 'N/A')}")
        elif response.status_code == 401:
            typer.echo("Error: Authentication failed. Check your token.", err=True)
            raise typer.Exit(1)
        elif response.status_code == 404:
            typer.echo(f"Error: Job {job} not found.", err=True)
            raise typer.Exit(1)
        else:
            typer.echo(f"Error: Service returned {response.status_code}: {response.text}", err=True)
            raise typer.Exit(1)
    except requests.exceptions.ConnectionError:
        typer.echo("Error: Could not connect to service. Is it running?", err=True)
        raise typer.Exit(1)
    except Exception as e:
        typer.echo(f"Error cancelling job: {e}", err=True)
        raise typer.Exit(1)

@app.command()
def devices():
    """List available devices for scanning."""
    # Load authentication token
    token = _get_cli_token()
    
    # Make request to service to get devices
    try:
        response = requests.get("http://127.0.0.1:8002/devices", headers=_cli_headers(token), timeout=10.0)
        if response.status_code == 200:
            devices = response.json()
            typer.echo("Available Devices:")
            typer.echo(f"{'='*50}")
            if devices:
                for device in devices:
                    typer.echo(f"Device ID: {device.get('device_id', 'N/A')}")
                    typer.echo(f"  Path: {device.get('path', 'N/A')}")
                    typer.echo(f"  Size: {device.get('size_bytes', 0)} bytes")
                    typer.echo("")
            else:
                typer.echo("No devices found.")
        elif response.status_code == 401:
            typer.echo("Error: Authentication failed. Check your token.", err=True)
            raise typer.Exit(1)
        else:
            typer.echo(f"Error: Service returned {response.status_code}: {response.text}", err=True)
            raise typer.Exit(1)
    except requests.exceptions.ConnectionError:
        typer.echo("Error: Could not connect to service. Is it running?", err=True)
        raise typer.Exit(1)
    except Exception as e:
        typer.echo(f"Error retrieving devices: {e}", err=True)
        raise typer.Exit(1)

@app.command()
def monitor():
    """Monitor system performance and metrics."""
    typer.echo("Monitoring AegisRecover system...")
    
    # Try to connect to the metrics endpoint
    try:
        response = requests.get("http://127.0.0.1:8002/metrics", headers=_cli_headers(), timeout=10.0)
        if response.status_code == 200:
            typer.echo("System metrics:")
            typer.echo(response.text[:1000] + "..." if len(response.text) > 1000 else response.text)
        else:
            typer.echo("Metrics endpoint not available")
    except requests.exceptions.ConnectionError:
        typer.echo("Error: Could not connect to service. Is it running?", err=True)
        raise typer.Exit(1)
    except Exception as e:
        typer.echo(f"Error retrieving metrics: {e}", err=True)
        raise typer.Exit(1)

@app.command()
def audit_log(
    lines: int = typer.Option(10, "--lines", "-n", help="Number of lines to show"),
    follow: bool = typer.Option(False, "--follow", "-f", help="Follow log output")
):
    """View audit logs."""
    audit_log_file = Path("~/.aegisrecover/logs/audit.log").expanduser()
    
    if not audit_log_file.exists():
        typer.echo("Audit log file not found", err=True)
        raise typer.Exit(1)
    
    try:
        if follow:
            # Follow the log file (simplified implementation)
            with open(audit_log_file, 'r') as f:
                # Go to the end of the file
                f.seek(0, 2)
                while True:
                    line = f.readline()
                    if line:
                        typer.echo(line.strip())
                    else:
                        import time
                        time.sleep(1)
        else:
            # Show last N lines
            with open(audit_log_file, 'r') as f:
                lines_list = f.readlines()
                start_idx = max(0, len(lines_list) - lines)
                for line in lines_list[start_idx:]:
                    typer.echo(line.strip())
    except Exception as e:
        typer.echo(f"Error reading audit log: {e}", err=True)
        raise typer.Exit(1)

@app.command(name="service")
def service_cmd(
    action: str = typer.Argument(..., help="Action to perform: install, uninstall, start, stop, status")
):
    """Manage the AegisRecover privileged Windows service."""
    from src.service.windows_service import handle_service_command
    res = handle_service_command(action.lower())
    typer.echo(json.dumps(res, indent=2))

@app.command(name="verify-case")
def verify_case_cmd(
    case_dir: Path = typer.Argument(..., help="Path to forensic case directory containing manifest and audit logs")
):
    """Independently verify forensic case integrity, audit chain, and artifact hashes."""
    from tools.aegis_verify import verify_case
    code = verify_case(str(case_dir))
    if code != 0:
        raise typer.Exit(code)

def main():
    app()

if __name__ == "__main__":
    main()