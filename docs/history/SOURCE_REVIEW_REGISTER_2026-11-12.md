# Source Review Register

Updated: 2026-11-12

## Current snapshot

- Knowledge topics: **326**
- Topics with at least one attached source URL: **320**
- Topics without attached source URLs: **6**
- Distinct source URLs across topic entries: **452**

All remaining unsourced entries are internal Genius Bot implementation topics. They are supported by the local source code, tests, README, and operational documentation rather than external websites. No general external URL would materially improve their accuracy.

## Internal documentation-only topics

### `faq-reload` — Hot Reloading the FAQ Database
- Category: Bot / Deployment
- Required evidence: verify the behavior against the current local `bot.py`, `test_genius_search.py`, and relevant project documentation before changing the answer.

### `false-positives` — FAQ Keyword False Positives
- Category: Bot / Deployment
- Required evidence: verify the behavior against the current local `bot.py`, `test_genius_search.py`, and relevant project documentation before changing the answer.

### `knowledge-base-sources` — Knowledge Base Source Hygiene
- Category: Bot / Deployment
- Required evidence: verify the behavior against the current local `bot.py`, `test_genius_search.py`, and relevant project documentation before changing the answer.

### `genius-bot-scope` — Genius Bot Scope
- Category: Bot / Deployment
- Required evidence: verify the behavior against the current local `bot.py`, `test_genius_search.py`, and relevant project documentation before changing the answer.

### `genius-bot-reload` — Genius Bot Knowledge Reload
- Category: Bot / Deployment
- Required evidence: verify the behavior against the current local `bot.py`, `test_genius_search.py`, and relevant project documentation before changing the answer.

### `genius-bot-search` — Genius Bot Search
- Category: Bot / Deployment
- Required evidence: verify the behavior against the current local `bot.py`, `test_genius_search.py`, and relevant project documentation before changing the answer.

## Source policy

- Prefer primary sources: statutes, regulators, government agencies, protocol documentation, official standards, and the relevant vendor’s current terms/support pages.
- A source URL is a pointer, not proof that every sentence has been independently verified. Distinguish a search result, a successful page fetch, and claim-level review.
- For tax and legal content, state the jurisdiction and tax year; avoid individualized conclusions.
- For dynamic fees, use current official disclosures and live quotes; never invent a fixed rate.
- For XRP/Ripple/XRPL/RLUSD/tokenization claims, identify the exact company, network, asset, product, operational stage, and evidence of actual use.
- Do not attach broad or unrelated URLs solely to increase source coverage.

## New primary references added 2026-11-12

### `probate-basics` — Probate Basics
- Florida statutory references: Florida Statutes §§ 732.502, 733.608, and 733.707.
- Verify current law and the governing state; Florida is an orientation example, not a universal rule.

### `durable-power-of-attorney` — Durable Power of Attorney
- Florida statutory references: Florida Statutes §§ 709.2104, 709.2105, 709.2108, and 709.2109.
- Critical boundary: Florida POA authority terminates at the principal's death; post-death authority must be established separately. Confirm the current statute and document execution with Florida counsel.

### `cost-basis` and `crypto-transfers` — Digital-asset basis and transfer records
- IRS Digital Asset FAQs, including wallet/broker-specific identification and recordkeeping requirements, and IRS Publications 550 and 551.
- Rev. Proc. 2024-28 is referenced only as a limited transition safe harbor; eligibility and required allocation records must be reviewed before reliance.
- A crypto-denominated fee may be a disposition; keep fee treatment separate from the principal transfer and confirm the tax-year guidance.

These sources are attached to the relevant topics. Their presence does not mean the lessons have received individualized legal or tax review.

## Phase 5 source additions and scope notes — 2026-11-12

### Crypto recovery and XRPL key security
- `seed-phrase`: XRPL documentation on cryptographic keys is included for the distinction between master and regular keys and the consequences of secret-key compromise. The guide remains wallet-standard-aware; XRPL key management is not assumed to describe every chain or hardware wallet.
- `cold-wallets`: SEC Investor.gov crypto custody guidance supports the custody-risk framing. Device-specific setup, firmware, and recovery steps must still be checked against the selected manufacturer's current official documentation.

