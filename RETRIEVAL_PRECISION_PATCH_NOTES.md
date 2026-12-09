# Retrieval Precision Follow-up Patch — November 10, 2026

## Applies to
Waynes World After Dark after installation of the 323-topic Wyoming Retrieval & Discord Fixes package.

## Root cause
Live testing showed that “how to transfer LLC membership interest to trust” could return the Wyoming single-member creditor-protection lesson. The search code included the shared category label `LLC / Trust / Estate` in topic-anchor evidence. As a result, generic words such as `LLC` and `trust` could validate an unrelated lesson in the same category.

## Change
- Excluded category labels from `_topic_anchor_tokens()`.
- Category remains available for display and organization; it is no longer treated as proof that a topic answers a query.
- Left semantic search, thresholds, and topic count unchanged.
- Added a regression test proving the transfer prompt does not anchor to the single-member creditor lesson.
- Added positive transfer-intent prompts and negative cross-intent guards.

## Files to replace
- `bot.py`
- `search_regression_cases.json`
- `test_genius_search.py`

Documentation files are included for reference. No knowledge-base JSON, `.env`, curated resource catalog, dependency file, or Discord configuration needs to be replaced.

## Validation
- 323 knowledge topics present.
- Full test suite: 146 passed.
- Positive and negative search regression tests pass.

## Install
Stop the bot. Back up the three files listed above. Extract this patch over the project folder, replacing those three files. Leave `.env` untouched. Run `python -m pytest -q`, then `python bot.py`.

Expected startup line: `323 Genius Bot knowledge topics loaded.`

## Retest
1. `how to transfer LLC membership interest to trust` → `How to Transfer an LLC Membership Interest to a Trust`
2. `does Wyoming protect a single member LLC from personal creditors` → `Wyoming Single-Member LLCs and Personal Creditors: What Is Protected`

The patch does not guarantee every paraphrase will retrieve identically; the two cross-intent cases are now explicitly regression-tested.
