@echo off
REM Double-click this file to start FilerFlow (backend + website). Keep the two windows open.
start "FilerFlow backend" powershell -NoExit -Command "cd '%~dp0backend'; .\venv\Scripts\python.exe -m uvicorn app.main:app --reload"
start "FilerFlow website" powershell -NoExit -Command "cd '%~dp0frontend'; npm run dev"
timeout /t 12 /nobreak >nul
start http://localhost:5173
