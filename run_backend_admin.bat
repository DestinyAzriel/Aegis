@echo off
cd /d "D:\Aegis Al first data recovery system"
python -m uvicorn src.service.server:app --host 127.0.0.1 --port 8002
