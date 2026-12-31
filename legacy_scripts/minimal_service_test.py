#!/usr/bin/env python3
"""
Minimal Aegis Recover service for debugging
"""

from fastapi import FastAPI
import uvicorn
import sys
import traceback

app = FastAPI(title="AegisRecover Minimal Service", version="2.0.0")

@app.get("/health")
async def health_check():
    """Health endpoint."""
    return {"status": "ok"}

@app.on_event("startup")
async def startup_event():
    print("Minimal service startup event triggered")
    print("Minimal service startup completed")

@app.on_event("shutdown")
async def shutdown_event():
    print("Minimal service shutdown event triggered")
    print("Minimal service shutdown completed")

def run_minimal_server():
    """Run the minimal service server."""
    print("Starting AegisRecover minimal service on 127.0.0.1:8001")
    print("WARNING: This is a development server. Do not use in production.")
    try:
        uvicorn.run(app, host="127.0.0.1", port=8001)
    except Exception as e:
        print(f"Error running server: {e}")
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    run_minimal_server()