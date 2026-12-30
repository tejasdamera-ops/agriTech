param([switch]$SkipBuild)
$ErrorActionPreference = 'Stop'
Set-Location (Split-Path -Parent $PSScriptRoot)
if (-not (Test-Path '.venv\Scripts\python.exe')) {
    python -m venv .venv
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
}
$Python = '.\.venv\Scripts\python.exe'
& $Python -c "import fastapi,sqlalchemy,numpy,sklearn,xgboost" 2>$null
if ($LASTEXITCODE) { & $Python -m pip install -r requirements.txt; if ($LASTEXITCODE) { exit $LASTEXITCODE } }
if (-not (Test-Path 'data\processed\observed.csv')) {
    if (-not (Test-Path 'data\raw\ogd_telangana.csv')) {
        & $Python -m scripts.download_ogd
        if ($LASTEXITCODE) { exit $LASTEXITCODE }
    }
    & $Python -m ml.data --input data/raw/ogd_telangana.csv --source-url https://data.gov.in/resource/variety-wise-daily-market-prices-data-commodity --unit quintal --license 'Government Open Data License India' --min-months 0
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
}
& $Python -c "import json,hashlib,sys; from pathlib import Path; p=Path('models/observed.json'); model=Path('models/observed.pkl'); sys.exit(0 if p.exists() and model.exists() and json.loads(p.read_text(encoding='utf8')).get('sha256') == hashlib.sha256(Path('data/processed/observed.csv').read_bytes()).hexdigest() else 1)"
if ($LASTEXITCODE) { & $Python -m ml.train --observed; if ($LASTEXITCODE) { exit $LASTEXITCODE } }
Push-Location frontend
if (-not (Test-Path 'node_modules')) { npm ci; if ($LASTEXITCODE) { exit $LASTEXITCODE } }
if (-not $SkipBuild -or -not (Test-Path 'dist/index.html')) {
    npm run build
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
}
Pop-Location
Write-Host 'AgriPlan AI: http://127.0.0.1:8000 | Swagger: http://127.0.0.1:8000/docs'
& $Python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
