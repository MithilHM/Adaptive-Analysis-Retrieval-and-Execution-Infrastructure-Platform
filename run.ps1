# Stop any processes currently listening on ports 3001 or 8000-8008 to ensure a clean restart
$ports = @(3001) + (8000..8008)
foreach ($port in $ports) {
    $connections = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue
    if ($connections) {
        foreach ($conn in $connections) {
            Stop-Process -Id $conn.OwningProcess -Force -ErrorAction SilentlyContinue
        }
    }
}

# Resolve python path and root dir
$pythonPath = (Resolve-Path ".venv\Scripts\python.exe").Path
$rootDir = (Get-Item .).FullName

Write-Host "Setting environment variables from .env..." -ForegroundColor Green
# Load environment variables from .env
if (Test-Path ".env") {
    Get-Content .env | ForEach-Object {
        $line = $_.Trim()
        if ($line -and -not $line.StartsWith("#") -and $line.Contains("=")) {
            $key, $value = $line.Split("=", 2)
            $key = $key.Trim()
            $value = $value.Trim()
            [System.Environment]::SetEnvironmentVariable($key, $value, [System.EnvironmentVariableTarget]::Process)
        }
    }
}

# Make sure PYTHONPATH is set
$env:PYTHONPATH = $rootDir

Write-Host "`nStarting AARE-X Python microservices locally in terminal (consolidated logs)..." -ForegroundColor Green

Start-Process -FilePath $pythonPath -ArgumentList "-m", "uvicorn", "main:app", "--port", "8001" -WorkingDirectory "services\query-intelligence" -NoNewWindow
Start-Process -FilePath $pythonPath -ArgumentList "-m", "uvicorn", "main:app", "--port", "8002" -WorkingDirectory "services\adaptive-planner" -NoNewWindow
Start-Process -FilePath $pythonPath -ArgumentList "-m", "uvicorn", "main:app", "--port", "8003" -WorkingDirectory "services\retrieval" -NoNewWindow
Start-Process -FilePath $pythonPath -ArgumentList "-m", "uvicorn", "main:app", "--port", "8004" -WorkingDirectory "services\ranking-fusion" -NoNewWindow
Start-Process -FilePath $pythonPath -ArgumentList "-m", "uvicorn", "main:app", "--port", "8005" -WorkingDirectory "services\verification" -NoNewWindow
Start-Process -FilePath $pythonPath -ArgumentList "-m", "uvicorn", "main:app", "--port", "8006" -WorkingDirectory "services\context-optimizer" -NoNewWindow
Start-Process -FilePath $pythonPath -ArgumentList "-m", "uvicorn", "main:app", "--port", "8007" -WorkingDirectory "services\llm-gateway" -NoNewWindow
Start-Process -FilePath $pythonPath -ArgumentList "-m", "uvicorn", "main:app", "--port", "8008" -WorkingDirectory "services\execution-runtime" -NoNewWindow
Start-Process -FilePath $pythonPath -ArgumentList "-m", "uvicorn", "main:app", "--port", "8000" -WorkingDirectory "services\api-gateway" -NoNewWindow

Write-Host "`nStarting Next.js Frontend UI locally..." -ForegroundColor Green
Start-Process -FilePath "npm.cmd" -ArgumentList "run", "dev" -WorkingDirectory "frontend" -NoNewWindow

Write-Host "`nAll systems launched and logs are streaming directly above!" -ForegroundColor Green
Write-Host "Frontend UI: http://localhost:3001" -ForegroundColor Green
Write-Host "API Gateway: http://localhost:8000" -ForegroundColor Green
Write-Host "`nPress Ctrl+C to terminate the services." -ForegroundColor Yellow

# Keep the powershell script running to show logs in the console
try {
    while ($true) {
        Start-Sleep 1
    }
} finally {
    Write-Host "`nShutting down all launched processes..." -ForegroundColor Red
    foreach ($port in $ports) {
        $connections = Get-NetTCPConnection -LocalPort $port -ErrorAction SilentlyContinue
        if ($connections) {
            foreach ($conn in $connections) {
                Stop-Process -Id $conn.OwningProcess -Force -ErrorAction SilentlyContinue
            }
        }
    }
}
