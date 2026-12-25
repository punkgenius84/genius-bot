## Part 2.8 — 2026-12-25: trivia answer reset

- New mod command `/trivia-reset member: game:` clears a member's answer on the open question (leave `member`
  empty for your own) so they can answer again. Points from that answer come off. Private reply. Tests added.

## Part 2.7 — 2026-12-23: general trivia, weekly and monthly boards, champions

- **General trivia (new):** a second game in `#general-trivia`, 10 questions a day (every 90 minutes, 9:00 AM to
  10:30 PM ET, configurable). 106 hand-checked questions plus the free Open Trivia DB (CC BY-SA 4.0, no key),
  downloaded once in the background and cleaned (dated, broken or over-long questions dropped): about 3,600
  questions, roughly a year before a repeat. Posts store the question as posted, so reveals work if the bank changes.
- **Leaderboards:** this week, this month (new default) or all time, for both games, with `back:` for any earlier
  week or month. Every board shows last week's and last month's winners. New `/trivia-champions`: last 8 weekly and
  6 monthly winners, and `year:` for most months and most weeks won. The year-end board posts automatically with
  the first question of a new year.
- **Moving titles (new):** 🧠 Genius (1st), 🎓 Savant (2nd), 💡 Smart (3rd) and 🏅 Participation Trophy (everyone
  else who plays), each with a role, following this month's general board by default. They move when someone
  passes the holder (ties keep the holder), update only as a new general question posts, and are re-checked at startup.
- XRP Rookie counts an answer in either game. Market Watcher and Trivia Champion stay XRP trivia badges.
- `trivia.db` is upgraded in place; existing scores stay on the XRP boards.
- Tests: `test_general_trivia.py`, `test_trivia_schedule_boards.py`.

## Part 2.6 — 2026-12-22: badge roles

- Each badge now gives a matching Discord role (XRP Rookie, Crypto Researcher, Market Watcher, Scam Hunter, Trivia
  Champion) so members can show it off in the member list. Missing roles are created with a color each; roles with the
  same names are reused. Roles for badges earned earlier are given at startup. `/badge-take` removes the Scam Hunter role.
- Needs Manage Roles and Genius Bot's role above the badge roles. Without them, one console line says what to fix and
  badges still work. `.env`: `BADGE_ROLES_ENABLED`, `BADGE_ROLES_CREATE`, `BADGE_ROLES_HOIST`, optional `BADGE_ROLE_<NAME>`.
- Tests: `test_badge_roles.py`.

## Part 2.5 — 2026-12-22: daily XRP trivia, badges and welcome message

- **Daily XRP trivia (new):** one question a day in `#xrp-trivia` at 12:00 PM ET (both configurable), A-D buttons,
  one answer per member, 10 points per right answer plus 5 for the first right answer, private feedback, answer
  revealed on the old post when the next one goes up. 74 sourced questions in `trivia_questions.json`; reserve facts
  checked against xrpl.org on 2026-12-22. Scores in `trivia.db`. New commands `/trivia-leaderboard`, `/trivia-stats`
  and (mods) `/trivia-post`. `trivia.py` holds the bank, store and schedule logic.
- **Welcome message (new, off until `WELCOME_ENABLED=true`):** tags each new member once, lists the main channels and
  Server Shop products, and waits for Rules Screening acceptance. Needs Server Members Intent. It's the only message
  that pings, and only the new member. `welcome.py` builds the text.
- **Achievement badges (new):** 🌱 XRP Rookie, 🔬 Crypto Researcher, 📈 Market Watcher, 🛡️ Scam Hunter (mod-given)
  and 🏆 Trivia Champion. `/badges` shows earned badges and progress; badges show on the leaderboard; a trivia answer
  that earns one says so. Mods use `/badge-give` and `/badge-take`. `badges.py`, `badges.db`.
- `SERVER_RULES.md`: suggested rules for Discord's Rules Screening.
- `/genius-help` lists the trivia commands. Clear exit message if Discord refuses a privileged intent.
- Tests: `test_trivia.py`, `test_trivia_flows.py`, `test_badges.py`.
- Fix (same day): trivia and badges now load at startup. They were only loaded when `/genius-test` ran, so the
  bot printed no `[TRIVIA]`/`[BADGES]` line and the commands said they were switched off.

## Part 2.4 — 2026-12-15

**19 new field guides (290 topics total), a new Electronics Academy group, and a new `/genius-test` placement test.** Every guide has a quick-reference card, tables with real numbers, a hands-on tutorial with a quiz and worksheet, and primary sources (U.S. Army survival and land navigation manuals, NPS, NOAA, FAA, CDC, USFS, OpenStax, Fluke, Tektronix, onsemi, Arduino, Espressif, Battery University, ESDA, university safety offices).

- **Outdoor Skills, military and outdoor survival (8):**
  - `survival-priorities-army-method`: STOP, the SURVIVAL acronym, priorities, FM 21-76 water needs, stay or go.
  - `ten-essentials-survival-kit`: NPS Ten Essentials, on-body kit, day pack, trip plan.
  - `survival-signaling-rescue`: mirrors, three fires, ground-to-air code, whistles, 406 MHz beacons.
  - `survival-water-procurement`: water signs, rain, dew, transpiration bags, solar stills, CDC treatment.
  - `military-land-navigation-mgrs`: MGRS and USNG grids, terrain features, azimuths, pace count.
  - `direction-finding-without-compass`: shadow stick, watch, Polaris, moon, improvised compass.
  - `water-survival-rip-currents-cold-water`: rips, Florida beach flags, 1-10-1, HELP and huddle.
  - `camp-tool-safety-ax-knife-saw`: Forest Service ax manual, saws, knife handling.
- **Electronics (new group, 11 guides in 4 levels):**
  - Level 1 Basics: `electronics-fundamentals-ohms-law`, `multimeter-basics`, `soldering-basics`.
  - Level 2 Components: `resistors-capacitors-inductors`, `diodes-leds-transistors`, `batteries-power-supplies`.
  - Level 3 Circuits: `ac-circuits-transformers`, `op-amps-analog-circuits`, `microcontrollers-digital-logic`.
  - Level 4 Advanced: `oscilloscope-basics`, `electronics-troubleshooting-repair`.
- **`/genius-test` (new command):** a private multiple-choice placement test for Electronics (16 questions, 4 levels) or Survival (12 questions, 3 levels). It scores each level, places the member at the highest level they pass in order (70% pass mark), lists what to review, and opens the recommended guides. Answers live only in the Discord view; nothing is saved or sent anywhere. Questions are in `placement_tests.json`; scoring is in `placement_test.py`. If the file is missing or broken, only `/genius-test` turns off.
- `/genius-help`, the `/academy` welcome text and the bot's own command guides now list `/genius-test` (8 slash commands).
- New Academy guide for Electronics; the menu now has 17 groups. The Outdoor Skills guide's study map lists the new survival lessons.
- 36 new search regression cases; 10 new placement tests. 597 tests (with the airdrop scam update).

## Security update — 2026-12-15: airdrop scam protection

**The security monitor now catches airdrop and giveaway scams and bans the new members who post them.**

- **What it catches:** a "claim free XRP", "airdrop is live", "free 5000 XRP giveaway" or "you're eligible" lure paired with a link, Discord invite, "DM me", Telegram or WhatsApp contact, or @everyone; "connect/validate/sync your wallet" bait; and "send 100 XRP, get 200 back" or "double your XRP" giveaways.
- **What it leaves alone:** normal airdrop talk ("when is the Flare airdrop?", airdrop taxes), warnings ("beware of fake airdrop links", "PSA: scam link going around"), and links to official sites (xrpl.org, ripple.com, xaman.app, flare.network, explorers). A look-alike such as `xrpl.org.claim-airdrop.com` still counts as a scam link.
- **What it does:** deletes the message, DMs the author, posts an airdrop safety note in the channel, alerts moderators (now with how long the member has been in the server), and bans members who joined in the last 7 days, also removing their last hour of messages. Older members are deleted and warned but not banned; the alert says so. Moderators are never banned. A member checking a link ("is this airdrop site real?") stays up and only goes to moderators.
- **Settings:** `SECURITY_BAN_SCAMMERS`, `SECURITY_BAN_CATEGORIES`, `SECURITY_BAN_MAX_MEMBER_DAYS`, `SECURITY_BAN_DELETE_MESSAGE_HOURS` (see `.env.example`). The bot needs the **Ban Members** permission, with its role above member roles.
- Detection still runs locally; no message text leaves the server.

## Part 2.3 — 2026-12-14

**17 new field guides (271 topics total) and a new Academy group, Home & DIY.** Each guide has a quick-reference card, tables with real numbers, sources and a hands-on tutorial with a quiz and worksheet. Facts were checked against primary sources (IMF, SWIFT, World Gold Council, CDC, OSHA, NCHFP, UF/IFAS, Florida DOH and statutes, CPSC, EPA, FTC, CFPB, xrpl.org, Ripple, SEC).

- **XRP:**
  - `xrp-sec-case-history`: what the court decided, the Aug 2025 final $125M judgment, appeals dismissed.
  - `xrpl-evm-sidechain`: mainnet June 30, 2025, XRP gas, chain ID 1440000, Axelar bridge, risks.
  - `xrpl-explorer-reading`: account pages, reserves, result codes, delivered_amount and the partial payment scam, missing deposits.
- **Crypto Finance:** `bitcoin-fundamentals` (supply, halvings, mining, nodes, self-custody).
- **Banking & Finance:**
  - `credit-scores-reports`: FICO factors, free weekly reports, disputes, medical debt rule status, rebuilding.
  - `de-dollarization-reality-check`: IMF COFER Q2 2026, SWIFT tracker, central bank gold, BRICS and mBridge facts, a dashboard.
