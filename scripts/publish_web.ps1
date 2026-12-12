# Reads the backend URLs from services/saathgaadi-api/.env, writes apps/saathgaadi-web/config.js, and redeploys to Vercel.
# If SAATHGAADI_LAPTOP_URL is empty it asks the local ngrok agent (http://127.0.0.1:4040) for the current tunnel.
# Usage: after a new tunnel link, edit .env and run  .\scripts\publish_web.ps1   (add -NoDeploy to only write config.js)
param([switch]$NoDeploy)
$root = Split-Path $PSScriptRoot -Parent
$envFile = Join-Path $root "services\saathgaadi-api\.env"
$v = @{}
if (Test-Path $envFile) { Get-Content $envFile | ForEach-Object { if ($_ -match '^\s*([A-Z_]+)\s*=\s*(.*?)\s*$') { $v[$Matches[1]] = $Matches[2].Trim('"') } } }
$laptop = $v["SAATHGAADI_LAPTOP_URL"]; $cloud = $v["SAATHGAADI_CLOUD_URL"]
if (-not $laptop) {
  try { $laptop = (Invoke-RestMethod http://127.0.0.1:4040/api/tunnels).tunnels | Where-Object { $_.public_url -like "https*" } | Select-Object -First 1 -ExpandProperty public_url } catch {}
}
$cfg = Join-Path $root "apps\saathgaadi-web\config.js"
@"
// Written by scripts/publish_web.ps1 from services/saathgaadi-api/.env. Empty = skipped.
window.SG_BACKENDS = {
  laptop: "$laptop",
  cloud: "$cloud",
};
"@ | Set-Content $cfg -Encoding utf8
Write-Host "config.js: laptop=$(if ($laptop) {$laptop} else {'(none)'}) cloud=$(if ($cloud) {$cloud} else {'(none)'})"
if (-not $NoDeploy) { Set-Location (Join-Path $root "apps\saathgaadi-web"); npx vercel deploy --prod --yes }
