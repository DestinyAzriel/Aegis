    #!/usr/bin/env python3
"""
Test Aegis Recover service for debugging
"""

from fastapi import FastAPI, HTTPException, Request
from typing import List, Dict, Any
import uvicorn
import time
import os

# Import our core modules
from src.core.session import SessionManager

app = FastAPI(title="AegisRecover Test Service", version="2.0.0")

# Security: Bind to localhost only
HOST = "127.0.0.1"
PORT = 8000

# Token for authentication
AUTH_TOKEN = None

# In-memory job tracking (for active jobs)
active_jobs: Dict[str, Dict[str, Any]] = {}

# Data models
class DeviceInfo:
    def __init__(self, device_id: str, path: str, size_bytes: int):
        self.device_id = device_id
        self.path = path
        self.size_bytes = size_bytes

# Load token immediately when module is imported
def load_auth_token():
    """Load authentication token from environment or file."""
    global AUTH_TOKEN
    
    # Load token from environment
    AUTH_TOKEN = os.environ.get("AEGIS_TOKEN")
    
    # If no environment token, try to load from file
    if not AUTH_TOKEN:
        from pathlib import Path
        token_file = Path("~/.aegis_token").expanduser()
        if token_file.exists():
            try:
                with open(token_file, 'r') as f:
                    AUTH_TOKEN = f.read().strip()
                print(f"Loaded auth token from file: {token_file}")
            except Exception as e:
                print(f"Warning: Could not load token from file: {e}")
    
    # If still no token, generate a new one
    if not AUTH_TOKEN:
        import secrets
        AUTH_TOKEN = secrets.token_urlsafe(32)
        print(f"Generated new auth token: {AUTH_TOKEN}")
    
    print(f"Service auth token: {AUTH_TOKEN}")

# Load the token when the module is imported
load_auth_token()

# Use real session manager
session_manager = SessionManager("./test_service_sessions.db")

@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    # Skip authentication for health endpoint
    if request.url.path == "/health":
        response = await call_next(request)
        return response
    
    # Log the request for debugging
    print(f"Request to {request.url.path} with headers: {dict(request.headers)}")
    
    # Check for auth token
    auth_header = request.headers.get("X-Aegis-Token")
    # If AUTH_TOKEN is not set, skip authentication (development mode)
    # But if it is set, validate the header
    if AUTH_TOKEN and (not auth_header or auth_header != AUTH_TOKEN):
        print(f"Auth failed: expected {AUTH_TOKEN}, got {auth_header}")
        raise HTTPException(status_code=401, detail="Unauthorized")
    
    response = await call_next(request)
    return response

@app.get("/health")
async def health_check():
    """Health endpoint."""
    return {"status": "ok"}

@app.get("/devices")
async def list_devices():
    """List raw devices."""
    # Import device listing functionality
    try:
        from src.core.device import list_devices_admin
        devices = list_devices_admin()
        device_list = []
        
        for i, device in enumerate(devices):
            device_list.append({
                "device_id": f"PHYS:{i}",
                "path": device.path,
                "size_bytes": device.size
            })
        
        return device_list
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to list devices: {str(e)}")

@app.on_event("startup")
async def startup_event():
    print("Test service startup event triggered")
    print("Test service startup completed")

@app.on_event("shutdown")
async def shutdown_event():
    print("Test service shutdown event triggered")
    print("Test service shutdown completed")

def run_test_server():
    """Run the test service server."""
    print("Starting AegisRecover test service on 127.0.0.1:8000")
    print("WARNING: This is a development server. Do not use in production.")
    uvicorn.run(app, host=HOST, port=PORT)

if __name__ == "__main__":
    run_test_server()