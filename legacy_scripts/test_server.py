"""
Simple test server to verify basic FastAPI functionality
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

app = FastAPI(title="Test Server")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
def root():
    return {"status": "ok", "message": "Test server running"}

@app.get("/devices")
def get_devices():
    return [
        {"device_id": "TEST:0", "path": "test", "size_bytes": 1000, "model": "Test Device"}
    ]

if __name__ == "__main__":
    print("Starting test server on http://localhost:8002")
    uvicorn.run(app, host="0.0.0.0", port=8002)
