# Phase 14 Upgrade Ledger — 2026-11-12

Base: Phase 13.

## Completed
- Rebuilt only `sim-swap` as a standalone field-guide chapter; no other topic content was incrementally modified.
- Replaced generic six-step tutorial with an eight-step procedure and explicit verification criteria.
- Expanded lesson into a complete threat model, account-priority framework, authentication comparison, carrier-hardening sequence, SMS migration workflow, incident response, troubleshooting, cost tiers, worksheet, drill, answer key, and maintenance plan.
- Replaced broad/insufficient references with FCC 23-95, FTC consumer guidance, and CISA Mobile Communications Best Practice Guidance, plus CISA password guidance.
- Added original diagram `assets/images/sim-swap-defense-map.png` and metadata to the topic.
- **Post-build reload fix:** local attachment records now include the required clean `source` attribution string. The loader validates `source` for every image record, even when the image bytes are supplied by a local attachment; the original record omitted that required field.
- Added a regression test requiring clean source attribution on every local instructional image, preventing this reload failure from recurring.
- Updated audit matrix, source review register, image attribution, changelog, and tests.
- Updated regression expectations so exactly one topic is certified by the rubric and the other topic statuses remain unchanged.

## Files changed
- `genius_data.json`
- `assets/images/sim-swap-defense-map.png`
- `test_genius_search.py`
- `bot.py` (loader behavior reviewed; no runtime logic change required)
- `PHASE14_TOPIC_AUDIT_MATRIX.csv`
- `SOURCE_REVIEW_REGISTER.md`
- `INSTRUCTIONAL_IMAGE_ATTRIBUTION.md`
- `KNOWLEDGE_BASE_AUDIT_PHASE14.md`
- `KNOWLEDGE_BASE_UPGRADE_LEDGER_PHASE14.md`
- `CHANGELOG.md`
- `PHASE14_MANIFEST.json`

## Verification
- 185 tests passed after the reload fix.
- Python compilation passed.
- No live Discord test performed. The reported reload failure was reproduced from the Phase 14 package data and corrected; package-level loader validation and regression tests cover the fix.
