#!/bin/bash
# Bargain Hunter Setup Script
# Automates installation and configuration

set -e  # Exit on error

echo "======================================"
echo "  Bargain Hunter Setup"
echo "======================================"
echo

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check Python version
echo "Checking Python version..."
PYTHON_CMD=$(which python3 || which python)
if [ -z "$PYTHON_CMD" ]; then
    echo -e "${RED}✗ Python 3 not found${NC}"
    exit 1
fi

PYTHON_VERSION=$($PYTHON_CMD --version 2>&1 | awk '{print $2}')
echo -e "${GREEN}✓ Found Python $PYTHON_VERSION${NC}"

# Check Python version is 3.10+
PYTHON_MAJOR=$($PYTHON_CMD -c 'import sys; print(sys.version_info.major)')
PYTHON_MINOR=$($PYTHON_CMD -c 'import sys; print(sys.version_info.minor)')

if [ "$PYTHON_MAJOR" -lt 3 ] || ([ "$PYTHON_MAJOR" -eq 3 ] && [ "$PYTHON_MINOR" -lt 10 ]); then
    echo -e "${RED}✗ Python 3.10 or higher required (found $PYTHON_VERSION)${NC}"
    exit 1
fi

# Create virtual environment
echo
echo "Creating virtual environment..."
if [ ! -d "venv" ]; then
    $PYTHON_CMD -m venv venv
    echo -e "${GREEN}✓ Virtual environment created${NC}"
else
    echo -e "${YELLOW}! Virtual environment already exists${NC}"
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo "Upgrading pip..."
pip install --upgrade pip > /dev/null 2>&1
echo -e "${GREEN}✓ pip upgraded${NC}"

# Install dependencies
echo
echo "Installing Python dependencies..."
echo "(This may take a few minutes)"
pip install -r requirements.txt
echo -e "${GREEN}✓ Python dependencies installed${NC}"

# Install Playwright browsers
echo
echo "Installing Playwright browsers..."
playwright install chromium
echo -e "${GREEN}✓ Playwright chromium installed${NC}"

# Create necessary directories
echo
echo "Creating directories..."
mkdir -p data logs models
echo -e "${GREEN}✓ Directories created${NC}"

# Copy configuration files
echo
echo "Setting up configuration files..."

if [ ! -f "config/config.yaml" ]; then
    cp config/config.yaml.example config/config.yaml
    echo -e "${GREEN}✓ Created config/config.yaml${NC}"
    echo -e "${YELLOW}  → Please edit config/config.yaml with your settings${NC}"
else
    echo -e "${YELLOW}! config/config.yaml already exists${NC}"
fi

if [ ! -f "config/products.yaml" ]; then
    cp config/products.yaml.example config/products.yaml
    echo -e "${GREEN}✓ Created config/products.yaml${NC}"
    echo -e "${YELLOW}  → Please edit config/products.yaml with products to monitor${NC}"
else
    echo -e "${YELLOW}! config/products.yaml already exists${NC}"
fi

if [ ! -f ".env" ]; then
    cp .env.example .env
    echo -e "${GREEN}✓ Created .env${NC}"
    echo -e "${YELLOW}  → Please edit .env with your email password (optional)${NC}"
else
    echo -e "${YELLOW}! .env already exists${NC}"
fi

# Check for LLM model
echo
echo "Checking for LLM model..."
MODEL_PATH=$(grep "model_path:" config/config.yaml | awk '{print $2}' | tr -d '"')

if [ -z "$MODEL_PATH" ]; then
    MODEL_PATH="models/llama-2-7b-chat.Q4_K_M.gguf"
fi

if [ ! -f "$MODEL_PATH" ]; then
    echo -e "${YELLOW}! LLM model not found at: $MODEL_PATH${NC}"
    echo
    echo "Would you like to download Llama 2 7B Chat model (~4GB)? [y/N]"
    read -r DOWNLOAD_MODEL

    if [ "$DOWNLOAD_MODEL" = "y" ] || [ "$DOWNLOAD_MODEL" = "Y" ]; then
        echo "Downloading model (this will take several minutes)..."
        wget -q --show-progress \
            https://huggingface.co/TheBloke/Llama-2-7B-Chat-GGUF/resolve/main/llama-2-7b-chat.Q4_K_M.gguf \
            -O models/llama-2-7b-chat.Q4_K_M.gguf
        echo -e "${GREEN}✓ Model downloaded${NC}"
    else
        echo -e "${YELLOW}! Please download a GGUF model manually${NC}"
        echo "  Recommended: https://huggingface.co/TheBloke/Llama-2-7B-Chat-GGUF"
        echo "  Place it in the models/ directory and update config.yaml"
    fi
else
    echo -e "${GREEN}✓ Model found at $MODEL_PATH${NC}"
fi

# Initialize database
echo
echo "Initializing database..."
python main.py --init-db
echo -e "${GREEN}✓ Database initialized${NC}"

# Test installation
echo
echo "Testing installation..."
echo "Would you like to run a test collection? [y/N]"
read -r RUN_TEST

if [ "$RUN_TEST" = "y" ] || [ "$RUN_TEST" = "Y" ]; then
    echo "Running test (this may take a minute)..."
    python main.py --test-collectors || echo -e "${YELLOW}! Test failed - check configuration${NC}"
fi

# Success message
echo
echo "======================================"
echo -e "${GREEN}  Setup Complete!${NC}"
echo "======================================"
echo
echo "Next steps:"
echo "  1. Edit config/config.yaml with your settings"
echo "  2. Edit config/products.yaml with products to monitor"
echo "  3. (Optional) Add email password to .env"
echo "  4. Run: python main.py --run-once (test)"
echo "  5. Run: python main.py --start (continuous)"
echo
echo "For more information, see README.md"
echo
