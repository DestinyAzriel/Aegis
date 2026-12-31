"""
Enhanced server with WebSocket support for real-time updates
"""

from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict
import uvicorn
import asyncio
import uuid
import time
from datetime import datetime

app = FastAPI(title="Aegis AI Data Recovery", version="2.0.0")

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:5174", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# WebSocket connection manager
class ConnectionManager:
    def __init__(self):
        self.active_connections: Dict[str, WebSocket] = {}

    async def connect(self, websocket: WebSocket, client_id: str):
        await websocket.accept()
        self.active_connections[client_id] = websocket
        print(f"Client {client_id} connected. Total connections: {len(self.active_connections)}")

    def disconnect(self, client_id: str):
        if client_id in self.active_connections:
            del self.active_connections[client_id]
            print(f"Client {client_id} disconnected. Total connections: {len(self.active_connections)}")

    async def send_personal_message(self, message: dict, client_id: str):
        if client_id in self.active_connections:
            try:
                await self.active_connections[client_id].send_json(message)
            except Exception as e:
                print(f"Error sending to {client_id}: {e}")
                self.disconnect(client_id)

    async def broadcast(self, message: dict):
        disconnected = []
        for client_id, connection in self.active_connections.items():
            try:
                await connection.send_json(message)
            except Exception as e:
                print(f"Error broadcasting to {client_id}: {e}")
                disconnected.append(client_id)
        
        for client_id in disconnected:
            self.disconnect(client_id)

manager = ConnectionManager()

# Active jobs storage
active_jobs: Dict[str, dict] = {}

# Models
class ScanRequest(BaseModel):
    source: str
    mode: str = "deep"
    preset: Optional[str] = None  # quick, deep, photo, document, video, audio, all
    chunk_size: int = 1048576
    out_dir: str = "./recovered"
    ai_enabled: bool = True

# Scan presets configuration
SCAN_PRESETS = {
    "quick": {
        "name": "Quick Scan",
        "description": "Fast scan for common file types",
        "file_types": ["jpeg", "jpg", "png", "pdf", "docx", "xlsx", "mp4", "mp3"],
        "deep_scan": False,
        "ai_enabled": False,
        "icon": "⚡"
    },
    "deep": {
        "name": "Deep Scan",
        "description": "Thorough analysis of all sectors",
        "file_types": "all",
        "deep_scan": True,
        "ai_enabled": True,
        "icon": "🔬"
    },
    "photo": {
        "name": "Photo Recovery",
        "description": "Images and graphics only",
        "file_types": ["jpeg", "jpg", "png", "gif", "bmp", "tiff", "raw", "cr2", "nef"],
        "deep_scan": True,
        "ai_enabled": True,
        "icon": "📷"
    },
    "document": {
        "name": "Document Recovery",
        "description": "Office files and PDFs",
        "file_types": ["pdf", "docx", "doc", "xlsx", "xls", "pptx", "ppt", "txt", "rtf"],
        "deep_scan": True,
        "ai_enabled": False,
        "icon": "📄"
    },
    "video": {
        "name": "Video Recovery",
        "description": "Video files of all formats",
        "file_types": ["mp4", "avi", "mkv", "mov", "wmv", "flv", "webm", "m4v", "mpg"],
        "deep_scan": True,
        "ai_enabled": True,
        "icon": "🎬"
    },
    "audio": {
        "name": "Audio Recovery",
        "description": "Music and audio files",
        "file_types": ["mp3", "wav", "flac", "aac", "ogg", "m4a", "wma", "opus"],
        "deep_scan": True,
        "ai_enabled": False,
        "icon": "🎵"
    },
    "all": {
        "name": "All Files",
        "description": "Recover everything possible",
        "file_types": "all",
        "deep_scan": True,
        "ai_enabled": True,
        "icon": "💾"
    }
}

# Endpoints
@app.get("/health")
def health():
    return {"status": "ok", "version": "2.0.0", "websocket": "enabled"}

@app.get("/scan-presets")
def get_scan_presets():
    """Get available scan presets"""
    return SCAN_PRESETS

@app.get("/devices")
def get_devices():
    """Get real devices"""
    try:
        from src.core.device import list_devices_admin
        
        devices = list_devices_admin()
        
        return [
            {
                "device_id": f"PHYS:{i}",
                "path": device.path,
                "size_bytes": device.size,
                "model": device.model or "Unknown",
                "serial": device.serial or "",
                "interface": device.interface or ""
            }
            for i, device in enumerate(devices)
        ]
    except Exception as e:
        print(f"Device enumeration error: {e}")
        return [
            {
                "device_id": "PHYS:0",
                "path": "\\\\.\\PHYSICALDRIVE0",
                "size_bytes": 512000000000,
                "model": "System Drive",
                "serial": "",
                "interface": "SATA"
            }
        ]

@app.get("/device/{device_id}/partition_map")
def get_partition_map(device_id: str):
    """Get partition map"""
    try:
        from src.core.partition import get_partition_map as parse_partitions
        
        if device_id.startswith("PHYS:"):
            idx = device_id.split(":")[1]
            path = f"\\\\.\\PhysicalDrive{idx}"
        else:
            raise HTTPException(status_code=400, detail="Invalid device ID")
        
        result = parse_partitions(path)
        result["device_id"] = device_id
        return result
    except PermissionError:
        return {
            "device_id": device_id,
            "type": "Unknown",
            "error": "Administrator privileges required",
            "partitions": []
        }
    except Exception as e:
        return {
            "device_id": device_id,
            "type": "Mock",
            "error": str(e),
            "partitions": []
        }