- **Home & DIY (new group):**
  - `private-well-water-system`: testing, pressure tanks, shock chlorination, flooded wells.
  - `home-electrical-basics`: circuits, GFCI and AFCI, aluminum wiring, Florida owner rules.
  - `home-plumbing-basics`: leaks, toilets, drains, water heater scald safety.
  - `wood-framing-basics`: stud walls, plates, headers, notching limits, Florida wind and permits.
- **Practical Mechanics:**
  - `obd2-diagnostics`: codes, freeze frame, readiness monitors, fuel trims, ELM327.
  - `chainsaw-safe-operation`: PPE, OSHA fueling and starting rules, kickback, storm cleanup cut order, felling limits.
- **Food, Foraging & Harvest:**
  - `water-bath-canning`: NCHFP-tested steps, acid rules, altitude, seals, storage.
  - `florida-vegetable-gardening`: UF/IFAS regions and calendar, sandy soil, nematodes.
- **Outdoor Skills:** `florida-venomous-snakes-alligators` (ID, bites, CDC first aid, FWC alligator rules).
- **Preparedness:** `grid-down-sanitation` (emergency toilets, CDC bleach ratios, septic after floods).
- **Tech & Troubleshooting:** `linux-command-line-basics` (files, permissions, apt, systemd, logs, SSH).
- New Academy guide for Home & DIY; the menu now has 16 groups. The group test was updated to match.
- 17 new search regression cases. Every new guide is in search, /academy and passive replies.
- 522 tests.

## Part 2.2.1 — 2026-12-14

- The repo `punkgenius84/genius-bot` is now public. The `genius-bot-github` and `github-hosting` guides now say so, and their advice matches a public repo: free secret scanning and push protection, no deploy key needed to pull, and what "no license" means.
- History audit before going public: no `.env`, keys, tokens, webhooks, server IDs or real email addresses in any commit.

## Part 2.2 — 2026-12-14

- **New `/genius-help` command.** A private card with plain-English directions for members: how to ask, browse, search, use the guide buttons, talk to the bot in chat, and stay safe with seed phrases. Moderators also see their three tools. No pings. Two new tests make sure it fits Discord's limits and lists every member command.
- The bot's own guides (command sync, secure bot build) now say 7 slash commands.
- 505 tests.

## Part 2.1.1 — 2026-12-14

- **Fed & Treasury guide:** new section "When yields rise and the dollar falls": term premium, selling of US assets, import-driven inflation, the April 2025 example, and how to tell it apart from normal Fed-cut moves. Added search phrases (bond yields, weak dollar, term premium, treasury yields), so questions like "why do bond yields rise when the dollar weakens" reach this guide and the AI gets it as context.
- **`/genius-reload` now clears cached AI answers**, so answers written from old chapter text don't linger for up to 6 hours after a knowledge update. Two new tests.
- New search regression case. 503 tests.

## Part 2.1 — 2026-12-14

**16 new field guides (254 topics total), each with a quick-reference card, sources and a hands-on tutorial.** Every guide was cross-checked against primary sources (Federal Reserve, Florida DOR and statutes, FBI IC3, FCC eCFR, DOJ, xrpl.org).

- **Markets & trading:**
  - `crypto-leverage-liquidations`: margin math, funding, heatmaps, US rules.
  - `order-types-stop-losses`: order types, fees, slippage, position sizing.
  - `technical-analysis-reality-check`: published research plus this server's own XRP backtests.
  - `physical-gold-silver`: premiums, fakes, storage, taxes; Florida's bullion exemption at any price since Aug 1, 2025.
  - `fed-treasury-macro-basics`: FOMC, the Dec 9, 2026 hike to 4.00–4.25%, Treasury buybacks, DXY, release calendar.
- **XRPL:**
  - `xrpl-validators-amendments`
  - `xrpl-new-features-2026`: live/not-live status table, clawback check.
  - `xrpl-checks-channels-nfts`
  - `xaman-wallet-setup`
- **Family comms & grid-down:**
  - `gmrs-frs-family-radio`
  - `meshtastic-off-grid-messaging`
  - `noaa-weather-radio-scanners`: SAME codes, Fla. Stat. 843.16 scanner rule.
  - `home-backup-power`: sizing, well pumps, interlock vs transfer switch, 3-day hurricane plan.
- **Security:**
  - `ai-voice-deepfake-scams`: family safe word, call-back rules.
  - `crypto-holder-physical-safety`: wrench attacks, staying off target lists.
  - `router-vpn-kill-switch`: WireGuard and kill switch on GL.iNet Flint 2.
- **Academy and search:** each guide is in its Academy subject group, and search tests now cover a natural question for every new topic.
- **Cards:** quick-reference cards now prefer a guide's "real-world numbers" or status table over its gear list.
- 501 tests.

## Part 2.0.1 — 2026-12-13

- **Question-gap log never stores a wallet secret.** If a question contains a seed phrase or private key and the security monitor couldn't delete it (for example, the bot lacks Manage Messages), the gap log now skips it instead of writing it to disk. New test.
- 485 tests.

## Part 2.0 — 2026-12-13

- **Every topic has a picture now.** All 238 guides open with an image: 42 custom diagrams for the biggest topics (stablecoins, wallet backups, scams, radio, power and more) and a quick-reference card for every other guide. Cards are built from each guide's own key-numbers table and fast-path steps, so they never say anything the guide doesn't. The 5 hand-made images (pizza guide, dust attacks, wallet backup, seed phrase storage, 72-hour kit) stay first; SIM swap and 3-2-1 backups now open with their new diagrams. Images ship with the bot, so nothing depends on outside links.
- **Freshness pass on every guide.** All 238 chapters were re-checked for things that change: laws, rules, deadlines, prices, product specs and statistics. 484 fixes across 150 chapters, each with a source, for example:
  - the GENIUS Act rules from the OCC and FDIC (in effect Jan 18, 2027, with no pass-through insurance for stablecoin holders);
  - the CLARITY Act's failed Senate vote on Sept 15, 2026;
  - the October 2026 Binance hack as a proof-of-reserves lesson;
  - the IRS midyear 2026 mileage rate;
  - 1099-DA basis rules;
  - 2025 AHA infant CPR;
  - NHTSA 2025 recall numbers;
  - generator CO shutoff standards.
  Every change is listed in `docs/FRESHNESS_PASS_2026-12.md`. Facts that couldn't be confirmed were left as they were and noted in REVIEW_NOTES.
- **Bot chapters match the bot**: six slash commands (`/genius-check` included), `MOD_ROLE_ID`, and the private GitHub repo.
- **Server fix**: the crash-loop limit in `deploy/genius-bot.service` moved to the `[Unit]` section, where systemd actually reads it.
- Image tools (`tools/make_topic_images.py`, `tools/imagekit.py`) can re-render cards after any chapter edit. They need Pillow (now in requirements-dev.txt); the bot just ships the PNGs.
- 484 tests.

## Part 1.9 — 2026-12-09

- **Fact-check replies.** When someone posts a statement that a field guide clearly contradicts, the bot replies with a short, friendly "🔎 Quick fact check", cites the guide and adds a Read-the-full-guide button. The AI must return an explicit verdict; it only replies on CONTRADICTED, with numbers that appear in the guide. Skips questions, opinions, predictions, personal posts, links and anything the security monitor flagged. Separate limits from questions: one check per channel per minute, 10-minute quiet period after a correction, 15 per member and 150 per server a day. `AI_FACT_CHECK=false` turns it off.
- **Passive replies cover every public group** (`PASSIVE_REPLY_CATEGORIES=all` by default). Bot / Deployment stays moderator-only; disclaimers still apply.
- **Security monitor unchanged and still first.** Posted secrets and seed/key requests are still deleted, the author DM'd and mods alerted before any AI step runs. New tests drive real messages through the full handler to prove it, and flagged messages never get a second (AI) reply stacked on the monitor's warning.
- 484 tests.

## Part 1.8 — 2026-12-09

- **Free hosted AI answers** (`ai_answer.py`). Questions get a short answer written from the best-matching field guides, citing them, with a button to the full guide. Chain: Gemini models → Groq → Gemma, each resting while rate limited or out of daily quota; topic cards if all are unavailable. Invented numbers are rejected. Direct questions no guide covers get a labeled general answer; passive replies never do. Per-member and server daily limits, 6-hour answer cache. Questions containing wallet secrets are refused and never sent.
- **Bot output can't ping anyone**: `allowed_mentions` is off bot-wide.
- **`/genius-check`** (moderators): AI chain status and an optional live AI test, remote and local image check, security monitor settings, alert-channel and Manage Messages permission check per channel, and the monitor's detection self-test. `show_images:True` previews every image topic.
- **Wikimedia images**: the 7 `Special:FilePath` redirect links are resolved once at startup to the direct file, because Discord doesn't reliably follow redirects for embed images. A missing image (404) is hidden instead of showing a broken box. `AmateurRadioAntenna.JPG` appeared missing during this update; `/genius-check` confirms it on the live bot.
- **24/7 hosting**: `HOSTING.md` (Oracle Cloud Always Free, from Windows), `deploy/install.sh`, `deploy/update.sh`, `deploy/genius-bot.service`. Sized 1 OCPU / 3 GB so Oracle's idle-reclaim rule (CPU, network and memory under 20% for 7 days) doesn't trigger.
- **Fact checks**: oracle-hosting chapter now covers idle reclaiming and sizing; BOD 26-04 and NIST IR 8547 confirmed; remaining review notes updated.
- **Cleanup**: 43 old phase/ledger files that Part 1.7 had moved to `docs/history/` were still at the top level of the installed folder (identical copies); removed.
- 468 tests (new `test_ai_answer.py`, 28 tests).

## Part 1.7 — 2026-11-22

- **Bug fix:** a long answer with an image used to point every continuation page at an image file that was only uploaded with page 1. Now only page 1 shows it.
- **New `test_discord_flows.py`** (14 tests, fake Discord objects, no token):
  - presses every button on every topic card and Academy view for all 238 topics
  - pages through Learn and Tutorial for every image topic
  - checks that every `attachment://` image is uploaded in the same message
  - tests the security monitor end to end: deleting secrets and solicitations, category DMs, mod alerts that never ping, question-form leniency, safety-advice ignore, moderator exemption, missing Manage Messages, closed DMs, cooldown, and edited messages
