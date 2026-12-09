---
name: genius-release
description: Ship a Genius Bot change - regenerate docs, run the full test suite, update CHANGELOG, push to GitHub, and tell Wayne the one command to update the server.
---

# Releasing a Genius Bot change

1. **Docs:** `python build_docs.py` (regenerates README snapshot, audits, registers, MANIFEST.json).
2. **Tests:** `HF_HUB_OFFLINE=1 python -m pytest -q`. Every test must pass. Don't skip or weaken tests to get green.
3. **Preflight:** `HF_HUB_OFFLINE=1 DISCORD_BOT_TOKEN=x DISCORD_GUILD_ID=1 python preflight.py` must end READY.
4. **Changelog:** add a `## Part X.Y — YYYY-MM-DD` entry at the top of CHANGELOG.md in plain language.
5. **Commit and push** to `main` on punkgenius84/genius-bot (author punkgenius84; add only the files you changed;
   never `.env` or logs).
6. **Tell Wayne** what changed in a few lines and how to install it:
   - On the server: `bash ~/genius-bot/deploy/update.sh` (pulls, updates packages, restarts, shows status).
   - If he's running it on his PC instead: replace the changed files in `Desktop\waynes_world_after_dark`,
     keep his `.env`, and restart `python bot.py`.
7. If the change needs new `.env` settings, give him the exact lines to add.
8. Ask him to run `/genius-check` in Discord after updating.