@app.post("/start_scan")
async def start_scan(request: ScanRequest):
    """Start a recovery scan with real-time updates"""
    job_id = f"job-{uuid.uuid4().hex[:8]}"
    session_id = f"sess-{uuid.uuid4().hex[:8]}"
    
    # Get preset configuration
    preset_config = SCAN_PRESETS.get(request.preset or "deep", SCAN_PRESETS["deep"])
    
    # Create job
    active_jobs[job_id] = {
        "job_id": job_id,
        "session_id": session_id,
        "source": request.source,
        "preset": request.preset or "deep",
        "preset_name": preset_config["name"],
        "state": "queued",
        "progress": 0.0,
        "artifacts_found": 0,
        "scanned_sectors": 0,
        "current_file": None,
        "start_time": time.time(),
        "estimated_time_remaining": None,
        "file_types": preset_config["file_types"],
        "artifacts": []
    }
    
    # Start background scan simulation
    asyncio.create_task(simulate_scan(job_id))
    
    return {
        "job_id": job_id,
        "session_id": session_id,
        "status": "queued",
        "preset": preset_config["name"],
        "message": f"Scan started for {request.source}"
    }

async def simulate_scan(job_id: str):
    """Simulate a scan with real-time progress updates"""
    job = active_jobs[job_id]
    job["state"] = "running"
    
    # Simulate file types based on preset
    file_types = ["jpeg", "png", "pdf", "docx", "mp4", "mp3", "avi", "wav"]
    
    try:
        for i in range(100):
            await asyncio.sleep(0.5)  # Simulate work
            
            # Update progress
            job["progress"] = (i + 1)
            job["scanned_sectors"] = (i + 1) * 10000
            
            # Simulate finding artifacts
            if i % 10 == 0 and i > 0:
                file_type = file_types[i // 10 % len(file_types)]
                artifact = {
                    "id": f"art-{uuid.uuid4().hex[:8]}",
                    "file_name": f"recovered_{i}.{file_type}",
                    "file_type": file_type,
                    "size": 1024 * (i + 1),
                    "confidence": 0.85 + (i % 10) * 0.01,
                    "found_at": time.time()
                }
                job["artifacts"].append(artifact)
                job["artifacts_found"] = len(job["artifacts"])
                
                # Send artifact discovery notification
                await manager.broadcast({
                    "type": "artifact_found",
                    "job_id": job_id,
                    "artifact": artifact
                })
            
            # Calculate ETA
            elapsed = time.time() - job["start_time"]
            if job["progress"] > 0:
                total_estimated = (elapsed / job["progress"]) * 100
                job["estimated_time_remaining"] = max(0, total_estimated - elapsed)
            
            # Send progress update
            await manager.broadcast({
                "type": "progress",
                "job_id": job_id,
                "progress": job["progress"],
                "artifacts_found": job["artifacts_found"],
                "scanned_sectors": job["scanned_sectors"],
                "estimated_time_remaining": job["estimated_time_remaining"]
            })
        
        # Complete
        job["state"] = "completed"
        job["progress"] = 100.0
        
        await manager.broadcast({
            "type": "completed",
            "job_id": job_id,
            "artifacts_found": job["artifacts_found"],
            "total_time": time.time() - job["start_time"]
        })
        
    except Exception as e:
        job["state"] = "failed"
        job["error"] = str(e)
        
        await manager.broadcast({
            "type": "error",
            "job_id": job_id,
            "error": str(e)
        })

@app.get("/job/{job_id}")
def get_job_status(job_id: str):
    """Get job status"""
    if job_id not in active_jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    
    return active_jobs[job_id]

@app.websocket("/ws/{client_id}")
async def websocket_endpoint(websocket: WebSocket, client_id: str):
    """WebSocket endpoint for real-time updates"""
    await manager.connect(websocket, client_id)
    
    try:
        # Send initial connection message
        await manager.send_personal_message({
            "type": "connected",
            "client_id": client_id,
            "message": "Connected to Aegis AI Data Recovery"
        }, client_id)
        
        # Keep connection alive and listen for messages
        while True:
            data = await websocket.receive_text()
            # Echo back for heartbeat
            await manager.send_personal_message({
                "type": "pong",
                "timestamp": time.time()
            }, client_id)
            
    except WebSocketDisconnect:
        manager.disconnect(client_id)
    except Exception as e:
        print(f"WebSocket error for {client_id}: {e}")
        manager.disconnect(client_id)

if __name__ == "__main__":
    print("=" * 80)
    print("AEGIS AI DATA RECOVERY - Enhanced Server with WebSocket")
    print("=" * 80)
    print("Server: http://localhost:8002")
    print("WebSocket: ws://localhost:8002/ws/{client_id}")
    print("Frontend: http://localhost:5173")
    print("=" * 80)
    print("\nFeatures:")
    print("  ✓ Real-time progress updates")
    print("  ✓ Live artifact discovery notifications")
    print("  ✓ Scan presets (Quick, Deep, Photo, Document, Video, Audio, All)")
    print("  ✓ WebSocket support")
    print("=" * 80)
    
    uvicorn.run(app, host="0.0.0.0", port=8002, log_level="info")
