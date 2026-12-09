# Phase 16 — Knowledge Base Audit

**Date:** 2026-11-14  
**Base:** Phase 15 cumulative package  
**Total topics:** 326  
**Completed end-to-end this build:** 3 (`wallet-backup`, `backups-321`, `seed-phrase-storage`)  
**Cumulative field-guide-quality topics:** 5 of 326 (`sim-swap`, `dust-attacks`, `wallet-backup`, `backups-321`, `seed-phrase-storage`)

## Completed chapters

### `wallet-backup` — Wallet Backup Strategy
Rebuilt as a self-custody recovery-planning chapter. Covers wallet architecture and recovery standards, confidentiality/durability/availability/recoverability trade-offs, physical media and location planning, optional passphrase dependencies, successor access without disclosing secrets, safe verification, loss/exposure response, troubleshooting, cost tiers, a non-secret plan worksheet, practical scenario, assessment, answer key, and maintenance triggers. Includes an original topic-specific illustration.

### `backups-321` — 3-2-1 Backups
Rebuilt as a data-resilience guide. Defines three copies, two media/systems, one off-site; adds RPO/RTO, ransomware isolation, offline/immutable options, encryption-key recovery, monitoring, sample/full restore testing, failure modes, cost tiers, worksheet, scenario, assessment, and answer key. Explicitly warns not to blindly apply ordinary file-backup replication to wallet seed phrases. Includes an original diagram.

### `seed-phrase-storage` — Physical Seed Phrase Storage Methods
Rebuilt as a physical storage decision guide. Compares paper, metal, multiple copies, and supported threshold shares; separates durability from confidentiality; covers threat ranking, compatibility, passphrase trade-offs, successor access, inspection/replacement, safe recovery, common mistakes, worksheet, scenario, assessment, and answer key. Includes an original decision diagram.

## Important technical distinctions preserved

- BIP-39 and SLIP-39 are different recovery formats and are not interchangeable by assumption.
- SLIP-39 threshold backup and multisignature transaction authorization are different mechanisms.
- An optional passphrase is implementation-specific; Trezor's documented behavior is not generalized to every wallet.
- A metal backup can improve resistance to selected environmental hazards but does not prevent theft or disclosure.
- A backup check or recovery drill must not expose a real secret to a website, ordinary computer form, chat, AI tool, or untrusted support person.
- The 3-2-1 rule is for general data backups; multiplying seed phrase copies increases secret exposure.

## Build accounting

- 326 topic IDs preserved.
- Exactly 3 topics completed end-to-end in this build; no partial content edits to other topics.
- Cumulative certified topics: 5 of 326.
- Added three topic-specific images/diagrams with alt text, captions, attribution, and clean source metadata.
- Existing five-command interface and bot runtime code unchanged.

## Verification

See `PHASE16_MANIFEST.json` for exact tests, compilation, and preflight results. Automated checks validate topic schema, tutorial artifacts, local image paths/metadata, and the critical 3-2-1 versus wallet-secret distinction. No live Discord session or wallet transaction is claimed.

## Remaining review queue after Phase 16

- 210 topics remain labeled `draft_for_subject_matter_review`.
- 9 topics remain labeled `substantive_but_incomplete`.
- 5 topics are certified `field_guide_quality`.
- Other topics may have no tutorial review status and remain outside the certified count.

These labels are intentionally conservative; tutorial presence alone does not count as completion.
