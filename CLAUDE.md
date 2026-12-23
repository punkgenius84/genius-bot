# Genius Bot: project rules

Discord knowledge bot for Wayne's World After Dark (owner: Wayne, GitHub punkgenius84).
discord.py 2.x, Python 3.11+. Runs 24/7 on an Oracle Cloud Always Free ARM server (see HOSTING.md),
or on Wayne's Windows PC with `python bot.py`.

## Layout
- `bot.py` — commands (/genius, /genius-search, /academy, /genius-help, /genius-test, /genius-reload, /genius-gaps, /genius-check),
  search (exact → keyword → semantic → lexical), embeds/views, passive replies, security monitor wiring.
- `ai_answer.py` — free hosted AI answers: Gemini models → Groq → Gemma failover, grounding check,
  limits, cache. Same model chain as punkgenius84/xrp-intelligence-feed (`intelligence/llm/hosted.py`).
- `placement_test.py` + `placement_tests.json` — /genius-test placement tests (Electronics 4 levels, Survival 3 levels):
  load, validate and score. Missing or broken file only turns /genius-test off.
- `trivia.py` + `trivia_questions.json` — daily XRP trivia: question bank (validated at load), SQLite scores in `trivia.db`
  (git-ignored), schedule helpers. bot.py posts it, runs the persistent A-D buttons, /trivia-leaderboard, /trivia-stats, /trivia-post.
  Facts that can change (reserves) carry "checked YYYY-MM-DD" in their source.
- `badges.py` — achievement badges (rules + `badges.db`, git-ignored). bot.py counts /genius, /genius-search and
  /academy uses (`note_research`), checks badges after trivia answers, awards Trivia Champion when a new month's
  first question posts. /badges, /badge-give, /badge-take. Badge code must never fail a command. Badge roles (grant_badge_roles, backfill on_ready)
  need Manage Roles and the bot's role above them; failures print once and never raise.
- `general_trivia_questions.json` — general trivia bank (ids start `gen-`). trivia.db posts carry a `track`
  ("xrp" or "general"); scores, streaks and leaderboards are per track. General's top 3 + everyone else hold moving
  titles (badges.TITLES, badges.db `titles`), updated in `update_general_titles()` when a general question posts.
- `opentdb.py` — downloads and cleans Open Trivia DB questions (CC BY-SA 4.0) into general_trivia_opentdb.json
  (git-ignored) in the background; posts never need the network. Keep the attribution on every question.
- `welcome.py` — welcome text for new members (off unless WELCOME_ENABLED; needs Server Members intent).
- `security_monitor.py` — detects posted wallet secrets, wallet/account solicitations and airdrop/giveaway scams.
  Runs locally only. bot.py deletes, DMs, alerts mods and can ban new members who post scams (SECURITY_BAN_*).
- `genius_data.json` — 290 field-guide chapters + 90 redirects. Chapters follow FIELD_GUIDE_CHAPTER_SPEC.md
  and FIELD_GUIDE_QUALITY_STANDARD.md (direct field-manual style, tables, real numbers, sources).
- `build_docs.py` — regenerates README snapshot, audits, registers and MANIFEST.json. A test fails on drift.
- `deploy/` — install.sh, update.sh, genius-bot.service.

## Rules
- Never commit `.env`, `security_events.jsonl`, `unanswered_questions.jsonl` or logs. The bot token, Gemini and
  Groq keys live only in `.env` on the host.
- Never send message text the security monitor scans to any outside service. Never send a question that
  contains a wallet secret to the AI (get_ai_answer and /genius refuse it).
- Bot output must never ping: keep `allowed_mentions=AllowedMentions.none()` on the bot. The one exception is
  the welcome message (`send_welcome`), which pings only the new member (`AllowedMentions(users=[member])`), as Wayne asked.
- Don't break existing behavior: when AI is off or unavailable, everything must work exactly as before
  (topic cards). Wayne swaps files on a live server, so backward compatibility matters.
- Facts in chapters need primary sources; mark anything from memory in REVIEW_NOTES_2026-11-15.md.
- After any change: `python build_docs.py` then `HF_HUB_OFFLINE=1 python -m pytest -q` (all must pass).
- Commit as `punkgenius84 <punkgenius84@users.noreply.github.com>`. No force-push.

## Releasing
Use the `genius-release` skill (.claude/skills/genius-release/SKILL.md).
