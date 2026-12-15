# Get the current directory
$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$htmlFile = Join-Path $scriptDir "index.html"

# Start the FastAPI backend in a new visible window with conda activated
Write-Host "Starting MobWiz..." -ForegroundColor Green
$backendCommand = @"
cd '$scriptDir'
& 'C:\Users\Dyna\anaconda3\shell\condabin\conda-hook.ps1'
conda activate billing_env
python -m uvicorn api:app --reload --host 127.0.0.1 --port 8000
"@

Start-Process powershell -ArgumentList "-NoExit", "-Command", $backendCommand -WorkingDirectory $scriptDir

# Wait for backend to start
Write-Host "⏳ Waiting for backend to initialize..." -ForegroundColor Yellow
Start-Sleep -Seconds 4

# Open the frontend in default browser
Write-Host "🌐 Opening Frontend..." -ForegroundColor Green
Start-Process "http://127.0.0.1:8000/"

Write-Host "✅ Application Started!" -ForegroundColor Green
Write-Host "Frontend: $htmlFile" -ForegroundColor Cyan
Write-Host "Backend: http://localhost:8000" -ForegroundColor Cyan