- **Generated docs:** `build_docs.py` regenerates the README snapshot, KNOWLEDGE_BASE_AUDIT, SOURCE/RESOURCE/ACADEMY registers and MANIFEST.json (counts + SHA-256). A test fails if they drift. Stale 326/320/68 counts are gone, and the old phase audits and ledgers moved to `docs/history/`.
- **Resources:** the last 6 unreviewed resources are now reviewed (ARRL ARES Task Book v3.0, FEMA ICS 213 and forms index, USDA leftovers, FoodSafety.gov temperatures, King Arthur pizza), and 3 URLs were updated. 74/74 resources are reviewed.
- **Fact fixes:**
  - Discord privileged intents now apply at 10,000 unique users (since June 2026), not 100 servers.
  - FCC SIM-swap compliance dates: Dec 17–18, 2026.
  - Token Escrow is confirmed live (Feb 12, 2026).
  - The PTES source now uses https.
  - Final-wave review notes were added to REVIEW_NOTES.
- README security table updated for the delete + DM behavior. DISCORD_OPERATIONS has a 10-minute live checklist.

## Part 1.6 — 2026-11-16

- Category disclaimers on every answer, tutorial, learning page and subject guide footer: finance (crypto/XRP/banking), legal/tax (tax/LLC/trust), medical/food (first aid, foraging, preservation), authorized-testing (pentesting).

## Part 1.5 — 2026-11-16

- All 238 topics now at field-guide quality: final 36 rebuilt (Defensive Security OWASP Top 10 2025 set, threat modeling, secrets, CI/CD, API security, Discord bot security; all Bot / Deployment ops docs grounded in current code incl. the security monitor).
- preflight: Message Content intent line now reflects the security monitor.
- README: intent note covers the security monitor; Python 3.11+ recommended (3.10 is EOL).
- .env.example: MOD_ROLE_ID and PASSIVE_REPLY_CATEGORIES documented.
- .gitignore: rotated logs, .hf-cache/, resource_check_report.json.

## 2026-11-12 — Phase 7 subject tutorial expansion

- Added 17 net new structured tutorials across XRPL operations, Discord/GitHub deployment security, defensive testing, banking/identity protection, and computer-security response; replaced three existing tutorials with deeper task-specific workflows.
- Updated XRPL reserve guidance to use validated `server_info` fields and `account_info.OwnerCount`, with dated Mainnet figures and a warning that reserve settings can change.
- Added current official XRPL, GitHub, Discord, CISA, FDIC, SIPC, FTC, OWASP, and vendor documentation references.
- Preserved all 326 topic IDs, 30 Academy guides, curated resource records, five-command interface, and image support. Structured tutorials: 102; remaining topics retain their Learn overview.
- Validation: 167 tests passed; Python compilation and preflight knowledge/resource/guide checks passed. No live Discord connection or command sync was performed.

# Changelog

## 2026-11-12 — Estate administration and crypto records expansion

- Release snapshot: actual 326-topic knowledge base; 30 Academy guides.

- Added `probate-basics` and `durable-power-of-attorney` with jurisdiction-aware explanations, Florida statutory references, practical worksheets, and stop conditions.
- Expanded `cost-basis` with current IRS digital-asset lot-identification guidance, FIFO/specific-identification distinctions, broker instruction timing, fee treatment, and a structured reconciliation tutorial.
- Rebuilt `crypto-transfers` as an evidence-first procedure for matching own-wallet movements and separately recording fees.
- Expanded `multisig` into a structured signer recovery and governance drill.
- Updated the tutorial renderer to show verification criteria, worksheet fields, and structured practice-scenario prompts.
- Regenerated the 30 Academy subject guides and added regression coverage for the new topics and tutorials.


## 2026-11-10 — Academy command and instructional image correction

- Consolidated all structured learning, tutorials, and curated resources under `/academy`.
- Removed duplicate member-facing `/learn`, `/tutorial`, `/resources`, `/genius-categories`, `/genius-list`, and `/ask` slash commands; `/genius` remains the single direct Q&A command.
- Added topic-specific image rendering to Academy lesson and tutorial embeds, including captions, alt text, creator/license attribution, and source links.
- Added exact full-keyword phrase matching before semantic retrieval so `/genius pizza` resolves to the Pizza Reference Guide instead of an unrelated semantically adjacent topic.
- Added regression tests for pizza routing, topic-bound image rendering, and command consolidation.

## 2026-11-10 — Runtime, privacy, and passive-reply hardening

- Load `.env` before reading any environment variables so `QUESTION_GAP_LOGGING_ENABLED` and all other settings work as documented.
- Run semantic-index construction during `/genius-reload` and per-message semantic encoding in worker threads; build replacement index state before publishing it, preserving the previous index if rebuilding fails.
- Restrict unsolicited passive replies to the configurable low-risk `PASSIVE_REPLY_CATEGORIES` allowlist. Safety-critical, financial, tax, legal, and security subjects remain available through deliberate mentions and slash commands.
- Restrict all `Bot / Deployment` knowledge to moderator/Manage Server access across combined search, autocomplete, search results, categories, topic lists, Academy navigation, related-topic links, and passive replies. Internal-topic responses are private.
- Make `/learn` and `/tutorial` ephemeral; disable pagination controls when their five-minute views expire.
- Add `MOD_ROLE_ID` support with a legacy role-name fallback and consolidate reload/gap permission checks through `can_manage_genius`.
- Complete `.env.example`; correct `AUTO_REPLY_COOLDOWN` to 300 seconds; document channel allow/deny lists, cooldowns, passive categories, gap logging, and query-text debug logging.
- Ignore `unanswered_questions.jsonl`; move pytest to `requirements-dev.txt`; update README and Discord operations guidance.
- Update regression expectations so the internal deployment tutorial is not returned to ordinary members.
- Verification: Python compilation passed; 140 automated tests passed. Preflight validated all 308 topics, 68 curated resources, and 29 Academy guides. Live Discord checks were not possible in this build environment because the uploaded `.env` was excluded and Discord/semantic runtime dependencies are not installed.

## 2026-11-07 — Fix curated-resource loader case-sensitive topic IDs

- Fixed startup failure for `ripple-rlusd-terms` and `ripple-rlusd-transparency`: the loader previously treated topic IDs that differ only by case as duplicates.
- The knowledge base intentionally contains distinct `rLUSD` and `rlusd` identifiers, so resource-tag uniqueness now rejects only exact duplicate IDs while preserving exact case-sensitive topic references.
- Added regression coverage for both case-distinct IDs, exact duplicate rejection, all resource topic references resolving to the knowledge base, and executing the actual loader against the complete release catalog.
- Validation: `python -m py_compile bot.py`; `pytest -q`; full resource-catalog validation.

## 2026-11-07 — Academy subject-menu pagination fix

- Fixed a Discord UI limit defect: the 307-topic knowledge base currently generates 29 top-level Academy subject areas, but Discord select menus allow at most 25 options.
- Added paginated subject selection with Previous subjects / More subjects controls; topic-level pagination remains unchanged.
- Added regression checks proving the current category count exceeds the Discord limit and that category paging is wired into the view.
- Validation: `python -m py_compile bot.py`; `pytest -q`.

## 2026-11-06 — Search regression suite expansion

- Added a versioned `search_regression_cases.json` corpus with 22 natural-language positive prompts and six abstention/wrong-topic checks spanning outdoor skills, LLCs/trusts, stablecoins, home networking, crypto custody, banking, tax, Discord, and XRPL.
- Added exhaustive exact-identifier and exact-title retrieval tests for all 261 knowledge topics.
- Regression testing exposed a case-normalization collision between the distinct `rLUSD` and `rlusd` topic identifiers. Exact case-sensitive slugs now take precedence before normalized alias matching in combined, lexical, and passive lookup paths.
- Added structural checks for unique prompts and valid expected topic keys.
- Verification: 70 automated tests passed; Python compilation passed. No live Discord connection or deployment performed.

## 2026-11-06 — Outdoor skills coverage and retrieval regression

- Added a complete, sourced outdoor campfire topic covering local restrictions, safe site preparation, tinder/kindling/fuel, lighting, supervision, and drown-stir-drown-feel extinguishing.
- Updated the former fire-query regression: “How do I build a fire?” now returns the campfire guide and must never return the Discord bot tutorial.
- Added the reverse regression: Discord bot build questions still return the Discord-specific guide, not the campfire entry.
- Tightened lexical identity matching to use topic slugs, titles, categories, and keywords rather than generic summary prose; normalized title weighting so broad concepts beat narrower subtopics on short queries.
- Added LLC-formation and home-Wi-Fi-security aliases; renamed the general stablecoin entry to the singular canonical title for reliable lookup.
- Current knowledge base: 261 topics across 26 categories; 92 topics have at least one source URL.
- Verification: 66 automated tests passed; Python compilation passed.
- Direct HTTP checks for the three campfire references were inconclusive in this environment; the URLs are not marked as independently HTTP-verified.

# Changelog

## Waynes World After Dark rebuild

- Renamed project identity and documentation to Waynes World After Dark.
- Expanded knowledge base from 227 to 248 topics.
- Added concise summaries to all 248 topics for more useful semantic indexing.
- Added source and related-topic metadata to the expanded entries and curated cross-links for key existing topics.
- Added procedural guides for Windows troubleshooting, home networking, phishing response, account recovery, API-key rotation, Discord bot setup, Python environments/logging, Git workflows, wire fraud prevention, credit freezes, and basic personal finance.
- Made semantic search optional at runtime; model/dependency failures now fall back to lexical search rather than stopping startup.
- Added lexical fallback to `/genius-search` and passive replies.
- Fixed passive replies so weak semantic matches do not suppress a strong lexical match.
- Added guild slash-command synchronization at startup.
- Added knowledge JSON validation before replacing the live database.
- Added answer source/related fields and Discord embed-length protection.
- Replaced string-presence-only checks with ten structural/regression checks.
- Removed the uploaded `.env`, old backups, and unexplained zero-byte files from the distributable package.


