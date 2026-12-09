# Phase 15 Upgrade Ledger — 2026-11-14

Base: Phase 14 reload-fix package.

## Completed end-to-end

- Rebuilt only `dust-attacks` as a complete standalone field guide.
- Distinguished dusting/privacy linkage from address poisoning/recipient substitution.
- Corrected overbroad claims: unsolicited receipt alone does not confer wallet control; not every dust event is malicious; unknown assets do not all behave identically.
- Added full pre-send recipient verification, network/asset checks, XRPL Destination Tag versus Memo distinctions, dynamic reserve/fee caveats, incident evidence, reporting, cost tiers, worksheet, fictional drills, assessment, answer key, and review triggers.
- Replaced weak general scam references with USENIX Security 2025 research, MetaMask vendor guidance, XRPL primary documentation, peer-reviewed Bitcoin dust research, FBI IC3, and FTC consumer guidance.
- Added original topic-specific instructional infographic with alt text, caption, and required clean local-asset source metadata.
- Added a Phase 15 topic audit matrix.

## Files changed

- `genius_data.json` (`dust-attacks` only)
- `assets/images/dust-address-poisoning-field-guide.png`
- `PHASE15_TOPIC_AUDIT_MATRIX.csv`
- `SOURCE_REVIEW_REGISTER.md`
- `INSTRUCTIONAL_IMAGE_ATTRIBUTION.md`
- `KNOWLEDGE_BASE_AUDIT_PHASE15.md`
- `KNOWLEDGE_BASE_UPGRADE_LEDGER_PHASE15.md`
- `test_genius_search.py`
- `CHANGELOG.md`
- `PHASE15_MANIFEST.json`

## Explicit exclusions

No other topic content was edited. The bot command interface and runtime code were not changed. No real wallet transaction or live Discord test was performed.

## Review boundary

The guide was checked against the listed academic, protocol, vendor, and government sources on 2026-11-14. Vendor feature behavior is product-specific; XRPL reserve and fee parameters are dynamic; public-chain attribution remains uncertain. This is educational guidance, not a wallet audit or guarantee of asset recovery.

## Verification results

- 188 automated tests passed.
- Python compilation passed for `bot.py`, `preflight.py`, and `test_genius_search.py`.
- Preflight passed: 326 topics, 74 curated resources with topic tags resolving, and 30 Academy guides.
- Preflight warnings: production Discord token and guild ID are not present in the build environment; `discord.py` and `sentence-transformers` are not installed.
- The preflight does not connect to Discord. No live Discord test is claimed.
- Local image metadata and attachment path are covered by regression tests.
