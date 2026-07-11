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

# 0. Sanity: Python 3.10+ and Node 20+
PY=python3
if ! $PY -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
  echo "ERROR: python3 >= 3.10 required (found: $($PY --version 2>&1))"
  exit 1
fi
if ! node -e 'process.exit(parseInt(process.versions.node) >= 20 ? 0 : 1)' 2>/dev/null; then
  echo "ERROR: Node.js >= 20 required for Vite (found: $(node --version 2>&1))"
  echo "  Install via nvm:  curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.40.1/install.sh | bash && nvm install 22"
  exit 1
fi

# 1. Python venv for API + populate
echo ""
echo "[1] Creating .venv for API..."
$PY -m venv .venv
.venv/bin/pip install --upgrade pip -q
.venv/bin/pip install -r api/requirements.txt -q
echo "    Done — $(.venv/bin/python --version)"

# 2. Python venv for MCP server
echo ""
echo "[2] Creating mcp/.venv for MCP server..."
$PY -m venv mcp/.venv
mcp/.venv/bin/pip install --upgrade pip -q
mcp/.venv/bin/pip install -r mcp/requirements.txt -q
echo "    Done — $(mcp/.venv/bin/python --version)"

# 3. Node deps for React UI
echo ""
echo "[3] Installing Node.js dependencies for webui..."
(cd webui && npm install --silent)
echo "    Done"

# 4. Seed the database (needs Postgres + MinIO running)
echo ""
echo "[4] Seeding the database (this takes ~30s)..."
if ! .venv/bin/python -c "import psycopg; psycopg.connect('postgresql://erp:erp@localhost:5432/erp', connect_timeout=3)" 2>/dev/null; then
  echo "    Postgres is not reachable — start it first:"
  echo "      docker compose up -d     (may need sudo)"
  echo "    then run:  .venv/bin/alembic upgrade head && .venv/bin/python populate.py"
else
  .venv/bin/alembic upgrade head
  .venv/bin/python populate.py
fi

# 5. .env — Gemini key + generated secrets
echo ""
echo "[5] Checking .env..."
if [ ! -f ".env" ]; then
  cp .env.example .env
  echo "    Created .env from template."
fi
# Auto-generate auth/encryption secrets if still blank (idempotent)
gen_secret() {
  local key="$1" cmd="$2"
  if grep -qE "^${key}=\s*$" .env 2>/dev/null; then
    local val
    val=$(.venv/bin/python -c "$cmd")
    sed -i.bak "s|^${key}=.*|${key}=${val}|" .env && rm -f .env.bak
    echo "    Generated ${key}"
  fi
}
gen_secret JWT_SECRET   "import secrets; print(secrets.token_urlsafe(48))"
gen_secret PII_ENC_KEY  "import secrets,base64; print(base64.b64encode(secrets.token_bytes(32)).decode())"
gen_secret PII_INDEX_KEY "import secrets,base64; print(base64.b64encode(secrets.token_bytes(32)).decode())"
if grep -q "your_key_here" .env 2>/dev/null; then
  echo "    ⚠️  ACTION NEEDED: edit .env and set GEMINI_API_KEY"
  echo "        Get a free key at: https://aistudio.google.com/apikey"
else
  echo "    Gemini key present."
fi

# 6. First login account
echo ""
echo "[6] Create your first login (admin):"
echo "    .venv/bin/python -m api.auth create-user --email you@company.in --password '<pw>' --role admin"

echo ""
echo "========================================"
echo "  Setup complete!"
echo "  1. Add your GEMINI_API_KEY to .env"
echo "  2. Run the app with: bash start.sh"
echo "========================================"