## 2026-10-29 — Reliability and knowledge expansion

- Expanded the knowledge base from 248 to **262 topics** with 14 practical guides covering Windows Defender scans, System Restore, Windows crash diagnostics, file recovery, email authentication, AI answer verification, remote-support scams, router administration, safe downloads, financial alerts, smart-home security, Windows account hardening, credential stuffing, and safe cloud sharing.
- Added source links and related-topic links to each new guide.
- Fixed passive auto-replies to enforce the stricter `PASSIVE_SEMANTIC_THRESHOLD` instead of accidentally using the explicit-command threshold.
- Updated `/genius-search` to discard below-threshold semantic results and try the conservative lexical fallback before reporting no confident match.
- Fixed literal `\n` display artifacts in long-answer truncation and source lists.
- Changed `/genius-list` to paginate all topics (35 per page) rather than silently truncating the list.
- Added regression tests for the passive threshold, semantic result filtering, topic pagination, and multiline embed rendering.
- Validation: `python -m py_compile bot.py`; `python -m pytest -q` — **15 passed**.


## 2026-10-30 — Retrieval and runtime hardening

- Exact topic slug/title matches now win before semantic nearest-neighbor matching, preventing an approximate result from overriding a direct request.
- Reworked lexical scoring to ignore common question filler, avoid duplicate weighting, and prioritize title/keyword overlap and exact phrase matches.
- Answers with no source links now display an explicit source-gap warning instead of silently appearing sourced.
- Passive reply cooldowns are now scoped to guild + channel + user rather than globally per user; failed Discord sends no longer consume the cooldown.
- Added bounded cleanup for the passive cooldown cache in long-running sessions.
- Hardened environment parsing: malformed passive thresholds fall back safely, thresholds are clamped to 0–1, top-K is constrained, and negative cooldowns are rejected by clamping to zero.
- Strengthened knowledge validation for non-empty keyword strings, HTTP(S)-only source links, and valid non-self related-topic references.
- Added regression tests for exact-match precedence, stopword-aware lexical search, source-gap disclosure, and cooldown isolation.
- Validation: `python -m py_compile bot.py`; `pytest -q` — **20 passed**.


## 2026-10-30 — Production readiness and bot setup guides

- The historical entry claimed 264 topics; the uploaded release-candidate JSON was later measured at 260 topics. The audit and README now use the actual 260-record snapshot.
- Corrected Gateway intent configuration: Message Content is requested only when passive replies are enabled, allowing slash-command-only deployments to run without the privileged intent.
- Extended `/genius-list` pagination range to support future knowledge-base growth.
- Added guidance to `/genius-search` showing how to open a full answer from a result title.
- Updated the knowledge-base audit with answer-length profile, source coverage, category counts, and remaining review blockers.
- Removed generated Python/pytest caches from the distributable archive.
- Validation: `python -m py_compile bot.py`; `pytest -q` — **25 passed**.

## 2026-10-30 — Knowledge-base consolidation pass

- Consolidated four high-confidence duplicate topics while preserving former titles as searchable keywords.
- Expanded canonical guidance for software supply-chain security, Discord bots vs webhooks, XRPL transaction fees, and 3-2-1 backups.
- Preserved related-but-distinct topics and added cross-links rather than performing risky automatic merges.
- Normalized obvious category-label variants, reducing category labels from 34 to 25.
- Regenerated the knowledge-base audit and added regression tests for aliases, category normalization, and related-link integrity.

## 2026-10-30 — Primary-source coverage pass

- Added relevant IRS, CISA, FTC, and Discord official references to 13 high-value knowledge entries.
- Updated the Discord privileged-intent guidance to remove the obsolete 100-server statement and reflect Discord's June 2026 user-threshold announcement.
- Clarified Form 1099-DA effective-date and field-coverage caveats.
- Added regression coverage for the source additions and current Discord intent-policy wording.


## 2026-11-05 — Merge, packaging, and embed-safety rebuild

- Adopted the newer Waynes World After Dark bot architecture and knowledge base as the canonical foundation.
- Reviewed the four v5-only concepts against the newer canonical entries; preserved their former titles and search phrases as aliases rather than creating duplicate topic records.
- Hardened answer embeds to stay below Discord's aggregate embed budget with a safety margin, preserve complete source URLs, and accurately label semantic similarity as retrieval similarity rather than factual confidence.
- Tightened knowledge validation for optional summaries and source URL whitespace/length.
- Corrected the stale 264-topic documentation claim to the actual 261-topic JSON snapshot.
- Release packaging excludes `.env`, backups, caches, and unrelated zero-byte files; `.env.example` is the only environment template.


## 2026-11-05 — High-risk knowledge corrections

- Corrected crypto tax-loss-harvesting guidance: no blanket wash-sale exemption; distinguish virtual currency property from tokenized securities subject to IRC §1091.
- Rewrote state crypto tax, residency, charitable contribution, Section 1031, and Puerto Rico Act 60 guidance to remove unsupported certainty and add current-source caveats.
- Updated FinCEN BOI, FDIC insurance, digital-asset inheritance, and 1099-DA guidance.
- Improved seed-phrase, account-recovery, and SIM-swap instructions; added authoritative source links.
- Added high-risk regression tests.
- Validation: 38 tests passed; 260 topics; 81 topics with at least one source URL.


## 2026-11-05 — Knowledge depth expansion, pass 2

- Expanded 13 high-priority tax, LLC/trust, retirement, banking, custody, and DeFi topics with practical workflows and risk checks.
- Replaced the prescriptive Roth-conversion recommendation with balanced educational guidance and explicit prohibited-transaction cautions.
- Added primary/official references and cross-links; added regression coverage for depth and consistency.


## Discord conversation behavior update — 2026-11-05

- Added configurable message-reply modes: `off`, `mentions`, `questions`, and `hybrid`.
- Direct mentions and replies to bot messages are recognized separately from passive questions.
- Passive replies now require question-like content, a stronger retrieval match, and channel permission.
- Added per-channel passive cooldown, separate direct-reply cooldown, and optional channel allow/deny lists.
- Increased default passive per-user cooldown from 45 to 300 seconds to reduce interruptions.
- Avoids unsolicited replies when a message mentions another member.
- Documented Discord commands, recommended channel setup, and behavior limitations.


## 2026-11-06 — Genius Bot identity and learning workflow

- Clarified product naming: Genius Bot is the Discord bot; Waynes World After Dark is the server.
- Added `/learn` for learning-oriented explanations from the local knowledge base.
- Added `/tutorial` for topic guidance and attached source links, with explicit limits on what link presence proves.
- Added `check_resources.py` to audit HTTP(S) source-link reachability; blocked/rate-limited responses are reported as inconclusive.
- Updated Discord operating documentation to distinguish direct requests, passive participation, learning, and resource discovery.

## 2026-11-06 — Conversation feedback and knowledge-gap review

- Added optional local logging for questions that receive no confident match.
- Added moderator-only `/genius-gaps` review, delivered ephemerally.
- Logging is disabled by default, stores no author user IDs, truncates captured text, and caps the log at 2,000 entries.
- Added privacy and moderation guidance; unmatched questions are never automatically added to the knowledge base.
- Validation: Python compilation passed; 53 automated tests passed.

## 2026-11-06 — Curated learning resources and conversation participation

- Added `curated_resources.json`, a separate resource catalog with topic tags, publisher, resource type, audience, trust level, dated link-status field, and an independent content-review status.
- Seeded the catalog with XRPL official documentation and tutorials, XRPL Learning Portal, an XRPL AMM developer tutorial, and Trezor's official learning center. All remain explicitly `not_reviewed` for actual content; link reachability is not represented as endorsement.
- Added `/resources topic:` for private resource discovery and integrated curated matches into `/tutorial`.
- `/genius-reload` and startup now load the resource catalog as well as the knowledge base.
- Expanded passive intent phrases to include clear discussion invitations (e.g. asking whether anyone knows a subject or has used a tool). Passive replies still require a strong retrieval match and existing channel/user cooldown controls; bare topic mentions alone do not trigger replies.
- Extended `check_resources.py` to check curated-library URLs as well as topic source links, preserve topic/resource metadata, and report changed redirect destinations separately. It never changes content-review status.
- Validation: Python compilation passed; pytest — 56 passed.


## 2026-11-06 — Curated resource library expansion

- Expanded the separate learning catalog from 5 to 23 entries across XRPL, federal digital-asset tax guidance, Form 1099-DA, basis and Form 8949, FinCEN, FDIC deposit insurance, CFPB wire/scam education, FTC crypto and recovery scams, NIST small-business cybersecurity, and Apple/Microsoft account security.
- Added dated link-check provenance (`last_link_checked` and `last_link_check_method`) and surfaced trust level, resource type, publisher, and content-review status in link-audit reports. Search-index evidence is explicitly distinguished from direct HTTP verification.
- Kept all entries `not_reviewed`; current search-index presence is not proof of direct HTTP availability or human content review. The local direct-HTTP checker timed out in this environment, so no successful direct HTTP audit is claimed.
- Added regression assertions for unique HTTPS URLs, required metadata, dated link checks, and key coverage areas.

## Search relevance hardening — 2026-11-06

- Fixed a false-positive retrieval path where a generic word such as “build” could cause an unrelated Discord-bot tutorial to answer a question about building a fire.
- Lexical retrieval now scores topic identity (slug, title, category, keywords, and short summary) rather than matching arbitrary words buried in long answer text.
- Multi-word questions require at least two topic-identifying terms; one generic shared word is insufficient.
- Semantic results now also require topic-anchor support, and the matcher can skip an unsupported top result in favor of a lower-ranked supported result.
- `/genius-search` applies the same topic-anchor check.
- Added regression tests for the fire/Discord mismatch and positive matches for Discord security, seed phrases, and XRPL trust lines.


