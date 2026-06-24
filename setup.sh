#!/bin/bash
# TechCorp ERP — First-time setup
# Creates both virtual environments and installs all dependencies.
# Run once: bash setup.sh

set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

echo "========================================"
echo "  TechCorp ERP — Setup"
echo "========================================"

# 1. Python venv for API + populate (Python 3.9)
echo ""
echo "[1] Creating .venv (Python 3.9) for API..."
python3 -m venv .venv
.venv/bin/pip install --upgrade pip -q
.venv/bin/pip install -r api/requirements.txt -q
echo "    Done — $(.venv/bin/python --version)"

# 2. Python venv for MCP server (requires Python 3.10+)
echo ""
echo "[2] Creating mcp/.venv (Python 3.12) for MCP server..."
if ! /usr/local/bin/python3.12 --version &>/dev/null; then
  echo "    ERROR: python3.12 not found at /usr/local/bin/python3.12"
  echo "    Install via: brew install python@3.12"
  exit 1
fi
/usr/local/bin/python3.12 -m venv mcp/.venv
mcp/.venv/bin/pip install --upgrade pip -q
mcp/.venv/bin/pip install -r mcp/requirements.txt -q
echo "    Done — $(mcp/.venv/bin/python --version)"

# 3. Node deps for React UI
echo ""
echo "[3] Installing Node.js dependencies for webui..."
(cd webui && npm install --silent)
echo "    Done"

# 4. Seed the database
echo ""
echo "[4] Seeding the database (this takes ~30s)..."
.venv/bin/python populate.py

# 5. .env for Gemini API key
echo ""
echo "[5] Checking .env for Gemini API key..."
if [ ! -f ".env" ]; then
  cp .env.example .env
  echo "    Created .env from template."
fi
if grep -q "your_key_here" .env 2>/dev/null; then
  echo "    ⚠️  ACTION NEEDED: edit .env and set GEMINI_API_KEY"
  echo "        Get a free key at: https://aistudio.google.com/apikey"
else
  echo "    .env already has a key."
fi

echo ""
echo "========================================"
echo "  Setup complete!"
echo "  1. Add your GEMINI_API_KEY to .env"
echo "  2. Run the app with: bash start.sh"
echo "========================================"
