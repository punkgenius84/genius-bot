#!/usr/bin/env bash
# Pull the latest Genius Bot from GitHub and restart it. Run on the server as your login user:
#   bash ~/genius-bot/deploy/update.sh
set -euo pipefail
SRC="$(cd "$(dirname "$0")/.." && pwd)"
APP=/opt/genius-bot
git -C "$SRC" pull --ff-only
sudo rsync -a --delete \
  --exclude .git --exclude .venv --exclude .env --exclude .hf-cache \
  --exclude '*.log' --exclude '*.jsonl' --exclude __pycache__ \
  "$SRC/" "$APP/"
sudo chown -R genius:genius "$APP"
sudo -u genius "$APP/.venv/bin/pip" install -q -r "$APP/requirements.txt"
sudo cp "$APP/deploy/genius-bot.service" /etc/systemd/system/genius-bot.service
sudo systemctl daemon-reload
sudo systemctl restart genius-bot
sleep 10
sudo systemctl --no-pager --lines=20 status genius-bot
