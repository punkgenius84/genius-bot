# Phase 13 — Discord Presentation and Estate-Planning Quality Pass

**Date:** 2026-11-12  
**Base:** Phase 12  
**Quality benchmark:** User-provided *Grid-Down Communications Field Guide — Complete Edition (2026)*.

## User-reported issue fixed

The Discord Learn view displayed Markdown tables as raw pipe-delimited text. Discord does not render Markdown tables. Added `render_discord_markdown()` to convert tables into readable labeled row blocks before the Learn paginator splits content. The conversion preserves headings and surrounding prose and keeps table rows together as paragraph units where possible. The embed renderer also uses the conversion so both presentation paths are consistent.

## Knowledge chapters substantially rewritten

- `estate-plan-crypto`: legal authority versus technical access, inventory, fiduciary roles, recovery architecture, incapacity/death workflows, tax evidence, entity coordination, annual review, scenario, stop conditions, worksheet, and primary references.
- `transferring-llc-membership-interest-to-trust`: assignment versus member admission, operating-agreement review, rights matrix, document coordination, tax classification checks, execution verification, failure modes, scenario, stop conditions, worksheet, and primary references.

Both remain pending qualified legal/tax review. They are not legal advice and are not certified complete.

## Relevant image added

- Added original generated flat-lay illustration `assets/images/emergency-kit-field-guide.png` to the `72-hour-emergency-kit` topic. The alt text and caption state its illustrative purpose; the image does not replace technical safety guidance.
- Updated image asset and attribution documentation.

## Files changed

- `bot.py` — Discord-safe Markdown table rendering in overview embeds and Learn pagination.
- `genius_data.json` — two rebuilt estate/entity chapters and one topic-specific generated image record.
- `test_genius_search.py` — renderer, pagination, and image integrity regression tests.
- `PHASE13_TOPIC_AUDIT_MATRIX.csv` — 326-topic audit updated with image coverage and Phase 13 rewrite status.
- `KNOWLEDGE_BASE_UPGRADE_LEDGER_PHASE13.md`, `KNOWLEDGE_BASE_AUDIT_PHASE13.md`, `IMAGE_ASSET_GUIDE.md`, `INSTRUCTIONAL_IMAGE_ATTRIBUTION.md`, `CHANGELOG.md`, `README.md`.

## Quality status

- Total topic IDs preserved: 326.
- Phase 13 substantive rewrites: 2.
- Phase 13 field-guide-quality certifications: 0.
- All prior draft/review statuses remain visible; no count is treated as proof of quality.

## Verification

- Automated tests: 183 passed.
- Python compilation: passed.
- Preflight: knowledge base (326), resources (74), resource metadata, and Academy guides (30) passed.
- Preflight still warns that the production Discord token, guild ID, `discord.py`, and `sentence-transformers` are unavailable in this packaging environment.
- No live Discord test was performed.
