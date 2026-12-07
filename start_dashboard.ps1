# Starts the command-center dashboard on Windows PowerShell.
# Everything in this repo is manually triggered: no scheduled applies.

Set-Location $PSScriptRoot

$python = "python"
if (Test-Path ".venv\Scripts\python.exe") {
    $python = ".venv\Scripts\python.exe"
}

Write-Host "=================================================================="
Write-Host "  Starting Command Center on http://localhost:8585"
Write-Host "  (Manual triggers only - nothing applies automatically)"
Write-Host "=================================================================="

Start-Job -ScriptBlock { Start-Sleep -Seconds 2; Start-Process "http://localhost:8585" } | Out-Null
& $python -u server.py --port 8585
