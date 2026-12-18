# Starts the backend (port 8000) and the frontend (port 5173) in two windows. PostgreSQL must already be running.
$root = Split-Path -Parent $PSScriptRoot
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\backend'; & '$root\.venv\Scripts\python.exe' -m uvicorn app.main:app --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$root\frontend'; npm run dev -- --host 127.0.0.1"
Write-Host "Open http://127.0.0.1:5173 once both windows say they are ready."
