param(
  [string]$Mode = "backend"
)

$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot\..
$env:PYTHONPATH = (Get-Location).Path

if ($Mode -eq "ollama") {
  & "D:\Ollama\app\ollama.exe" serve
}
elseif ($Mode -eq "backend") {
  # No --reload for demo stability. Logs and UI file changes can trigger reloads/timeouts.
  .\.venv\Scripts\python.exe -m uvicorn app.api.main:app --host 127.0.0.1 --port 8000
}
elseif ($Mode -eq "backend-dev") {
  # Development-only reload. Watches only app/ so UI/log changes do not restart backend.
  .\.venv\Scripts\python.exe -m uvicorn app.api.main:app --reload --reload-dir app --host 127.0.0.1 --port 8000
}
elseif ($Mode -eq "ui") {
  .\.venv\Scripts\python.exe -m streamlit run ui\streamlit_app.py
}
elseif ($Mode -eq "mcp-test") {
  .\.venv\Scripts\python.exe scripts\check_github_mcp.py
}
else {
  Write-Host "Use: ollama, backend, backend-dev, ui, or mcp-test"
}