### Estate, trust, and fiduciary access
- `crypto-trust`: IRS Publication 559 and Form 1041 instructions are linked as federal estate/trust tax references. They do not determine the tax treatment of a particular trust funding transaction.
- `estate-keys`: IRS estate administration references and Florida Statutes Chapter 740 are linked. Chapter 740 is a Florida orientation only; the governing state's enacted fiduciary digital-access law and provider terms must be checked.

### Account authentication and custody
- `exchange-security`, `account-recovery`, `mfa`, and `passkeys`: NIST SP 800-63B-4 is the primary standards reference for authentication and authenticator management; FIDO Alliance passkey material is used for passkey-specific behavior. Provider recovery behavior still varies by service.
- `custodial-wallet-risk`: SEC Investor.gov custody guidance is included. Regulatory status, custody terms, reserve attestations, and insurance wording must be checked for the exact legal entity and service; proof of reserves is not treated as proof of solvency.

These are source additions and educational procedure updates, not claim-by-claim professional certification. Verify current provider documents and applicable law before real-world action.


## Phase 6 source additions and wallet/security audit — 2026-11-12

### Tax reporting and retirement accounts
- `1099da` and `1099-da`: current IRS 2026 Form 1099-DA instructions, IRS recipient guidance, and broker-reporting FAQs. The lessons distinguish 2025 gross-proceeds reporting from 2026-and-later covered-security basis reporting and explicitly treat missing basis as an evidence gap, not zero basis. The exact tax-year instructions must be checked before filing.
- `crypto-retirement-accounts`: IRS IRA FAQ, Publication 590-A, prohibited-transaction guidance, and retirement-plan investment FAQs. The lesson distinguishes legal permission, plan/custodian permission, and safe operational custody; it does not endorse a provider or structure.
- `beneficiary-designations`: IRS retirement beneficiary guidance and Department of Labor plan-participant materials. Account-specific designations and governing documents must be checked with the institution and counsel.

### Wallet and security corrections
- `hardware-wallet-comparison`: removed an unsupported July–August 2026 Coldcard weak-seed exploit narrative and its unsubstantiated loss totals. Replaced fixed brand/chip rankings with a model- and firmware-specific evaluation framework. Manufacturer sources are evidence for their own verification mechanisms, not independent certification of overall safety.
- `wallet-verification`: corrected the blanket “never marketplace” rule. Purchase channels must be checked against the exact manufacturer's current authorized-seller guidance; Trezor currently identifies its official Amazon storefront as an accepted channel.
- `hardware-wallet-firmware` and `hardware-wallet-pin`: removed overgeneralized claims about update prompts and wipe behavior. Both now direct users to exact-model manufacturer instructions and distinguish device PIN prompts from recovery-phrase disclosure.
- `seed-phrase-storage`: clarified that Shamir/SLIP-39 is not a DIY word-splitting technique and should be used only with compatible wallet/recovery tooling and a tested zero-balance recovery process.
- `hot-wallet-comparison`: replaced dated product rankings and feature claims with a vendor-neutral evaluation framework because app features, chains, and transaction simulation change frequently.
- `custodial-wallet-risk`: removed blanket cold-storage percentage claims and clarified FDIC deposit-insurance versus SIPC brokerage protection boundaries. Neither protects crypto assets against market loss or general platform failure.
- `mfa`, `passkeys`, and related account lessons: added NIST SP 800-63B-4 and current CISA identity-security references.

These are focused content corrections and primary-source additions, not independent hardware certification, legal/tax advice, or a guarantee that every vendor feature has been exhaustively tested. Dynamic product features and plan terms require fresh verification before a user acts.


## Phase 7 source additions and review boundaries — 2026-11-12

