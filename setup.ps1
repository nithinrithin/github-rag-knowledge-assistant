# Setup script for RAG Git Knowledge Assistant
# Run this to install dependencies and configure the environment

Write-Host "🤖 RAG Git Knowledge Assistant - Setup Script" -ForegroundColor Cyan
Write-Host "================================================`n" -ForegroundColor Cyan

# Check Python version
Write-Host "Checking Python version..." -ForegroundColor Yellow
$pythonVersion = python --version 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "❌ Python not found. Please install Python 3.10 or higher." -ForegroundColor Red
    exit 1
}
Write-Host "✅ $pythonVersion" -ForegroundColor Green

# Check if venv exists
if (Test-Path "venv") {
    Write-Host "`n⚠️  Virtual environment already exists. Skipping creation." -ForegroundColor Yellow
} else {
    Write-Host "`nCreating virtual environment..." -ForegroundColor Yellow
    python -m venv venv
    if ($LASTEXITCODE -eq 0) {
        Write-Host "✅ Virtual environment created" -ForegroundColor Green
    } else {
        Write-Host "❌ Failed to create virtual environment" -ForegroundColor Red
        exit 1
    }
}

# Activate virtual environment
Write-Host "`nActivating virtual environment..." -ForegroundColor Yellow
& ".\venv\Scripts\Activate.ps1"

# Upgrade pip
Write-Host "`nUpgrading pip..." -ForegroundColor Yellow
python -m pip install --upgrade pip

# Install dependencies
Write-Host "`nInstalling dependencies (this may take a few minutes)..." -ForegroundColor Yellow
pip install -r requirements.txt

if ($LASTEXITCODE -eq 0) {
    Write-Host "✅ Dependencies installed successfully" -ForegroundColor Green
} else {
    Write-Host "❌ Failed to install dependencies" -ForegroundColor Red
    exit 1
}

# Create .env file if it doesn't exist
if (Test-Path ".env") {
    Write-Host "`n⚠️  .env file already exists. Skipping creation." -ForegroundColor Yellow
} else {
    Write-Host "`nCreating .env file from template..." -ForegroundColor Yellow
    Copy-Item ".env.example" ".env"
    Write-Host "✅ .env file created" -ForegroundColor Green
    Write-Host "⚠️  Please edit .env and fill in your configuration!" -ForegroundColor Yellow
}

# Create data directories
Write-Host "`nCreating data directories..." -ForegroundColor Yellow
$dirs = @("data/cache", "data/models", "data/vector_store")
foreach ($dir in $dirs) {
    if (!(Test-Path $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
}
Write-Host "✅ Data directories created" -ForegroundColor Green

# Download GPT4All model
Write-Host "`n📥 Downloading GPT4All model (this may take 5-10 minutes)..." -ForegroundColor Yellow
Write-Host "Model size: ~4GB" -ForegroundColor Cyan

$modelPath = "data/models/mistral-7b-openorca.Q4_0.gguf"
if (Test-Path $modelPath) {
    Write-Host "✅ Model already downloaded" -ForegroundColor Green
} else {
    $modelUrl = "https://gpt4all.io/models/gguf/mistral-7b-openorca.Q4_0.gguf"
    
    try {
        # Create directory if it doesn't exist
        New-Item -ItemType Directory -Path "data/models" -Force | Out-Null
        
        # Download with progress
        $ProgressPreference = 'Continue'
        Invoke-WebRequest -Uri $modelUrl -OutFile $modelPath -UseBasicParsing
        
        if (Test-Path $modelPath) {
            Write-Host "✅ Model downloaded successfully" -ForegroundColor Green
        } else {
            Write-Host "⚠️  Model download may have failed. You can download it manually from:" -ForegroundColor Yellow
            Write-Host "   $modelUrl" -ForegroundColor Cyan
            Write-Host "   Save it to: $modelPath" -ForegroundColor Cyan
        }
    } catch {
        Write-Host "⚠️  Model download failed. You can download it manually from:" -ForegroundColor Yellow
        Write-Host "   $modelUrl" -ForegroundColor Cyan
        Write-Host "   Save it to: $modelPath" -ForegroundColor Cyan
    }
}

Write-Host ""
Write-Host "================================================" -ForegroundColor Cyan
Write-Host "Setup completed!" -ForegroundColor Green
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "1. Edit .env file with your GitHub token and API keys" -ForegroundColor White
Write-Host "2. Edit config.yaml to specify repositories to index" -ForegroundColor White
Write-Host "3. Run the application:" -ForegroundColor White
Write-Host "   - API only:    uvicorn src.main:app --reload" -ForegroundColor Yellow
Write-Host "   - UI only:     streamlit run ui/streamlit_app.py" -ForegroundColor Yellow
Write-Host "   - Docker:      docker-compose up -d" -ForegroundColor Yellow
Write-Host ""
Write-Host "For more information, see README.md" -ForegroundColor Cyan
Write-Host "================================================" -ForegroundColor Cyan
Write-Host ""
