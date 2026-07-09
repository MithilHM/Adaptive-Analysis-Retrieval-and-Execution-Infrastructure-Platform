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

Write-Host "1. Starting Database Containers in Docker..." -ForegroundColor Green
docker compose up -d postgres redis opensearch neo4j zookeeper kafka

# Resolve the absolute path of the virtual environment Python interpreter and project root
$pythonPath = (Resolve-Path ".venv\Scripts\python.exe").Path
$rootDir = (Get-Item .).FullName

# Set environment variables for local database and service communication
$env:PYTHONPATH=$rootDir
$env:DATABASE_URL="postgresql+asyncpg://neondb_owner:npg_XoltJp6sAv8B@ep-restless-dream-atxwbgrl-pooler.c-9.us-east-1.aws.neon.tech/neondb?sslmode=require&channel_binding=require"
$env:REDIS_URL="redis://localhost:6379/0"
$env:OPENSEARCH_URL="http://localhost:9200"
$env:NEO4J_URI="bolt://localhost:7687"
$env:NEO4J_USER="neo4j"
$env:NEO4J_PASSWORD="neo4j_password"
$env:KAFKA_BOOTSTRAP_SERVERS="localhost:29092"
$env:JWT_SECRET_KEY="supersecretkeythatisverysecureandlong12345!"
$env:JWT_ALGORITHM="HS256"
$env:JWT_EXPIRE_MINUTES="60"
$env:DEV_MODE="true"
$env:GEMINI_API_KEY="AQ.Ab8RN6I0N7YJYINWqSc1b3SvYPuD9UXbE3NjhJObK-QHcQttNw"
$env:QUERY_INTELLIGENCE_URL="http://localhost:8001"
$env:ADAPTIVE_PLANNER_URL="http://localhost:8002"
$env:RETRIEVAL_URL="http://localhost:8003"
$env:LLM_GATEWAY_URL="http://localhost:8007"
$env:RERANKER_MODEL="cross-encoder/ms-marco-MiniLM-L-6-v2"
$env:EMBEDDING_MODEL="sentence-transformers/all-MiniLM-L6-v2"
$env:GEMINI_EMBED_MODEL="gemini-embedding-001"
$env:EMBEDDING_DIM="768"
$env:CORPUS_DIR="$rootDir\data\corpus"
$env:FAISS_INDEX_PATH="$rootDir\data\faiss\aarex"

Write-Host "`n2. Starting AARE-X Python microservices locally..." -ForegroundColor Green
Start-Process -FilePath $pythonPath -ArgumentList "-m", "uvicorn", "main:app", "--port", "8001" -WorkingDirectory "services\query-intelligence" -NoNewWindow
Start-Process -FilePath $pythonPath -ArgumentList "-m", "uvicorn", "main:app", "--port", "8002" -WorkingDirectory "services\adaptive-planner" -NoNewWindow
Start-Process -FilePath $pythonPath -ArgumentList "-m", "uvicorn", "main:app", "--port", "8003" -WorkingDirectory "services\retrieval" -NoNewWindow
Start-Process -FilePath $pythonPath -ArgumentList "-m", "uvicorn", "main:app", "--port", "8004" -WorkingDirectory "services\ranking-fusion" -NoNewWindow
Start-Process -FilePath $pythonPath -ArgumentList "-m", "uvicorn", "main:app", "--port", "8005" -WorkingDirectory "services\verification" -NoNewWindow
Start-Process -FilePath $pythonPath -ArgumentList "-m", "uvicorn", "main:app", "--port", "8006" -WorkingDirectory "services\context-optimizer" -NoNewWindow
Start-Process -FilePath $pythonPath -ArgumentList "-m", "uvicorn", "main:app", "--port", "8007" -WorkingDirectory "services\llm-gateway" -NoNewWindow
Start-Process -FilePath $pythonPath -ArgumentList "-m", "uvicorn", "main:app", "--port", "8000" -WorkingDirectory "services\api-gateway" -NoNewWindow
Start-Process -FilePath $pythonPath -ArgumentList "-m", "celery", "-A", "tasks", "worker", "--loglevel=info" -WorkingDirectory "services\execution-runtime" -NoNewWindow

Write-Host "`n3. Starting Next.js Frontend UI locally..." -ForegroundColor Green
Start-Process -FilePath "npm.cmd" -ArgumentList "run", "dev" -WorkingDirectory "frontend"

Write-Host "`nAll systems launched! Give them 10-15 seconds to fully initialize." -ForegroundColor Green
Write-Host "API Gateway: http://localhost:8000" -ForegroundColor Green
Write-Host "Frontend UI: http://localhost:3001" -ForegroundColor Green