### XRPL protocol operations
- `xrpl-reserves-current`: XRPL reserve documentation plus `server_info` and `account_info` API references. Reserve figures are dynamic; the lesson requires validated ledger values and records the ledger index.
- `xrpl-amm`, `xrpl-dex`, `xrpl-clawback`, and `xrpl-account-delete`: XRPL protocol documentation and transaction references. The tutorials teach inspection and risk analysis; they do not promise liquidity, returns, redemption, or issuer legal authority.

### GitHub and Discord platform security
- `github-secrets` and `ci-cd-security`: GitHub Actions secret and security-hardening guidance, plus OWASP Top 10:2025. The lesson emphasizes least privilege, OIDC where supported, pinned dependencies, and isolation of untrusted workflows.
- `discord-command-sync` and `discord-rate-limits`: official Discord application-command and rate-limit documentation. Do not hard-code a universal request rate; follow server response metadata.

### Defensive security testing
- `rules-of-engagement`, `vulnerability-assessment`, and `port-scanning`: CISA penetration-testing and KEV resources, NVD, and OWASP Web Security Testing Guide. All active testing is conditioned on written authorization and exact scope; third-party systems are excluded absent separate approval.

### Banking, identity, and endpoint security
- `fdic-insurance`: FDIC insured-deposit brochure and EDIE estimator. Coverage depends on actual insured bank, deposit product, legal owner, and ownership category; crypto is not FDIC-insured.
- `sipc`: SIPC investor guidance. Coverage is limited to qualifying customer property at a failed SIPC-member brokerage and is not market-loss protection or general crypto insurance.
- `credit-freeze`: FTC and IdentityTheft.gov references. The three nationwide bureau freezes are separate actions; confirm current bureau processes directly.
- `ransomware`, `data-breach-response`, `software-updates`, `safe-cloud-sharing`, and `browser-security`: CISA, FBI IC3, FTC/IdentityTheft.gov, and official Microsoft/Google support documentation. Vendor pages support only the named vendor's product behavior.

URLs were added as topic references; this does not mean every page was independently fetched or that every claim received professional certification. Dynamic rules and vendor procedures must be rechecked before use.


## Phase 9 primary-source verification checkpoint — 2026-11-12

| Topic | Primary source | Review result | Remaining limitation |
|---|---|---|---|
| Form 1099-DA | https://www.irs.gov/instructions/i1099da | Verified against current 2026 instructions: gross-proceeds reporting after 2025; basis reporting for covered securities; noncovered basis generally not mandatory; optional methods may apply | Recheck instructions for each tax year and taxpayer-specific facts |
| Form 1099-DA recipient actions | https://www.irs.gov/businesses/understanding-your-form-1099-da | Verified: taxpayer must use own records and calculate basis; information return does not replace reporting duty | Tax return application remains CPA/tax-professional matter |
| FDIC crypto boundaries | https://www.fdic.gov/resources/deposit-insurance | Verified: eligible bank deposits are insured; crypto assets and non-deposit products are not | Account ownership and pass-through coverage must be assessed individually |
| Physical/digital wallet backup, firmware, PIN, signing, address checks, multisig, inheritance | Existing manufacturer and regulator links retained per topic | Procedures rewritten to require exact model/vendor instructions and secret-safe handling | Primary manufacturer references still need per-model verification; not promoted to field-guide quality |


## Phase 10 preparedness and communications references — 2026-11-12

### `hurricane-flood-preparedness`
- NOAA National Hurricane Center hurricane preparedness and storm-surge risk maps; National Weather Service hurricane and flood safety; Ready.gov hurricane/flood guidance; Florida Division of Emergency Management. Local evacuation zones and shelter instructions remain county-specific and must be checked at the time of use.

### `72-hour-emergency-kit` and `home-emergency-plan-family`
- Ready.gov emergency kit and family planning resources; FEMA citizen preparedness guide and family communications plan. Water quantities are presented as a baseline rather than a maximum; medical, pet, heat, and sanitation needs require household-specific adjustment.

### `ham-radio-getting-started`
- FCC Amateur Radio Service and current 47 CFR Part 97; ARRL licensing education, getting licensed, repeaters, and FCC RF-safety guidance. Local repeater settings and band plans must be confirmed with the local coordinator; no static frequency list is asserted.

