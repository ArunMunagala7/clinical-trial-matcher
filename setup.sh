#!/bin/bash

# Setup script for Clinical Trial Matcher

echo "=================================================="
echo "Clinical Trial Matcher - Setup"
echo "=================================================="
echo ""

# Check Python version
echo "Checking Python version..."
python3 --version

if [ $? -ne 0 ]; then
    echo "Error: Python 3 is not installed"
    exit 1
fi

echo ""

# Create virtual environment
echo "Creating virtual environment..."
python3 -m venv venv

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo "Upgrading pip..."
pip install --upgrade pip

# Install dependencies
echo "Installing dependencies..."
pip install -r requirements.txt

# Download spaCy model
echo "Downloading spaCy English model..."
python -m spacy download en_core_web_sm

# Create .env file if it doesn't exist
if [ ! -f .env ]; then
    echo "Creating .env file from template..."
    cp .env.example .env
    echo ""
    echo "⚠️  IMPORTANT: Please edit .env file and add your credentials:"
    echo "   - OPENAI_API_KEY"
    echo "   - NEO4J_PASSWORD"
    echo ""
fi

# Create data directories
echo "Creating data directories..."
mkdir -p data/raw
mkdir -p data/processed
mkdir -p data/patients
mkdir -p data/evaluation
mkdir -p logs
mkdir -p visualizations

echo ""
echo "=================================================="
echo "Setup Complete!"
echo "=================================================="
echo ""
echo "Next steps:"
echo "1. Edit .env file with your API keys and credentials"
echo "2. Start Neo4j Desktop"
echo "3. Run: python main.py full-pipeline"
echo ""
echo "Or run individual steps:"
echo "  python main.py fetch                # Fetch trials"
echo "  python main.py build-graph         # Build knowledge graph"
echo "  python main.py generate-patients   # Generate patients"
echo "  python main.py ground-truth        # Generate ground truth"
echo "  python main.py evaluate            # Run evaluation"
echo ""
