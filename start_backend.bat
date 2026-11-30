@echo off
rem ============================================================
rem  SeaSpill Sentinel - backend starter (Windows / XAMPP)
rem  Launches the FastAPI backend on http://127.0.0.1:8000
rem  and keeps the console open so logs stay visible.
rem  Double-click this file whenever the dashboard shows
rem  "ERR_CONNECTION_REFUSED" while logging in.
rem ============================================================
cd /d "%~dp0"
python -m uvicorn backend.main:app --port 8000
pause