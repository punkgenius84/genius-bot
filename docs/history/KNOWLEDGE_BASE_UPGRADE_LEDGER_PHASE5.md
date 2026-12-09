# Knowledge Base Upgrade Ledger — Phase 5

**Date:** 2026-11-12  
**Baseline:** Phase 4, 326 topics, 30 Academy guides  
**Result:** 326 topics, 30 Academy guides, 83 structured tutorials

## Scope

No new topics were added. Nine existing high-risk lessons were upgraded because the material existed but lacked a distinct, structured procedure.

## Tutorials upgraded

- `seed-phrase` — safe recovery verification, passphrase dependency, backup resilience, exposure response.
- `cold-wallets` — threat model, device provenance, initialization, recovery, on-device transaction review, firmware hygiene, test transactions.
- `crypto-trust` — trust purpose, fiduciary authority, ownership/custody classification, provider constraints, key governance, tax review, funding and annual review.
- `estate-keys` — non-secret inventory, legal versus technical access, fiduciary coordination, provider claims, basis records, successor drill.
- `exchange-security` — email-first security, MFA, sessions/API keys, withdrawal controls, recovery, counterparty risk and alerts.
- `account-recovery` — dependency mapping, authenticator inventory, recovery-channel hardening, offline fallback, safe practice and escalation.
- `mfa` — phishing-resistant methods, enrollment, recovery factors, factor removal, testing and monitoring.
- `passkeys` — synced versus device-bound models, sync-account security, enrollment, fallback, cross-device verification and revocation.
- `custodial-wallet-risk` — legal entity, custody/insolvency terms, regulatory scope, proof-of-reserves limitations, insurance boundaries and exposure criteria.

## Integrity and testing

- Added focused regression tests for tutorial uniqueness, seven-step minimum, content depth, worksheets, verification, expected practice outputs, related-topic links, and secret-handling boundaries.
- `python -m pytest -q`: **158 passed**.
- `python -m py_compile bot.py preflight.py check_resources.py build_academy_guides.py`: passed.
- Preflight: 326 topics, 74 curated resources with valid tags, 30/30 Academy guides. Expected environment warnings remain for missing local `.env`, `discord.py`, and `sentence-transformers` in the build environment.
- No live Discord login, command sync, or message rendering was performed.

## Source and safety notes

- Added direct references for NIST SP 800-63B-4, FIDO Alliance passkeys, XRPL cryptographic keys, SEC Investor.gov custody guidance, IRS estate/trust material, and Florida fiduciary digital-access law.
- Educational material only. Trust funding, estate administration, fiduciary authority, tax elections, provider terms, and insurance claims require review of current governing documents and qualified professional advice.
- Never place recovery phrases, private keys, PINs, passwords, or recovery codes in wills, trust instruments, general inventories, public filings, email, chats, or bot prompts.