## Search regression corpus is now executed — 2026-11-06

- Pytest now loads and executes `search_regression_cases.json`; the corpus is no longer merely a documented list.
- Positive cases assert the expected topic, negative cases assert abstention, and forbidden-topic cases assert that the specified wrong topic is not returned.
- Added exact-case identifier regressions for `rLUSD` / `rlusd` and safe handling of empty or punctuation-only input.
- Updated release documentation and audit snapshot with current measured counts and explicit semantic-model/live-Discord test limitations.


## 2026-11-06 — Curated resource integrity hardening

- Resource loading now rejects duplicate IDs (case-insensitive) and duplicate URLs.
- Resource URLs must be clean HTTPS values; topic tags must be non-empty strings without duplicates.
- A resource cannot be marked `reviewed` without both a review date and reviewer identity.
- Added regression checks for resource integrity and all 261 topic slugs/titles.
- No catalog entry was promoted to reviewed; all existing review states remain unchanged.

- Added `preflight.py` to check local dependencies, required Discord configuration, knowledge data, and curated-resource integrity without connecting to Discord or exposing the bot token. Optional `--test-model` performs an explicit model load/encode check.


## 2026-11-06 — Outdoor preparedness and amateur radio expansion

- Expanded the knowledge base to 277 topics (actual 277-topic release-candidate count) with Scoutcraft, navigation, knots/lashings, shelter, water safety, outdoor first aid, heat illness, emergency kits, household plans, hurricane/flood readiness, food/water storage, amateur-radio licensing, repeaters, ARES, antenna/power safety, Leave No Trace, and weather safety.
- Added 10 candidate authoritative learning resources, explicitly unverified until link and content review.
- Added 16 positive retrieval regressions and cross-domain negative cases.
- Kept all curated resources in `not_reviewed`; new candidate URLs are `not_checked`.


## 2026-11-06 — Guided learning navigation

- Added `/academy`, an interactive private learning browser with top-level subject groups, topic selection, and clear Learn / Tutorial / Resources actions.
- Grouped detailed subcategories (for example, Outdoor Skills / Survival and Amateur Radio / Operations) into browsable subject areas without losing the underlying topic categories.
- Added topic pagination to respect Discord's 25-option select-menu limit, including large areas such as Computer Security, Crypto Security, and XRP.
- Kept existing slash commands available for direct access; documented the guided flow in the README.


## 2026-11-06 — Practical mechanics, foraging, wild harvest, and food preservation

- Expanded the knowledge base to an actual 296-topic release candidate with 19 additional topics.
- Added basic automotive maintenance, tire safety, battery testing/jump-start precautions, portable generator sizing and safe operation, generator maintenance, small-engine troubleshooting, and carburetor fundamentals.
- Added safe wild-plant identification, wild mushroom risk, preparation of positively identified plants, wild-game field handling/cooling/cooking, and wild-caught fish cleaning/icing.
- Added food-preservation fundamentals, creek-cooling limitations, salt-curing safety, pressure canning of low-acid meat/fish, fish smoking/drying, and camp cooking hygiene.
- Added 12 candidate topic-tagged resources from CPSC, NHTSA, CDC, USDA FSIS, UF/IFAS, NCHFP, university extension, and manufacturer support. New links remain `not_checked`; all resources remain `not_reviewed`.
- Added 19 positive retrieval regressions for the new topics.
- Safety wording emphasizes: generators outdoors at least 20 feet from buildings per CPSC guidance; do not rely on creeks as refrigeration; do not improvise curing ratios; pressure-can low-acid meat/fish only with tested processes; never eat unidentified wild plants or mushrooms.


## 2026-11-06 — Practical skills and resource isolation iteration

- Expanded the knowledge base to an actual 307-topic release, adding 11 new canonical topics plus substantive updates to existing tire and foraging entries for vehicle pre-trip checks, tire safety, battery checks, small-engine maintenance, generator storage, safe wild-plant identification, toxic lookalikes, wild-game field dressing/cooking, fish handling/smoking, salting/curing, jerky, field temperature control, and pressure canning.
- Consolidated tire safety into the existing canonical tire topic rather than leaving duplicate lessons.
- Added 17 natural-language retrieval cases for the new practical-skill coverage.
- Hardened resource lookup: once a concrete knowledge-base topic is selected, only resources explicitly tagged with that exact topic key may appear. Fuzzy title overlap is no longer allowed as a fallback for a selected topic.
- Clarified creek cooling: snowmelt-fed water can be very cold and useful for cooling sealed food, but the food's internal temperature must be checked; target refrigerated temperature remains 40°F / 4°C or below.
- Added conservative food-safety guidance for wild harvest, curing agents, jerky heat treatment, and pressure canning.

## 2026-11-07 — Knowledge quality, source coverage, and Academy navigation pass

- Preserved the 307-topic knowledge base and Academy subject-menu pagination fix.
- Added topic-level source links to 242 topics (up from 138 in the prior audit snapshot); 65 topics remain without a direct source. Sources were added only where a primary authority, protocol reference, or relevant vendor/standards source could be identified. Broad or unrelated URLs were deliberately removed rather than used to inflate coverage.
- Added 20 curated resources whose exact official pages appeared in current search results. Their `link_status` is explicitly `search_result_verified`; this is not represented as an automated HTTP check. All 65 curated resources remain `not_reviewed` pending a full content review.
- Added current IRS digital-asset and 1099-DA references, FinCEN BOI guidance, SEC custody education, XRPL protocol references, Ripple RLUSD/ODL documentation, IRS LLC guidance, Florida Trust Code, RUFADAA, NIST authentication/testing/zero-trust references, OWASP WSTG, and Microsoft Windows security-baseline guidance.
- Expanded 19 high-priority short entries across crypto tax/finance/security, XRPL, banking custody, LLC operations, and practical protocol use. This includes self-transfer recordkeeping, stablecoin risk, market liquidity and order types, XRPL issued assets/reserves/AMMs/DEX/path payments/memos/account deletion, self-custody, banking custody, and LLC separation.
- Removed an unsupported fixed “4% round-trip” OnePay/Zero Hash fee assertion. The entry now directs users to calculate the live all-in quote, spread, and actual charges.
- Corrected the Form 1099-DA summary so it no longer contradicts the detailed year/coverage discussion.
- Added an interactive related-topic selector to Academy lesson views and an “All subjects” return button.
- Added a source-gap register listing all 65 remaining unsourced topics by category and identifying the next source type needed.
- Validation: `python -m py_compile bot.py` passed; **100 pytest tests passed**. The local build environment does not have `discord.py`, so live Discord UI integration was not run here. The bulk HTTP link checker timed out; no resource was marked HTTP-verified as a result.


## 2026-11-07 — Knowledge quality pass 2: sources, depth, and resource integrity

- Increased source coverage to 287 of 307 topics, with 255 distinct URLs. The 20 remaining gaps are explicitly documented rather than filled with generic references.
- Expanded 15 short or underdeveloped entries across wallet security, XRPL/Ripple claims, ISO 20022, tokenization, order execution, tax preparation, financial records, source-of-funds, home-network security, remote access, time synchronization, device inventory, and data minimization.
- Fixed 22 stale curated-resource topic mappings; every tag now resolves to an existing knowledge-base topic.
- Added `RESOURCE_REVIEW_REGISTER.md`; 13 pages have direct content review notes and 8 links are inconclusive rather than falsely marked dead. One confirmed broken NHTSA link is marked `needs_update`.
- Repaired CDC water-treatment and Briggs & Stratton maintenance destinations and normalized the Leave No Trace URL.
- Resource results now display link status and content-review status separately and suppress confirmed broken/flagged resources.
- Added regression coverage for resource tag integrity, exact topic resource retrieval, review provenance, and broken-link suppression.
- Validation: Python compilation passed; 106 pytest tests passed. Live Discord UI/model inference was not tested in this environment.

## 2026-11-07 — 1099-DA duplicate-content cleanup

- Reworked the concise `1099-da` entry into a practical reconciliation checklist rather than retaining a byte-for-byte duplicate of `1099da`.
- Added related-topic navigation between the overview, reconciliation checklist, crypto tax records, and tax basics.
- The current release candidate is the actual 308-topic release and contains no exact duplicate answer bodies.

## 2026-11-07 — Final curated-resource repair and review checkpoint

- Retired the confirmed 404 NHTSA general-maintenance URL and replaced it with a current AAA vehicle-maintenance checklist. The resource is labeled as an industry guide and explicitly defers to each vehicle's owner manual for exact service intervals.
- Removed the dead URL from affected topic source lists and replaced it with the current AAA reference.
- The curated catalog now has **66 resources**: **55 working**, **11 inconclusive**, and **0 known broken** links; **60 content-reviewed**, **6 not reviewed**.
- Updated the audit and resource register to distinguish link reachability from content review. The remaining inconclusive links require manual browser checks; they are not assumed dead.


## 2026-11-07 — Final validation checkpoint

- Validation: `python -m py_compile bot.py preflight.py` passed; **110 pytest tests passed**.
- Preflight verified 308 knowledge topics, 66 curated resources, and complete resource-topic tag resolution. The build environment intentionally has no production `.env`, `discord.py`, or `sentence-transformers`; those are supplied by the user's local installation and `requirements.txt`.
- No live Discord connection, model inference, or local Windows process was exercised by this package build.

## 2026-11-07 — Curated-resource review completion

