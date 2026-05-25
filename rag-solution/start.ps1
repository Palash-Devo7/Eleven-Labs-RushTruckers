# ============================================================
#  Rush Truckers Voice AI -- RAG Solution Startup
#  Run from the rag-solution directory:
#      cd "D:\Voice Ai with huge database\rag-solution"
#      .\start.ps1
# ============================================================

$root = Split-Path -Parent $MyInvocation.MyCommand.Definition
Set-Location $root

Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  Rush Truckers Voice AI -- RAG Startup " -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""

# Step 1: Install dependencies
Write-Host "[1/5] Installing dependencies..." -ForegroundColor Yellow
pip install -r requirements.txt --quiet
Write-Host "      Done." -ForegroundColor Green

# Step 2: Build vector index (skip if already done)
if (Test-Path "$root\chroma_db") {
    Write-Host "[2/5] ChromaDB index already exists -- skipping ingest." -ForegroundColor Green
} else {
    Write-Host "[2/5] Building ChromaDB vector index (takes ~2 minutes)..." -ForegroundColor Yellow
    python ingest.py
    Write-Host "      Index built." -ForegroundColor Green
}

# Step 3: Start ngrok in a new window
Write-Host "[3/5] Starting ngrok tunnel..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "ngrok http 8000"
Write-Host "      ngrok window opened." -ForegroundColor Green
Write-Host ""
Write-Host "  >> Copy the HTTPS URL from the ngrok window (e.g. https://xxxx.ngrok-free.app)" -ForegroundColor White
Write-Host ""
$ngrokUrl = Read-Host "  Paste your ngrok HTTPS URL here"
$ngrokUrl = $ngrokUrl.Trim().TrimEnd("/")

if (-not $ngrokUrl.StartsWith("https://")) {
    Write-Host "ERROR: URL must start with https://" -ForegroundColor Red
    exit 1
}

# Update BACKEND_URL in .env
$envPath = "$root\.env"
$envContent = Get-Content $envPath -Raw
$envContent = $envContent -replace "(?m)^BACKEND_URL=.*$", "BACKEND_URL=$ngrokUrl"
Set-Content $envPath $envContent -Encoding utf8
Write-Host "      .env updated: $ngrokUrl" -ForegroundColor Green

# Step 4: Start FastAPI server in a new window
Write-Host "[4/5] Starting FastAPI server on port 8000..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root'; python -m uvicorn main:app --reload --port 8000"
Write-Host "      Server window opened. Waiting 4 seconds..." -ForegroundColor Green
Start-Sleep -Seconds 4

# Step 5: Create or update VAPI assistant
Write-Host "[5/5] Configuring VAPI assistant..." -ForegroundColor Yellow
$assistantFile = "$root\assistant_id.txt"
if (Test-Path $assistantFile) {
    $existingId = (Get-Content $assistantFile -Raw).Trim()
    Write-Host "      Found existing assistant: $existingId" -ForegroundColor White
    Write-Host "      Updating prompt and webhook URL..." -ForegroundColor White
    python vapi_setup.py --update
} else {
    Write-Host "      No assistant found -- creating new one..." -ForegroundColor White
    python vapi_setup.py
}

# Done
Write-Host ""
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  ALL SYSTEMS GO" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host ""
Write-Host "  Backend : http://localhost:8000" -ForegroundColor White
Write-Host "  Health  : $ngrokUrl/health" -ForegroundColor White
Write-Host "  Leads   : $ngrokUrl/leads" -ForegroundColor White
Write-Host "  Phone   : +1 762 372 6466" -ForegroundColor White
Write-Host ""
Write-Host "  Call the number above to test the voice AI." -ForegroundColor Yellow
Write-Host ""
