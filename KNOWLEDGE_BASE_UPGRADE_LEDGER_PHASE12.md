# Knowledge Base Upgrade Ledger — Phase 12

**Date:** 2026-11-12  
**Base:** Phase 11 archive  
**Status:** Four substantive crypto custody/tax chapters; all pending appropriate external review.

## Chapters rebuilt

1. `1099da` — current 2025/2026 reporting phase-in, covered/noncovered security distinction, form-box interpretation, transferred-in assets, corrected forms, and a broker-to-ledger reconciliation workflow.
2. `cost-basis` — source-of-truth ledger, wallet/account-specific lot identification, FIFO fallback, fee distinctions, historical Rev. Proc. 2024-28 transition safe harbor, worked calculations, and balance reconciliation.
3. `crypto-transfers` — same-taxpayer transfer evidence, sender/receiver matching, fee-asset treatment, XRPL-specific records, and bridge/wrapper/third-party exceptions.
4. `seed-phrase` — device-native generation and verification, offline storage, passphrase risks, recovery drills, exposure response, and inheritance continuity without storing secret words.

## Source review

- IRS digital-asset FAQs 53, 56, 81–89, 93, 95, and 97 were reviewed against current text, including the 2025 updates relevant to 2026 transactions.
- 2026 Form 1099-DA instructions and IRS broker-reporting FAQs were checked.
- Trezor and Ledger primary documentation was checked for the cited product-specific backup and passphrase procedures; CISA phishing guidance supports anti-impersonation precautions.
- XRPL documentation was included only for XRPL transaction and fee fields.
- Full claim/source limitations are recorded in `SOURCE_REVIEW_REGISTER.md`.

## Quality and safety controls

- Each chapter has task-specific procedures, worked examples/scenarios, worksheets, assessment, verification, stop conditions, and dated source review.
- The recovery-phrase worksheet contains no secret-word field; the lesson explicitly prohibits entering a real phrase into a host computer, phone, website, chat, or support form.
- Tax content distinguishes own-wallet principal transfers from fee-asset dispositions, and avoids presenting Rev. Proc. 2024-28 as general permission to move basis between wallets.
- All four remain `substantive_but_incomplete_pending_*_review`; none is certified `field_guide_quality`.
- All 326 topic IDs and the existing five-command Discord interface remain unchanged.

## Verification

- `pytest -q`: 179 passed.
- Python compilation and JSON/topic/source/related-link integrity are checked before packaging.
- No live Discord test is claimed; production credentials, guild configuration, and optional runtime dependencies are unavailable in this build environment.
