#!/usr/bin/env sh
# AI TRADING DESK PRO - one-command start for macOS / Linux.   Run:  sh run.sh
set -e
cd "$(dirname "$0")"

PY=$(command -v python3 || command -v python || true)
if [ -z "$PY" ] || ! "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)'; then
  echo "[ERROR] Python 3.9 or newer is required (3.11 or 3.12 recommended): https://www.python.org/downloads/"
  exit 1
fi

[ -d .venv ] || { echo "Creating virtual environment..."; "$PY" -m venv .venv; }
. .venv/bin/activate

if [ ! -f .env ]; then
  cp .env.example .env
  echo "Created .env file - open it in a text editor to add your API keys."
fi

if ! cmp -s requirements.txt .venv/req.installed 2>/dev/null; then
  echo "Installing packages (first run only)..."
  pip install -q --upgrade pip
  pip install -r requirements.txt
  cp requirements.txt .venv/req.installed
fi

echo "Starting AI TRADING DESK PRO..."
exec python app.py
