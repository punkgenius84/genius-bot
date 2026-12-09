# Runtime & Privacy Hardening Patch

This is an incremental patch for the current `waynes_world_after_dark` build supplied on 2026-11-10. It intentionally does not replace the knowledge base, Academy guides, or curated resources.

## Included files

- `bot.py` — startup configuration order, threaded semantic work, safe index replacement, passive category allowlist, internal-topic access control, role-ID permissions, ephemeral lessons, timeout handling.
- `.env.example` — complete configuration template with the corrected 300-second cooldown default.
- `.gitignore` — excludes local unanswered-question logs and generated reports.
- `requirements.txt` / `requirements-dev.txt` — runtime and test dependencies separated.
- `README.md` / `DISCORD_OPERATIONS.md` — updated setup, privacy, safety, and operations instructions.
- `test_genius_search.py` / `search_regression_cases.json` — updated regression coverage and public-search expectations.
- `CHANGELOG.md` — dated patch record.

## Install

1. Stop the bot and back up the current project folder.
2. Extract this ZIP into the existing `waynes_world_after_dark` folder, preserving its directory structure and overwriting only the included files.
3. Keep your existing `.env` locally. **Do not replace it with `.env.example`.**
4. Set `MOD_ROLE_ID` in `.env` to the numeric ID of your moderator role. The old `MOD_ROLE_NAME` setting remains as a compatibility fallback.
5. Review `PASSIVE_REPLY_CATEGORIES`. The default is intentionally limited to Technology & Troubleshooting, Developer Tools, AI & Technology, and Networking.
6. Keep `QUESTION_GAP_LOGGING_ENABLED=false` until members have been informed that unmatched question text may be retained locally.
7. Install runtime dependencies with `pip install -r requirements.txt`. For tests, also run `pip install -r requirements-dev.txt`.
8. Run `python -m pytest -q`, then `python preflight.py`, then start with `python bot.py`.

## Security note

The supplied source archive contained a `.env` file. This patch does not include it or copy any credentials. If the token in that archive was a live Discord token, rotate it in the Discord Developer Portal before deployment and store the replacement only in your local `.env`.

## Verification performed here

- `python -m py_compile bot.py preflight.py check_resources.py build_academy_guides.py` — passed.
- `pytest -q` — 140 passed.
- `python preflight.py` — validated 308 knowledge topics, 68 curated resources, and 29 Academy guides. It correctly warned that this environment has no configured token/guild ID and lacks `discord.py` and `sentence-transformers`; no live Discord login was attempted.

## v2.1 correction (2026-11-10)

- Fixed Academy guide coverage validation to validate the full maintained guide catalog, including the internal `Bot` guide, while keeping `Bot / Deployment` excluded from member-facing Academy menus.
- Corrected the secret-file regression test: local `.env` is expected to exist for a configured installation; the test now verifies that `.env` and local gap logs are ignored rather than requiring users to delete their credentials.
- Revalidated the combined patch against the supplied current project archive: 140 tests pass and Python compilation passes.
