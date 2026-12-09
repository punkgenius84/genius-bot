# Knowledge Base Upgrade Ledger — Phase 4

**Date:** 2026-11-12  
**Baseline:** Reconciled November 10 build, 324 topics, 30 Academy guides  
**Result:** 326 topics, 30 Academy guides

## New topics

- `probate-basics` — jurisdiction-aware probate process, probate/non-probate classification, fiduciary role distinctions, Florida statutory orientation, crypto-asset cautions, worksheet, and practice scenario.
- `durable-power-of-attorney` — agent/principal roles, durability versus post-death authority, Florida execution/effectiveness/termination references, digital-asset limits, worksheet, and incapacity-to-death handoff.

## Existing topics upgraded

- `cost-basis` — replaced the short text-only exercise with a structured tutorial for lot reconstruction, custody-specific identification, FIFO/specific-identification distinctions, broker instruction timing, fee dispositions, reconciliation, and professional review.
- `crypto-transfers` — rebuilt as an evidence-first own-wallet transfer procedure, including hash/quantity matching, original lot continuity, fee separation, XRPL-specific records, bridge exceptions, and reconciliation.
- `multisig` — converted the plain-text tabletop exercise into a structured operational guide covering signer independence, threshold signing, signer loss, threshold loss, signer replacement, and governance review.

## Runtime and Academy changes

- Updated `build_tutorial_embed()` to render structured practice-scenario prompts/expected outputs, verification criteria, and worksheet fields.
- Expanded the displayed walkthrough cap from eight to twelve steps so the full nine-step cost-basis lesson can be shown.
- Rebuilt all 30 Academy subject guides and retained the Cooking & Practical Skills category guide.
- Added four positive deterministic retrieval cases and tests for tutorial structure/rendering.
- Updated current topic/source/resource counts in the project documentation and internal Genius reference topics.

## Validation

- `python -m pytest -q`: **155 passed**.
- `python -m py_compile bot.py preflight.py check_resources.py build_academy_guides.py`: passed.
- JSON parsing for `genius_data.json`, `academy_guides.json`, and `search_regression_cases.json`: passed.
- Preflight: 326 topics, 74 curated resources, all resource tags resolve, and 30 guides cover all 30 categories. It reports expected environment warnings in this build container because the local `.env`, `discord.py`, and `sentence-transformers` are not present. Preflight does not connect to Discord.
- Live Discord login, command sync, and message rendering were not performed in this build environment.

## Safety and scope

- No secrets or `.env` file are included in the package.
- Florida statutes are examples for Florida users, not universal probate/POA rules. Confirm governing law and current statutes with licensed counsel.
- IRS lot-identification and transition rules are tax-year- and custody-specific. The guide is educational and does not determine an individual filing position.
- This batch does not claim a professional legal or tax review.
