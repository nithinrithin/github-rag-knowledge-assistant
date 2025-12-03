#!/bin/bash
# Setup script for RAG Git Knowledge Assistant (Linux/Mac)

echo "🤖 RAG Git Knowledge Assistant - Setup Script"
echo "================================================"
echo ""

# Check Python version
echo "Checking Python version..."
if ! command -v python3 &> /dev/null; then
    echo "❌ Python3 not found. Please install Python 3.10 or higher."
    exit 1
fi
python_version=$(python3 --version)
echo "✅ $python_version"

# Check if venv exists
if [ -d "venv" ]; then
    echo ""
    echo "⚠️  Virtual environment already exists. Skipping creation."
else
    echo ""
    echo "Creating virtual environment..."
    python3 -m venv venv
    if [ $? -eq 0 ]; then
        echo "✅ Virtual environment created"
    else
        echo "❌ Failed to create virtual environment"
        exit 1
    fi
fi

# Activate virtual environment
echo ""
echo "Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo ""
echo "Upgrading pip..."
python -m pip install --upgrade pip

# Install dependencies
echo ""
echo "Installing dependencies (this may take a few minutes)..."
pip install -r requirements.txt

if [ $? -eq 0 ]; then
    echo "✅ Dependencies installed successfully"
else
    echo "❌ Failed to install dependencies"
    exit 1
fi

# Create .env file if it doesn't exist
if [ -f ".env" ]; then
    echo ""
    echo "⚠️  .env file already exists. Skipping creation."
else
    echo ""
    echo "Creating .env file from template..."
    cp .env.example .env
    echo "✅ .env file created"
    echo "⚠️  Please edit .env and fill in your configuration!"
fi

# Create data directories
echo ""
echo "Creating data directories..."
mkdir -p data/cache data/models data/vector_store
echo "✅ Data directories created"

# Download GPT4All model
echo ""
echo "📥 Downloading GPT4All model (this may take 5-10 minutes)..."
echo "Model size: ~4GB"

model_path="data/models/mistral-7b-openorca.Q4_0.gguf"
if [ -f "$model_path" ]; then
    echo "✅ Model already downloaded"
else
    model_url="https://gpt4all.io/models/gguf/mistral-7b-openorca.Q4_0.gguf"
    
    if command -v wget &> /dev/null; then
        wget -O "$model_path" "$model_url"
    elif command -v curl &> /dev/null; then
        curl -L -o "$model_path" "$model_url"
    else
        echo "⚠️  wget or curl not found. Please download the model manually from:"
        echo "   $model_url"
        echo "   Save it to: $model_path"
    fi
    
    if [ -f "$model_path" ]; then
        echo "✅ Model downloaded successfully"
    else
        echo "⚠️  Model download may have failed. You can download it manually from:"
        echo "   $model_url"
        echo "   Save it to: $model_path"
    fi
fi

echo ""
echo "================================================"
echo "✅ Setup completed!"
echo ""
echo "Next steps:"
echo "1. Edit .env file with your GitHub token and API keys"
echo "2. Edit config.yaml to specify repositories to index"
echo "3. Run the application:"
echo "   - API only:    uvicorn src.main:app --reload"
echo "   - UI only:     streamlit run ui/streamlit_app.py"
echo "   - Docker:      docker-compose up -d"
echo ""
echo "For more information, see README.md"
echo "================================================"
echo ""