- Completed content review notes for all **65 curated resources**. The register records each publisher, topic tags, link status, review date, reviewer, and scope limitations.
- Retired the old NHTSA general-maintenance URL and replaced it with a current AAA checklist that defers to the vehicle owner manual. Removed a redundant, inaccessible Missouri Extension canning record in favor of the tested NCHFP process.
- Replaced the blocked FCC service page with current eCFR Part 97; refreshed Ready.gov emergency-kit/family-plan links and added current NOAA/NHC hurricane guidance.
- Current resource status: **58 working**, **7 inconclusive**, **0 known broken**; **65 content-reviewed**, **0 awaiting review**.
- Current knowledge base remains **308 topics**, **291 with source URLs**, **17 documented source gaps**, and **267 distinct source URLs**.
- Final validation at the end of the resource pass: **110 pytest tests passed**; Python compilation passed; all resource tags resolve to existing topic IDs.


## 2026-11-07 — Knowledge quality pass 3: current FinCEN, DNS, and jurisdiction

- Added a sourced crypto MSB/compliance topic and exact related-topic navigation. The topic distinguishes personal use from business activity and explains that the Nov. 6, 2026 proposed-rule withdrawal does not repeal existing requirements.
- Replaced a dead FinCEN PDF URL with the current official FIN-2019-G001 landing page and added the current withdrawal notice as a separate primary resource.
- Added current NIST SP 800-81r3 DNS guidance, Wyoming LLC statute/SOS references, and state-specific domicile examples with explicit jurisdiction caveats.
- Current knowledge base: **308 topics**, **296 with sources**, **12 remaining source gaps**, **65 curated resources**.
- Current resource content status: **65 reviewed**, **0 not reviewed**, **0 needs update**. All catalog resources have dated content-review notes.


## 2026-11-07 — Remaining provider and jurisdiction source audit

- Added current NIST and CISA remote-access references to the VPN topic, Oracle's current Free Tier/Always Free documentation to the hosting topic, CRA/Corporations Canada references to Canadian corporate structure, and FDIC trust-account guidance to beneficiary topics.
- Expanded those five answers with practical checks and stronger provider/jurisdiction caveats.
- Current source coverage: **296 of 308 topics**, with **12 documented gaps** (six internal implementation topics and six provider-/structure-specific topics where a generic source would be misleading). There are **280 distinct source URLs** across topic entries.
- Regression tests now require all remaining source gaps to be itemized and all curated resources to have content-review notes.


## 2026-11-07 — Final regression validation after source-depth pass

- Added tests for the five newly sourced high-risk topics, the complete source-gap register, full resource content-review coverage, and runtime/preflight rejection of stale topic tags.
- Final regression suite: **113 pytest tests passed**; `python -m py_compile bot.py preflight.py` passed.
- Current counts: **308 topics**, **296 with sources**, **12 documented source gaps**, **280 distinct topic-source URLs**, **65 curated resources**, **65 content-reviewed**, **58 working links**, **7 inconclusive links**, and **0 known broken links**.


## 2026-11-07 — Knowledge depth and high-risk topic expansion

- Substantively expanded **87 existing topics** across crypto security, XRPL, Ripple/RLUSD, banking, personal finance, tax records, LLCs, trusts, estate planning, cybersecurity, application security, and local bot operations.
- All 308 answers now contain at least 500 characters; 157 are 1,500+ characters. Length is an audit signal only, not a proxy for correctness or usefulness.
- Source coverage increased to **302/308 topics**, with **360 distinct source URLs**. The six remaining unsourced topics are internal bot implementation notes and are documented in `SOURCE_REVIEW_REGISTER.md`.
- Expanded OnePay's fee lesson using its current help-center disclosure: explicit transaction fees are shown before submission and the published spread range is 0%–1%, subject to market conditions; users must rely on the live quote and current terms. Removed any unsupported universal flat-fee claim.
- Added stronger explanations of FDIC deposit insurance versus crypto custody and SIPC, Florida LLC/trust distinctions, trustee/beneficiary duties, digital-asset estate planning, passkeys/MFA recovery, ransomware response, XRPL reserves/fees/escrow, tokenized securities, and Ripple/XRP/RLUSD separation.
- Added a regression test requiring 35 high-risk lessons to contain substantial content, source links, and valid related-topic links.
- Updated README, source-gap register, and audit snapshot to match the current 308-topic release.
- Validation: `python -m py_compile bot.py preflight.py` passed; **116 pytest tests passed**. Preflight confirmed 308 topics and 65 resource records with valid tags. Local build container lacks the user's `.env`, `discord.py`, and `sentence-transformers`; the user's running Windows environment supplies those dependencies.


## 2026-11-07 — Local bot documentation correction and final content-depth guardrails

- Rewrote the six internal-only Genius Bot topics to match the current local code and configuration: reload behavior, false-positive safeguards, source policy, bot scope, search flow, and moderator reload operations. Removed stale 227-topic counts and obsolete thresholds/cooldowns.
- Corrected the bot-purpose and GitHub-hosting explanations: this project runs locally from the Windows `waynes_world_after_dark` folder; it is not a GitHub repository and is not hosted by GitHub.
- Updated local `.env` and Windows virtual-environment instructions, including the actual default cooldowns and semantic/lexical thresholds.
- Expanded the internal operations topics to include current `/genius-reload` permissions, 308-topic semantic re-index behavior, exact matching/anchor checks, and when a process restart is required.
- Added regression tests for local deployment facts, current configuration defaults, and minimum answer-body completeness.
- Current content profile: **308 topics**, **302 with sources**, **6 internal-only source gaps**, **366 distinct topic-source URLs**, **204 topics with related-topic links**, **174 answers at 1,500+ characters**, and **no answers under 500 characters**.
- Validation: Python compilation passed; **118 pytest tests passed**.


- Naming clarification: normalized the server name to **Waynes World After Dark** (without an apostrophe) throughout the local bot documentation and knowledge entries. The project-specific GitHub lesson now explicitly states that the current bot runs locally and is not managed through GitHub.

## 2026-11-08 — Academy lesson format: separate explanation from practical tutorial

- Rebuilt **Emergency Communications, ARES, and Radio Nets** as a full beginner-to-intermediate lesson (10,155 characters) covering local ARES/served-agency coordination, net types, check-in discipline, message accuracy, ICS forms/logs, station readiness, privacy, safety, and a suggested first-month training path.
- Added a distinct structured tutorial with prerequisites, equipment, six guided steps, a fictional message-passing scenario, sample net exchange, assessment checklist, stop conditions, and next steps. The Tutorial action no longer repeats the Learn answer.
- Added topic-specific ARRL and FEMA learning references. Three new resource records remain explicitly `not_reviewed` for content; their URLs were surfaced in official search results, not represented as fully page-reviewed.
- Added long-answer pagination to both Academy Learn and `/learn`, so content beyond Discord's embed description limit is delivered in successive pages rather than silently cut off.
- For topics without a separately authored tutorial, the Tutorial action now says so clearly instead of presenting the overview as a step-by-step exercise.
- Updated regression coverage for tutorial structure, pagination, source tags, and the complete resource loader.
- Validation: `python -m py_compile bot.py` passed; **123 pytest tests passed**. The packaging environment does not include `discord.py`, so live Discord rendering remains to be confirmed on the user's Windows installation.


## 2026-11-08 — University-supported Academy subject guides

- Added `academy_guides.json` with one subject-level guide for each of the 29 top-level Academy categories.
- Guides include learning outcomes, sequenced modules, worked examples, applied exercises, checklists, knowledge checks, topic-by-topic maps, specialist references, and university/academic learning links where genuinely relevant.
- Mapped Harvard CS50 computer science, Python, SQL, and cybersecurity course materials; Harvard Introduction to Probability; MIT OpenCourseWare Blockchain and Money and Finance Theory I; and broader MIT OCW resources to appropriate categories.
- Distinguished free self-study/audit materials from paid certificates or graded features; MIT OCW is described as self-guided with no credit/certificate.
- Added a paginated Subject Guide view to each Academy category, with navigation back to individual topics.
- Added startup/reload validation and preflight checks requiring exact coverage of all menu categories and valid topic/source mappings.
- Added regression tests for guide coverage, source links, course links, and UI navigation.
- Guide content is marked `draft_for_subject_matter_review`; time-sensitive legal, safety, tax, and regulatory material still requires ongoing specialist/source review.

## 2026-11-08 — Structured practical tutorial coverage across all Academy categories

- Added one separately authored, structured practical tutorial to a representative lesson in each of the 53 detailed knowledge categories.
- Tutorials include a defined objective, level and duration, prerequisites, equipment or materials, six guided steps, a practice scenario, assessment criteria, safety/stop conditions, and next steps.
- Tutorial exercises are differentiated by subject: records reconciliation for tax, evidence-based claim evaluation for crypto/finance, planning briefs for legal/estate topics, authorized defensive review for security, lawful station practice for amateur radio, and conservative field-safety exercises for outdoor/food topics.
- Preserved the more detailed existing ARES message-handling tutorial rather than replacing it with the general radio practice template.
- Added regression tests requiring tutorial coverage across all 53 detailed categories and checking minimum instructional structure.
- Validation: Python compilation passed; **128 pytest tests passed**. Preflight validated all 308 topics, 68 curated resource records, 29 subject guides, and the new structured tutorial coverage. The isolated build environment lacks the user's local Discord token and `discord.py`/`sentence-transformers` dependencies, so it cannot perform a live Discord login; the user's Windows environment supplies those dependencies.

## 2026-11-08 — Field-skills and food-safety tutorial rebuild

- Replaced the reused generic field-planning tutorial template across 21 outdoor, preparedness, foraging, wild-harvest, and food-preservation lessons with individually authored walkthroughs.
- Added task-specific prerequisites, equipment, six procedural steps, realistic practice scenarios, assessment criteria, explicit stop conditions, and next steps.
- Strengthened source coverage for lightning safety, pressure canning, smoked fish, and food temperature control with National Weather Service, National Center for Home Food Preservation, and USDA FSIS references.
- Added regression tests requiring unique objectives and scenarios across the 21 lessons and authoritative references for selected high-risk food-safety topics.

