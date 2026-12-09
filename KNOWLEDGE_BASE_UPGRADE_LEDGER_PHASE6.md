# Knowledge Base Upgrade Ledger — Phase 6

**Date:** 2026-11-12  
**Baseline:** Phase 5, 326 topics, 30 Academy guides, 83 structured tutorials  
**Result:** 326 topics, 30 Academy guides, 85 structured tutorials

## Scope

A focused update to tax reporting, retirement-account risk, beneficiary coordination, bank-wire protection, incident response, and wallet/security accuracy. No new topic IDs were added; existing lessons were strengthened.

## Work completed

- `1099da` and `1099-da`: rebuilt into tax-year-aware Form 1099-DA guidance, distinguishing 2025 gross-proceeds reporting from basis reporting for covered digital assets beginning with 2026 transactions. Added one eight-step lot-level reconciliation tutorial to the primary `1099da` entry; the `1099-da` alias cross-links to it. Covered transferred-in and noncovered assets, corrected-form process, and the rule that blank basis does not mean zero basis.
- `crypto-retirement-accounts`: expanded account-type, custody, plan-document, disqualified-person, prohibited-transaction, fee, liquidity, valuation, and professional-review controls. Added a structured due-diligence tutorial.
- `beneficiary-designations`: strengthened institution-confirmed primary/contingent beneficiary review and coordination with retirement plans, trusts, wills, and digital-asset estate access.
- `bank-wires`: strengthened out-of-band verification, changed-instruction controls, dual review, evidence preservation, and immediate fraud response. Added a seven-step wire-verification tutorial.
- `incident-response`: added crypto-specific seed exposure, exchange/email compromise, evidence preservation, and containment sequence.
- Wallet/security audit: removed unsupported Coldcard 2026 exploit claim; corrected blanket marketplace purchasing advice; removed overgeneralized firmware-update and PIN-wipe claims; clarified seed backup and SLIP-39 constraints; replaced dated hot-wallet rankings with a neutral comparison framework; clarified FDIC/SIPC scope and removed unsupported custodial cold-storage percentage claims.
- Added current IRS, NIST, CISA, SEC/Investor.gov, FDIC, SIPC, and manufacturer support references to relevant entries.

## Validation

- Knowledge topics: **326** (preserved; no duplicates added).
- Structured tutorials: **85**.
- Curated resource records: **74**; existing review statuses retained.
- Academy subject guides: **30/30** category coverage retained.
- Regression suite after the final bank-wire tutorial: **163 passed**.
- Python compilation: passed after the final bank-wire tutorial addition.
- Preflight: knowledge base, curated resources, and Academy guide checks passed. Expected environment warnings remain for absent production `.env`, Discord token/guild ID, `discord.py`, and `sentence-transformers`; preflight does not connect to Discord.
- No live Discord login, command sync, or message-rendering test was performed.

## Limitations

The content is educational, not individualized tax, legal, investment, or cybersecurity advice. Form 1099-DA rules are tax-year-specific. Retirement-account and beneficiary rules depend on plan documents, facts, and governing law. Wallet product features change; exact model/firmware claims must be checked against current manufacturer documentation. The package does not certify a hardware wallet or provider.
