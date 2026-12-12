# Local presentation demo: Khanna district, full voice stack, localhost only (not public mode).
# Open http://127.0.0.1:8010/ in the browser. The "Reset demo" button on the role screen only works from this laptop.
# Keep this window open during the demo.
$api = Join-Path $PSScriptRoot "..\services\saathgaadi-api"
Set-Location $api
$env:SAATHGAADI_DISTRICT = "khanna"
$env:SAATHGAADI_DB = Join-Path $api "data\demo.db"
Remove-Item Env:SAATHGAADI_PUBLIC -ErrorAction SilentlyContinue
.\.venv\Scripts\python.exe -m uvicorn saathgaadi.api:app --host 127.0.0.1 --port 8010