## 2026-11-08 — Finance and security tutorial rebuild

- Replaced reused finance/evidence-evaluation tutorial templates in nine topics with task-specific exercises for business/personal separation, account security, OTC trade review, ACH/wire selection, XRPL payment paths, Ripple/RLUSD claim verification, tokenized securities, hardware-wallet comparison, and emergency-fund planning.
- Replaced reused defensive-review templates in six topics with practical incident response, ransomware, rules-of-engagement, CI/CD security, MFA recovery, and Git workflow tutorials.
- Added regression tests for unique objectives/scenarios, substantive six-step walkthroughs, and explicit high-risk boundaries.

## 2026-11-10 — Business and LLC knowledge expansion

- Expanded the knowledge base from 308 to **316 topics** with eight distinct, procedural lessons:
  - Multi-member LLC governance and operating agreements
  - Multi-member LLC partnership tax, Form 1065, K-1s, and estimated payments
  - LLC S-corporation elections and reasonable compensation
  - Florida LLC annual reports and ongoing state compliance
  - Foreign qualification when operating across state lines
  - Business insurance and liability risk management
  - Owner draws, distributions, reimbursements, and loans
  - Proper LLC dissolution and wind-down
- Each new entry includes detailed steps, examples or decision points, common mistakes, legal/tax boundaries, official source links, search aliases, and related-topic navigation.
- Added reciprocal links to existing LLC, tax, banking, recordkeeping, and estate topics so the lessons form a connected learning path.
- Added regression coverage for topic count integrity, lesson depth, source links, related-topic integrity, and key search-intent phrases.
- This is an educational content expansion, not legal or tax advice. State-specific and tax claims should be checked against the live authority before acting.

Release content snapshot: actual 316-topic knowledge base after this expansion.


## 2026-11-10 — Wyoming LLC and trust planning expansion

- Added five Wyoming-specific lessons covering charging orders, qualified spendthrift trusts, trust-owned LLCs, Florida-resident Wyoming LLC considerations, and risk-based structure selection.
- Updated LLC and trust Academy path and related-topic links.
- Added nine targeted retrieval regression prompts.
- Clarified limits: company liabilities, personal torts/guarantees, fraudulent transfers, bankruptcy, forum and choice-of-law, Florida foreign qualification, trust administration, and federal tax remain relevant.


Knowledge-base count: actual 323-topic release (316-topic base plus five Wyoming lessons and two retrieval-focused lessons).


## 2026-11-10 — Wyoming retrieval and Discord delivery refinement
- Added two focused topics for sole-member personal-creditor questions and the procedural transfer of an LLC interest to a trust (323 total topics).
- Tightened keywords on the broader charging-order and trust-ownership lessons to reduce intent collisions.
- Added seven search regression prompts.
- Removed the avoidable 3,500-character answer cutoff; long answers now continue across separate Discord embeds instead of losing the end of the checklist.


## 2026-11-10 — Field-guide quality upgrade, Phase 1
- Preserved 323 topic IDs and existing curated resources.
- Upgraded FinCEN BOI, LLC commingling, crypto wallet inheritance, crypto estate planning, and Wyoming LLC lessons.
- Added task tutorials, worksheets, practice checks, and six regression queries.
- Updated curated resources from 68 to 71, including FinCEN 2026 final rule, Wyoming LLC Act reference, and IRS single-member LLC guidance.
- Added field-guide quality standard and phased upgrade ledger.


## Phase 3 — 2026-11-10
- Expanded five crypto custody/tax lessons and added practical tutorials.
- Added searchable Pizza Reference Guide topic and Academy course.
- Added retrieval regression case and curated learning/food-safety resources.

- Release snapshot: actual 324-topic knowledge base; 30 Academy guides.

## Instructional image support

- Added optional per-topic image metadata with HTTPS URL, alt text, caption, and source attribution validation.
- Discord lesson embeds display the first curated image and its attribution.
- Existing topics without images remain compatible; image assets are not fabricated or assumed reviewed.
- Added `IMAGE_ASSET_GUIDE.md` and regression tests for the schema and embed rendering.


## Instructional image rollout

- Added seven curated image references across five lessons: pizza making, portable ham radio, antenna setup, outdoor water filtration, and hardware-wallet education.
- Added visible creator/license credit in Discord lesson embeds and validation for optional image attribution metadata.
- Added `INSTRUCTIONAL_IMAGE_ATTRIBUTION.md` and expanded `IMAGE_ASSET_GUIDE.md`.
- Preserved all 324 topics, all 30 Academy guides, the existing retrieval corpus, and existing bot behavior when no image is attached.
- Live Discord rendering remains a deployment-side check because this build environment has no Discord credentials/dependencies and cannot fetch external image redirects.

## Instructional image rollout — phase 2

- Added attributed instructional image metadata to the 72-hour emergency kit, outdoor first-aid, dehydrating/jerky, and pressure-canning lessons.
- Added captions that distinguish illustrative photographs from validated safety procedures.
- Expanded the image attribution register with creators, source pages, and reuse terms.
- No existing topic IDs, lesson text, runtime behavior, or Discord credentials were changed.

## Pizza image correction — 2026-11-10

- Replaced the Pizza Reference Guide's three externally hosted Wikimedia image references with one original, locally packaged pizza photograph. This removes the incorrect soup/bowl image and avoids dependence on ambiguous external image redirects.
- The same exact topic image is now uploaded as a Discord attachment and rendered in both Academy Learn and Tutorial embeds. It is also attached to direct `/genius` answers for the exact pizza topic.
- Added safe local-asset path validation and explicit attachment handling for Academy pagination, tutorial navigation, and return-to-options/resource screens.
- Updated regression tests to require exactly one local pizza image and verify that the image file ships in the package.
- Verification: 151 automated tests pass; Python syntax compilation passes. Live Discord rendering remains to be confirmed in the user's server.

## Phase 5 — 2026-11-12 — Crypto custody and account recovery tutorials
- Preserved 326 existing topic IDs; added no duplicate topics.
- Added nine distinct structured tutorials covering seed recovery, hardware-wallet operations, crypto trust funding, digital estate-key continuity, exchange security, account recovery, MFA, passkeys, and custodial counterparty evaluation.
- Increased structured tutorials from 74 to 83.
- Added official references for NIST SP 800-63B-4, FIDO Alliance passkeys, XRPL cryptographic keys, IRS estate/trust materials, Florida fiduciary digital-access law, and SEC Investor.gov custody guidance.
- Added regression coverage for tutorial depth, uniqueness, worksheets, verification, scenario outputs, cross-topic links, and safety boundaries.
- Validation: 158 tests passed; Python compilation passed. Preflight validates 326 topics, 74 resources, and 30/30 Academy guides; expected build-environment warnings remain for missing local credentials and optional runtime dependencies.
- No live Discord login, sync, or message rendering was performed.


## Phase 8 — 2026-11-12 — complete structured tutorial coverage

- Added structured tutorials to all 224 remaining topics; the final knowledge base has **326/326** topics with tutorials across all **54** detailed categories.
- Each new tutorial includes a practical objective, prerequisites, at least five ordered steps, a scenario, verification criteria, assessment questions, safety/stop conditions, next actions, and a worksheet.
- New tutorials are explicitly marked `draft_for_subject_matter_review`; source and subject-matter verification remains a separate quality gate.
- Marked six internal bot implementation topics `internal_documentation_only` rather than inventing external sources.
- Added regression tests that fail if any topic loses tutorial coverage or required instructional fields.
- Regression suite: **169 passed**; Python compilation passed. Preflight validates the content catalog, 74 curated resources, and 30 Academy guides; packaging environment still lacks production Discord credentials and two runtime dependencies.


## Phase 9 — quality review tranche (2026-11-12)
- Rewrote 11 high-risk wallet/custody tutorials into detailed, topic-specific procedures with practice scenarios, verification criteria, stop conditions, assessments, and non-secret worksheets.
- Updated Form 1099-DA guidance against the current 2026 IRS instructions and clarified FDIC deposit-insurance boundaries against FDIC primary guidance.
- Added regression tests for secret handling, full-address verification, opaque signing, source-status accuracy, and review-state counts.
- Kept remaining draft tutorials explicitly marked for subject-matter review; no broad field-guide-quality claims.


## Phase 10 — Field-guide audit and first rewrite tranche (2026-11-12)

- Began a full-library, 326-topic structural audit against the user-provided communications field-guide benchmark.
- Rewrote five preparedness topics as standalone field-guide chapters with procedures, decision tools, examples, worksheets, drills, safety boundaries, and primary references.
- Added `PHASE10_TOPIC_AUDIT_MATRIX.csv`, `KNOWLEDGE_BASE_AUDIT_PHASE10.md`, and `KNOWLEDGE_BASE_UPGRADE_LEDGER_PHASE10.md`.
- Preserved topic IDs, five-command Discord interface, and image handling. The audit matrix is triage, not a quality certification; the remaining topics are not declared complete.

## Phase 11 — Field-guide depth tranche (2026-11-12)

- Rebuilt four high-consequence practical chapters: outdoor first aid, outdoor water treatment, pressure canning meat, and emergency food/water storage.
- Added task-specific decision methods, procedures, worked scenarios, stop conditions, worksheets, verification steps, and authoritative source registers.
- Kept all 326 topic IDs and the existing Discord command surface unchanged.
- Added Phase 11 regression coverage; 176 tests pass.
- These four chapters remain incomplete pending appropriate external review; no field-guide-quality certification is claimed.

## Phase 12 — Crypto custody and tax field-guide tranche (2026-11-12)

- Rebuilt Form 1099-DA reconciliation, crypto cost basis/lot identification, own-wallet transfer evidence, and seed-phrase recovery/security chapters.
- Rechecked current IRS digital-asset FAQs (including 2025 updates relevant to 2026 identification rules), 2026 Form 1099-DA instructions, and wallet-vendor primary documentation.
- Added explicit wallet/account-specific lot-identification rules, FIFO fallback, fee-asset distinctions, and limitations on the Rev. Proc. 2024-28 transition safe harbor.
- Added secret-safe recovery worksheet and regression tests.
- Preserved all 326 topic IDs and the five-command Discord interface; 179 tests pass.
- All four chapters remain pending appropriate external review; no field-guide-quality certification is claimed.