### `portable-generator-safe-operation`
- CPSC carbon-monoxide guidance and 2026 hurricane-season warning; OSHA portable generator safety publication. The outdoor 20-foot separation and exhaust-direction guidance is stated explicitly. Transfer-switch and household-wiring work is referred to a qualified electrician. Model-specific output, grounding, weather, maintenance, and refueling instructions remain governed by the exact manufacturer manual.

These references support the Phase 10 chapter framework; they do not constitute professional engineering, medical, legal, or emergency-management certification.

## Phase 11 primary-source checkpoint — 2026-11-12

| Topic | Primary source reviewed | What it supports | Remaining limitation |
|---|---|---|---|
| `outdoor-first-aid-emergency-response` | American Red Cross first-aid steps, life-threatening external bleeding, and CPR steps | Scene safety, check/call/care sequence, emergency activation, CPR/AED basics, direct pressure and escalation | This is an orientation, not a certified course; instructor review and current CPR guideline review remain required |
| `water-safety-treatment-outdoors` | CDC outdoor water-treatment guidance and CDC Yellow Book water-disinfection chapter | Boiling time, filter pore-size/certification caveats, virus/parasite distinctions, chemical-contamination limitations, UV and iodine cautions | Product-specific claims require checking the exact device manual/certification; local advisories control |
| `food-preservation-pressure-canning-meat` | National Center for Home Food Preservation/USDA tested meat processes and pressure-canner instructions; CDC home-canned-food botulism prevention | Exact recipe dependency, pressure canner requirements, venting, gauge/altitude variables, pressure-loss restart, botulism risk | This chapter is not a recipe; the current product-specific process must be selected and checked for every batch; extension review remains required |
| `food-water-storage-rotation` | Ready.gov water planning; CDC disaster food-safety guidance; FoodSafety.gov power-outage chart | Household water planning baseline, refrigerator/freezer outage timelines, safe temperature and discard principles | Household, pet, medical, and local water-advisory needs vary; local utility/health-department instructions control |

The source pages were checked during Phase 11 research. This supports the specific statements listed above, not blanket certification of each complete chapter. These four chapters remain marked substantive/incomplete pending instructor, product, extension, or local review as applicable.

## Phase 12 primary-source checkpoint — 2026-11-12

| Topic | Primary source reviewed | What it supports | Remaining limitation |
|---|---|---|---|
| `1099da` | 2026 IRS Instructions for Form 1099-DA; IRS broker-reporting FAQs; IRS digital-asset transaction FAQs | 2025 gross-proceeds reporting phase-in; 2026 covered-security basis reporting; noncovered and optional reporting distinctions; transfer-in fields; limits on broker use of customer-provided acquisition data; reconciliation/recordkeeping | Must recheck exact tax-year instructions, corrected forms, optional reporting rules, and taxpayer facts before filing |
| `cost-basis` | IRS digital-asset FAQs 53, 56, 81–89, 93, 95, 97; Rev. Proc. 2024-28; IRS Publications 551 and 544 | Purchase transaction-cost treatment; own-wallet transfer rule; crypto-paid service fee treatment; wallet/account-specific specific identification and FIFO fallback; 2025 transition safe harbor for eligible unattached-basis allocation; records required | Historical multi-wallet/universal accounting and safe-harbor eligibility require CPA review; do not treat the safe harbor as general basis movement authority |
| `crypto-transfers` | IRS digital-asset FAQs 53, 81, 97; XRPL transaction-cost and Payment documentation | Same-taxpayer wallet transfer treatment; crypto fee asset disposal; transfer evidence and XRPL-specific transaction fields/fees | Bridges, wrappers, swaps, third-party transfers, and DeFi are not automatically covered by the simple own-wallet rule; transaction facts matter |
| `seed-phrase` | Trezor wallet-backup, passphrase, and recovery troubleshooting documentation; Ledger recovery-phrase guidance; CISA phishing guidance; XRPL cryptographic-key documentation | Device-specific backup/recovery behavior, offline storage, passphrase risk, fake-support/phishing defenses, and key custody principles | Trezor/Ledger procedures apply only to their documented products; exact model/firmware and recovery flow must be checked before action |

