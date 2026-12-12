# Starts the API in public mode on port 8010. Keep this window open; add a tunnel in a second window (see deploy/README.md).
$api = Join-Path $PSScriptRoot "..\services\saathgaadi-api"
Set-Location $api
$env:SAATHGAADI_PUBLIC = "1"
.\.venv\Scripts\python.exe -m uvicorn saathgaadi.api:app --host 127.0.0.1 --port 8010