## Phase 13 — 2026-11-12
- Fixed Discord Learn and embed rendering of Markdown tables; raw pipe syntax is now converted into readable labeled blocks before pagination.
- Rebuilt crypto estate planning and LLC-interest-to-trust transfer chapters.
- Added a relevant generated emergency-kit illustration with attribution metadata.
- Added renderer, pagination, and image regression tests; 183 tests pass.

## Phase 14 — 2026-11-12
- Completed the SIM-swap and number-port-out topic end-to-end as a standalone field guide; no other topic was partially edited.
- Added carrier hardening, FIDO/passkey and MFA trade-offs, SMS dependency audit, incident response, troubleshooting, worksheet, drill, and source maintenance.
- Reviewed FCC, FTC, and CISA primary guidance; carrier-specific availability is explicitly left for user confirmation.
- Added original SIM-swap attack-path and defense-layer diagram with metadata.
- Updated the topic audit matrix and regression tests; 184 tests pass.
## Phase 14 reload hotfix
- Fixed `sim-swap` instructional image metadata: local attachment records now include the required clean `source` attribution string.
- Added regression coverage for source attribution on every local instructional image.
- Verification: 185 automated tests passed.


## Phase 15 — 2026-11-14
- Completed the `dust-attacks` field guide end-to-end; added XRPL-specific distinctions, transaction verification workflow, incident response, worksheet, drills, references, and original instructional image.
- Preserved all 326 topic IDs and the existing Discord command interface.

## Phase 16 — 2026-11-14

- Completed three field-guide-quality topics end-to-end: Wallet Backup Strategy, 3-2-1 Backups, and Physical Seed Phrase Storage.
- Added model-specific recovery-format checks, passphrase dependency guidance, safe recovery rehearsal, successor-access planning, data-backup RPO/RTO, ransomware isolation, restore testing, and physical-media threat comparisons.
- Added three relevant instructional images/diagrams with local attachment metadata and attribution.
- Added Phase 16 acceptance tests and audit matrix.
- Preserved all 326 topic IDs and the existing Discord command interface.

## Security monitor + part 1.4 — 2026-11-16
- **New: security monitor** (`security_monitor.py`, wired into `on_message` and `on_message_edit`). Flags messages about buying/selling wallets or accounts, aged accounts, requests for seed phrases or private keys, renting/sharing wallet or exchange access, and sybil/airdrop-farm recruitment. Posts a rate-limited public safety note and alerts moderators in `SECURITY_ALERT_CHANNEL_ID` with a redacted excerpt and jump link.
- **Posted wallet secrets are removed:** recovery phrases (12+ consecutive words from the official BIP39 list, `bip39_english.txt`), Xaman secret numbers, XRPL family seeds, extended/WIF private keys, and labeled raw keys. The bot deletes the message (needs Manage Messages), DMs the author recovery steps, and alerts moderators **without** the secret. Safety advice ("never share your seed") and questions ("is it safe to buy aged wallets?") are handled without false alarms; questions are marked lower priority.
- Events are logged to `security_events.jsonl` (gitignored; secrets never written). All settings in `.env.example`.
- **New topic:** Aged Wallet Acquisition, Sybil Manipulation & Artificial Token Distribution (`aged-wallet-acquisition-sybil`, Crypto Security).
- 202 of 238 topics at the field-guide standard. Per group: Computer Security 36/36, Crypto Security 24/24, Crypto Tax 13/13, XRP 20/20, LLC, Trust & Estate 29/29, Banking & Finance 11/11, Crypto Finance 8/8, Tech & Troubleshooting 11/11, Outdoor Skills 9/9, Preparedness 4/4, Amateur Radio 4/4, Practical Mechanics 9/9, Food, Foraging & Harvest 15/15, Defensive Security 9/29, Bot 0/16.
- 375 tests pass (new `test_security_monitor.py`).

## Field-guide rebuild, part 1.3 — 2026-11-16
- 170 of 237 topics at the field-guide standard. Per group: Computer Security 36/36, Crypto Security 23/23, Crypto Tax 13/13, XRP 20/20, Banking & Finance 11/11, Crypto Finance 8/8, Outdoor Skills 9/9, Preparedness 4/4, Amateur Radio 4/4, Practical Mechanics 9/9, Food, Foraging & Harvest 15/15, LLC, Trust & Estate 18/29, Defensive Security 0/29, Bot 0/16, Tech & Troubleshooting 0/11.
- Computer Security now complete (36/36). LLC, Trust & Estate 18/29.
- **Fixed: menus going dead while you read.** Reading views (Learn, Tutorial, Subject Guide, answer cards) now stay active 30 minutes and every press restarts the clock; menus 15 minutes. Tunable with `READING_VIEW_TIMEOUT_SECONDS` / `MENU_VIEW_TIMEOUT_SECONDS` in `.env`.
- **Expired buttons now explain themselves:** pressing a button on an expired or pre-restart menu replies "This menu expired… run /academy again" instead of Discord's "This interaction failed."
- Search: "how do I stop phishing attacks" now reaches the phishing chapter (corpus updated: that topic exists now). 314 tests pass.

## Field-guide rebuild, part 1.2 — 2026-11-15
- 135 of 237 topics now at the Grid-Down field-guide standard. Per group: Crypto Security 23/23, Crypto Tax 13/13, XRP 20/20, Banking & Finance 11/11, Crypto Finance 8/8, Outdoor Skills 9/9, Preparedness 4/4, Amateur Radio 4/4, Practical Mechanics 9/9, Food, Foraging & Harvest 15/15, Computer Security 17/36, LLC, Trust & Estate 2/29, Defensive Security 0/29, Bot 0/16, Tech & Troubleshooting 0/11.
- Ten subject groups are now fully rewritten. Remaining: Computer Security (19), LLC/Trust/Estate (27), Defensive Security (29), Tech & Troubleshooting (11), internal Bot docs (16).
- Search: extra keywords so "how do bank wire transfers work" reaches the wire-vs-ach chapter; full regression corpus passes.
- Tests: more phrase-level checks retired to legacy_tests/ with concept-level replacements in test_field_guide_chapters.py (retirement-account prohibited transactions, wash-sale status, hardware-wallet safety stops, payment/pentest stop conditions, high-risk sourcing). Tutorial step count now 8-12 per the field-guide standard. 278 tests pass.

## Hotfix + LLC template — 2026-11-15 (part 1.1)
- **Fixed:** the Academy "Subject Guide" button crashed with `NameError: name 'entry' is not defined` (the section-jump menu had been wired into the subject-guide view instead of the Learn view). The Learn view now gets the "Jump to a section" menu as intended. New test `test_every_academy_view_constructs_without_errors` builds every view for every topic and guide so this can't regress silently.
- **Replaced the operating agreement download** with an original template written for this guide (11 pages, Word + PDF): single-member, member-managed Wyoming digital-asset LLC with a custody policy (no secrets in writing), successor manager / incapacity article, charging-order clause (§ 17-29-503), exchange/custodian account authority, contribution ledger with carried-over basis, and five schedules. The DIY LLC chapter's Part 5.4 now walks through it instead of listing defects in the old form.
- `.env.example` documents `HF_HUB_OFFLINE=1` to silence the Hugging Face startup warning once the model is cached.

## Field-guide rebuild, part 1 — 2026-11-15

- 94 of 237 topics rewritten to the Grid-Down field-guide standard (see FIELD_GUIDE_CHAPTER_SPEC.md): Preparedness, Amateur Radio, Practical Mechanics complete; Outdoor Skills 8/9, Food/Foraging/Harvest 14/15, XRP 18/20, Crypto Security 19/23, Crypto Tax 7/13, Computer Security 9/36, LLC/Trust/Estate 2/29 (including the new DIY LLC topic). Remaining topics keep their previous content and are marked `substantive_but_incomplete`.
- 90 duplicate topics merged into canonical chapters. Old IDs are kept as `redirect_to` records, so links and IDs keep working; their keywords moved onto the canonical topic.
- /academy menu consolidated from 30 categories to 15 subject groups; subject guides merged to match.
- New topic `diy-llc-formation` (DIY LLC via Sunbiz / Wyoming, why Wyoming for crypto, reality check) with an anonymized Wyoming single-member digital-asset operating agreement template as a download (`reference_docs/`). Topics can now carry `downloads` (sent by the Resources button).
- Lexical search now weights rare words more than common ones (IDF) and rewards complete keyword phrases, so long keyword lists can't hijack results. Regression corpus updated for merged IDs.
- Tests: phase-specific wording/ID/count checks retired to `legacy_tests/phase_history_checks.py` (not collected); new `test_field_guide_chapters.py` enforces redirects, menu groups, chapter structure, and Discord embed limits for every page. 240 tests pass.
- preflight understands redirects. REVIEW_NOTES_2026-11-15.md lists facts the writers flagged to double-check.

### Bot fixes in this release
- Fixed the Tutorial button failing on long tutorials (20 topics exceeded Discord's 6,000-character embed limit). Tutorials now page with Previous/Next and include a spoiler-tagged answer key.
- Learn view adds a "Jump to section" menu built from each chapter's `##` headings.
- Long answers from `/genius` open as one private paginated guide instead of several stacked messages; passive/public replies post one compact card with "Read the full guide", "Tutorial", and "Resources" buttons that open private copies.
- Added redirect support (`redirect_to`) so merged duplicate topics keep their old IDs working (used by the upcoming field-guide rebuild).
- Passive-reply categories now match by top-level menu group as well as exact category.
- `build_academy_guides.py` is marked legacy and refuses to run without `--legacy`.