The IRS FAQ pages were checked in this phase and contain 2025 additions relevant to 2026 lot identification and recordkeeping. The tax chapters distinguish source-supported rules from examples and require tax-professional review for complex facts. Vendor references are explicitly not generalized across all wallet products.

## Phase 14 — SIM-swap and port-out defense (2026-11-12)

Topic: `sim-swap` — SIM Swap & Number-Port-Out Defense: Account Hardening, Recovery, and Incident Response.

Claim-level primary-source review:
- FCC 23-95 / 88 FR 85794: U.S. wireless-provider authentication and notification requirements for SIM changes and number ports; source used to distinguish SIM swap from port-out and to avoid promising that consumer-facing locks are universal. https://docs.fcc.gov/public/attachments/FCC-23-95A1.pdf
- FTC consumer guidance: attack mechanism, warning signs, carrier account PIN, stronger authentication, and response steps. https://consumer.ftc.gov/consumer-alerts/2019/10/sim-swap-scams-how-protect-yourself
- CISA Mobile Communications Best Practice Guidance (December 2024): FIDO/phishing-resistant authentication, SMS MFA limitations, and authenticator-code caveats. https://www.cisa.gov/sites/default/files/2024-12/guidance-mobile-communications-best-practices.pdf
- CISA Secure Our World: strong password baseline. https://www.cisa.gov/secure-our-world/use-strong-passwords

Reviewed 2026-11-12. Carrier feature availability and naming remain account-specific and must be confirmed with the current provider. The lesson explicitly labels those as open variables rather than asserting universal availability.


## Phase 15 source review — `dust-attacks` — 2026-11-14

- USENIX Security 2025 research supports the address-poisoning mechanism and measured Ethereum/BNB Smart Chain observations; its results are not generalized to every network.
- MetaMask Help Center supports the vendor-specific explanation of look-alike history entries, complete-address verification, address books, and device confirmation. MetaMask detection claims are not attributed to other wallets.
- XRPL.org primary documentation supports Destination Tag semantics, reserve-dependent account funding, transaction-cost behavior, and direct XRP Payment lifecycle. Dynamic reserve/fee settings are not hard-coded as permanent.
- Peer-reviewed Bitcoin dust research supports the privacy/deanonymization discussion only for the studied Bitcoin context.
- FBI IC3 and FTC sources support evidence preservation and reporting guidance after a crypto scam. Neither guarantees recovery.
- Reviewed 2026-11-14. No real-world wallet transaction or live Discord test performed.

## Phase 16 — wallet backup and general data resilience (2026-11-14)

| Topic | Primary references checked | Review boundary |
|---|---|---|
| Wallet Backup Strategy (`wallet-backup`) | Trezor wallet backup formats and recovery; Trezor passphrase behavior; SLIP-39 documentation; BIP-39 specification | Trezor passphrase and model-specific backup behavior is explicitly attributed to Trezor and not generalized to all wallets. BIP-39 and SLIP-39 compatibility must be checked for the exact wallet. |
| 3-2-1 Backups (`backups-321`) | FBI IC3 joint ransomware advisory; CISA StopRansomware guidance; ENISA technical implementation guidance (2025) | General data backup guidance. 3-2-1 is not presented as a rule for duplicating wallet seed phrases. RPO/RTO are planning concepts; no universal backup frequency is prescribed. |
| Physical Seed Phrase Storage (`seed-phrase-storage`) | Trezor physical backup and recovery instructions; Trezor backup format and passphrase documentation; SLIP-39 documentation | No product is claimed to be universally fireproof, waterproof, theft-proof, or compatible with every format. Threshold backup is conditional on native support and exact parameters. |

Phase 16 review date: 2026-11-14. Vendor instructions can change; verify the current model/firmware documentation before performing a real recovery.
