#!/usr/bin/env bash
# One-time setup of Genius Bot on a fresh Ubuntu 22.04/24.04 server (ARM or x86).
# Run as the normal login user (Oracle: 'ubuntu') from the cloned repo:
#   bash ~/genius-bot/deploy/install.sh
# The git copy stays in ~/genius-bot (your user owns it and its deploy key);
# the bot runs from /opt/genius-bot as a locked-down 'genius' user.
set -euo pipefail

SRC="$(cd "$(dirname "$0")/.." && pwd)"
APP=/opt/genius-bot
[ -f "$SRC/bot.py" ] || { echo "Run this from inside the cloned genius-bot folder." >&2; exit 1; }

echo "==> Installing system packages"
sudo apt-get update -y
sudo apt-get install -y python3 python3-venv python3-pip git rsync

echo "==> Creating the 'genius' service user"
id genius >/dev/null 2>&1 || sudo useradd --system --create-home --home-dir /home/genius --shell /usr/sbin/nologin genius

echo "==> Copying the bot to $APP"
sudo mkdir -p "$APP"
sudo rsync -a --delete \
  --exclude .git --exclude .venv --exclude .env --exclude .hf-cache \
  --exclude '*.log' --exclude '*.jsonl' --exclude __pycache__ \
  "$SRC/" "$APP/"
sudo chown -R genius:genius "$APP"

echo "==> Python packages (first run takes a few minutes)"
[ -x "$APP/.venv/bin/python" ] || sudo -u genius python3 -m venv "$APP/.venv"
sudo -u genius "$APP/.venv/bin/pip" install --upgrade pip -q
if [ "$(uname -m)" = "x86_64" ]; then
  # CPU-only PyTorch on x86 keeps the install ~2 GB smaller (no CUDA).
  sudo -u genius "$APP/.venv/bin/pip" install -q torch --index-url https://download.pytorch.org/whl/cpu
fi
sudo -u genius "$APP/.venv/bin/pip" install -q -r "$APP/requirements.txt"

echo "==> Pre-downloading the search model"
sudo -u genius env HF_HOME="$APP/.hf-cache" "$APP/.venv/bin/python" -c \
  "from sentence_transformers import SentenceTransformer; SentenceTransformer('all-MiniLM-L6-v2')"

echo "==> Installing the systemd service"
sudo cp "$APP/deploy/genius-bot.service" /etc/systemd/system/genius-bot.service
sudo systemctl daemon-reload
sudo systemctl enable genius-bot

if sudo test -f "$APP/.env"; then
  sudo chown genius:genius "$APP/.env" && sudo chmod 600 "$APP/.env"
  sudo systemctl restart genius-bot
  echo "Started. Watch the log with: journalctl -u genius-bot -f"
else
  sudo -u genius cp "$APP/.env.example" "$APP/.env"
  sudo chmod 600 "$APP/.env"
  echo
  echo "NEXT: put your settings in the .env file, then start the bot:"
  echo "  sudo nano $APP/.env"
  echo "  sudo systemctl start genius-bot && journalctl -u genius-bot -f"
fi
