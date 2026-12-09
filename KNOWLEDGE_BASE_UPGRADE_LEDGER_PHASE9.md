# Knowledge Base Upgrade Ledger — Phase 9

**Date:** 2026-11-12  
**Project:** Waynes World After Dark  
**Base:** Phase 8 package  
**Scope:** First subject-by-subject quality-review tranche; no change to Discord command behavior.

## Work completed

### High-risk wallet/custody procedures rewritten
11 tutorials were rewritten with eight concrete, task-specific steps, a scenario, verification criteria, assessment questions, safety stop conditions, and a non-secret worksheet:

- `wallet-backup`
- `seed-phrase-storage`
- `seed-phrase-digital`
- `hardware-wallet-firmware`
- `hardware-wallet-pin`
- `address-verification`
- `blind-signing`
- `wallet-drainer`
- `dust-attacks`
- `multisig-governance`
- `inheritance-crypto`

The procedures emphasize exact model/vendor documentation, independent recipient verification, secret-safe recovery testing, separation of PIN/passphrase/recovery phrase, and the distinction between exposed recovery material and exposed transaction approvals.

### Agency-sensitive material updated
- `1099da`: updated against the current 2026 IRS instructions. For sales after 2025, gross-proceeds reporting generally applies; basis reporting is required for covered digital-asset securities, while noncovered basis reporting is generally not mandatory and may be voluntary. Optional methods can apply to qualifying stablecoin and NFT transactions.
- `fdic-crypto`: clarified that FDIC coverage applies to eligible deposits at insured banks, not crypto assets or a non-bank provider's obligations. The customer’s actual legal account and pass-through structure matter.

## Review status — intentionally conservative

- Topics: **326** (unchanged).
- Topics with structured tutorials: **326/326** (unchanged).
- Tutorials marked **substantive but incomplete**: **13**.
- Phase 8 tutorials still marked **draft for subject-matter review**: **212**.
- Earlier tutorials not promoted by this phase: **101**.
- Tutorials labeled **field-guide quality**: **0**.

The 11 rewritten wallet tutorials still require model-specific primary-source verification before promotion. The IRS and FDIC updates were checked against primary agency pages and are marked accordingly. No legal, tax, medical, or product certification is implied.

## Validation

- Added regression coverage for wallet secret-handling boundaries, full-address verification, blind-signing stop conditions, and review-state counts.
- Existing topic IDs and the five-command Discord interface remain unchanged.
- No live Discord login, command sync, or message-rendering test is claimed.

## Next tranche

Continue by reviewing crypto tax and XRP Ledger material against current IRS and XRPL primary sources, then legal/estate/LLC material against current jurisdiction-specific statutes and agency guidance. Practical safety material (food preservation, wild-game handling, heat illness, generators, and small engines) requires its own authoritative procedural review before any field-guide-quality promotion.
