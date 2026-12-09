# Knowledge Base Quality Audit

Updated: 2026-11-12 — Phase 8 complete tutorial-coverage pass

Topics: **326**

## Current snapshot

Topics: **326**

- Topics: **326**
- Topics with at least one source URL: **320**
- Topics without attached source URLs: **6**
- Distinct source URLs across topic entries: **432**
- Newly added Phase 8 tutorials: **224**, all labeled `draft_for_subject_matter_review` until a human subject-matter/source review is completed
- Structured tutorials: **326** (all knowledge topics now have a structured tutorial)
- Topics without a structured tutorial: **0**
- All **54** categories have structured tutorial coverage
- Detailed category labels: **54**
- Topics with at least one related-topic link: **237**
- Maximum related-topic links on one topic: **15**
- Exact duplicate answer bodies: **0**
- Curated resources: **74**
- Curated resource link states: **61 working, 10 inconclusive, 3 search-result verified**
- Curated resource content states: **68 reviewed, 6 not reviewed**

## Answer depth profile

| Answer length | Topics |
|---|---:|
| under 500 | 0 |
| 500–1,499 | 117 |
| 1,500+ | 209 |

No topic is currently below 500 characters. This is an audit signal, not a quality guarantee: short topics were expanded only where the subject needed context, practical guidance, examples, warnings, or troubleshooting. A longer answer is not automatically a better answer.

## Work completed in this pass

- Substantively expanded **123 distinct topics** across crypto security, XRPL, Ripple/RLUSD, banking, personal finance, tax records, LLCs, trusts, estate planning, cybersecurity, application security, and local bot operations.
- Reworked concise definitions into lessons with practical steps, examples, common mistakes, risk boundaries, and recovery/troubleshooting guidance where appropriate.
- Added or strengthened primary-source links for official IRS, FDIC, FinCEN, Florida Legislature, NIST, CISA, OWASP, SEC/Investor.gov, CFPB, FTC, Discord, Microsoft, XRPL, Ripple, OnePay, and other relevant publisher guidance.
- Added a regression test requiring high-risk financial, tax, security, and crypto lessons to have substantial content, source links, and valid related-topic links.
- Preserved the Academy category pagination, topic pagination, related-topic selector, All Subjects return path, and exact-topic curated-resource matching.
- Added specific cautions distinguishing XRP from XRPL, Ripple, and RLUSD; bank deposits from crypto balances; FDIC from SIPC; passkeys from weaker MFA; and a tokenized security from a cryptocurrency.

Source URLs are attached to **320 of 326 topics**. The six remaining unsourced entries are internal bot implementation notes listed in `SOURCE_REVIEW_REGISTER.md`. A source URL is not a substitute for claim-by-claim legal, tax, or technical review.

## Curated resource quality

68 of 74 curated resources have dated content-review notes; six remain not reviewed. Current link states: **61 working**, **10 inconclusive**, **3 search-result verified**, and **0 confirmed broken**. The ten inconclusive pages were blocked or timed out during automated retrieval; that is not evidence they are dead. See `RESOURCE_REVIEW_REGISTER.md` for per-resource publishers, tags, and limitations.

## Academy and retrieval integrity

- Category selection paginates across Discord’s 25-option select-menu limit; topic selection also paginates.
- Academy lessons offer Learn, Tutorial, Resources, related-topic navigation, and an All Subjects return path.
- Every related-topic ID resolves to a real topic; self-links and broken targets are rejected by tests.
- Curated resources are matched by exact topic tags; fuzzy title overlap cannot leak unrelated links into a lesson.
- Confirmed broken resources and entries marked `needs_update` or `rejected` are suppressed from user-facing recommendations. Link status and content-review status are displayed separately.
- The resource loader preserves case-sensitive topic IDs, including the distinct `rLUSD` and `rlusd` keys. Regression tests execute the actual loader against all 74 catalog records.

## Category counts

| Category | Topics |
|---|---:|
| AI & Technology | 1 |
| Amateur Radio / Emergency Communications | 1 |
| Amateur Radio / Equipment | 1 |
| Amateur Radio / Fundamentals | 1 |
| Amateur Radio / Operations | 1 |
| Banking & Finance | 18 |
| Bot / Deployment | 23 |
| Computer Security | 45 |
| Crypto Finance | 10 |
| Crypto Security | 35 |
| Crypto Tax | 12 |
| Defensive Pentesting | 21 |
| Defensive Security | 6 |
| Developer Security | 5 |
| Developer Tools | 2 |
| Food Preservation / Canning | 2 |
| Food Preservation / Curing & Drying | 2 |
| Food Preservation / Field Cooling | 1 |
| Food Preservation / Fish Preservation | 1 |
| Food Preservation / Fundamentals | 1 |
| Foraging / Identification & Safety | 3 |
| Foraging / Preparation | 2 |
| LLC / Trust / Estate | 20 |
| LLCs / Finance | 1 |
| LLCs / Legal | 2 |
| LLCs / Tax | 1 |
| Markets / Tokenization | 2 |
| Networking | 5 |
| Outdoor Skills / Fire Safety | 1 |
| Outdoor Skills / First Aid | 2 |
| Outdoor Skills / Navigation | 1 |
| Outdoor Skills / Scoutcraft | 1 |
| Outdoor Skills / Stewardship | 1 |
| Outdoor Skills / Survival | 1 |
| Outdoor Skills / Water Safety | 1 |
| Outdoor Skills / Weather Safety | 1 |
| Personal Finance | 3 |
| Practical Mechanics / Automotive | 5 |
| Practical Mechanics / Generators | 3 |
| Practical Mechanics / Small Engine Repair | 4 |
| Preparedness / Emergency Kits | 1 |
| Preparedness / Planning | 1 |
| Preparedness / Severe Weather | 1 |
| Preparedness / Supplies | 1 |
| Privacy & Security | 5 |
| Residency / Tax | 1 |
| Security / Finance | 1 |
| Taxes & Accounting | 5 |
| Technology & Troubleshooting | 5 |
| Wild Harvest / Camp Cooking | 2 |
| Wild Harvest / Fish & Game | 4 |
| XRP / Banking | 6 |
| XRP / XRPL | 26 |

## Validation

- `python -m py_compile bot.py preflight.py` passed.
- `pytest -q`: **123 passed**.
- Knowledge JSON schema, source uniqueness, related-topic references, exact answer-body uniqueness, and resource-tag references were checked.
- The actual curated-resource loader accepted all 68 records.
- Preflight confirmed 308 topics, 68 resource records, and complete topic-tag resolution. In this build container it warned that `.env`, `discord.py`, and `sentence-transformers` were absent; those are expected to exist in the user’s local Windows installation. Preflight does not connect to Discord.
- Live Discord UI/model inference was not performed by this packaging environment. The user has confirmed `/academy` works and the bot starts locally after the startup fix.


## 2026-11-12 — Phase 7 tutorial expansion

- Added 17 net new structured tutorials across XRPL operations, GitHub/Discord deployment security, defensive testing, banking protection, personal identity protection, and computer-security response. Three existing tutorials were replaced with more operational versions.
- XRPL reserve guidance now calculates from validated ledger reserve fields and `OwnerCount`; the documented 1 XRP / 0.2 XRP Mainnet values are explicitly date-stamped and not treated as permanent constants.
- Added practical AMM/DEX evaluation, issuer clawback, account-deletion blocker, secret rotation, command-scope, rate-limit, CI/CD trust-boundary, written authorization, vulnerability validation, port-scan, FDIC/SIPC, credit-freeze, ransomware, breach-response, patching, cloud-sharing, and browser-hardening workflows.
- Current snapshot: 326 topics, 102 structured tutorials, 224 topics without structured tutorials, 320 topics with sources, 432 distinct source URLs, 54 categories, and 30 Academy guides. Every category has at least one structured tutorial.
- Regression suite: 167 passed; Python compilation and preflight knowledge/resource/guide checks passed. Live Discord behavior was not tested in this packaging environment.
- The 224 topics without tutorials retain their Learn content and are not represented as complete step-by-step courses. See `KNOWLEDGE_BASE_UPGRADE_LEDGER_PHASE7.md`.

## 2026-11-08 — Academy instructional-quality correction

The user's live Discord review exposed that the Learn and Tutorial actions were displaying substantially the same overview. This was a product-quality defect: a longer answer is not automatically a tutorial.

- Rebuilt `ham-radio-emergency-comms-ares` into a 10,155-character instructional overview with role distinctions, local coordination, net types, a check-in example, message-handling example, forms/logs, station preparation, safety/privacy, and a staged first-month learning path.
- Added a separate structured `tutorial` object: prerequisites, equipment, six guided steps, practice scenario, sample exchange, assessment checklist, safety stop conditions, and next steps.
- Academy lessons now paginate long answers at paragraph boundaries. This prevents content after Discord's embed description limit from disappearing.
- Academy Tutorial renders structured tutorials when authored. Other topics without structured tutorials explicitly disclose that limitation instead of repeating the overview and calling it a tutorial.
- Curated resource catalog increased from 65 to 68. 65 records retain reviewed content notes; three new ARRL/FEMA entries remain `not_reviewed` pending direct page inspection. Their links are marked `search_result_verified`, not `working`.
- Regression suite: **123 passed**; Python compilation passed. No live Discord rendering test was possible in the packaging container because `discord.py` is not installed.

This is the first complete example of the new instructional standard, not a claim that all 308 topics now have bespoke tutorials. The next content work should author structured tutorials for the highest-value practical and high-risk topics, while preserving the distinction between overview, walkthrough, and curated references.

## 2026-11-08 Academy subject-guide expansion

- Added `academy_guides.json` with 29 category guides matching all 29 current top-level `/academy` subject areas.
- Guides map all 308 topic records and contain approximately 32,000 words of original category-level instructional material in total.
- Each guide includes a subject overview, audience, learning outcomes, sequenced modules, worked example, applied exercise, field checklist, safety/legal/accuracy boundaries, knowledge-check questions, beginner-to-advanced mastery path, topic-by-topic map, and relevant academic/specialist references.
- The category menu now exposes a **Subject Guide** button alongside the topic selector. Guides paginate across Discord embeds and provide a **Browse topics** return action.
- Harvard CS50 materials and selected MIT OpenCourseWare courses are mapped only to relevant categories. Course access notes distinguish free self-study/audit from paid certificate/graded options; MIT OCW is described as self-guided without academic credit or certificates.
- Startup and `/genius-reload` validate exact category coverage, topic references, and HTTPS source/course links. Preflight reports guide coverage.
- The 29 guides are structurally validated but remain labeled `draft_for_subject_matter_review`; this is not a claim of independent expert peer review. Current legal, tax, financial, safety, food-preservation, wildlife, and radio-regulatory guidance must continue to be checked against primary authorities.
- Regression suite: 126 tests passing; Python compilation passed. Live Discord rendering still requires the user's local test because the packaging environment does not include the Discord runtime or production `.env`.

## 2026-11-10 — Business and LLC expansion

- Current topics: **316** (up from 308; eight new entries).
- Added practical lessons on multi-member LLC governance, partnership tax/K-1s, S-corporation elections and reasonable compensation, Florida annual-report compliance, foreign qualification, commercial insurance, owner payment classification, and dissolution/wind-down.
- New entries are each over 3,000 characters, include at least three official or specialist source URLs, and cross-link to relevant existing lessons.
- Regression tests now check the eight topic IDs, content depth, source/related-link integrity, and search aliases for distinct user intents.
- Florida annual-report dates and fees are deliberately described as items to verify on the live Sunbiz page rather than hard-coded as permanent facts.
- Content has been programmatically validated; legal/tax subject-matter review and live Discord retrieval checks remain separate steps.


## Wyoming LLC and trust expansion (2026-11-10)

Added five dedicated topics: `wyoming-llc-charging-order`, `wyoming-qualified-spendthrift-trust`, `wyoming-trust-llc-ownership`, `wyoming-llc-formation-florida-operations`, and `wyoming-asset-protection-structure-review`. These distinguish company/inside liability from member/outside liability, LLC charging-order rules from trust creditor rules, and revocable trusts from Wyoming qualified spendthrift trusts. Florida foreign-qualification and real-operations issues are explicitly included.

Legal caveats: educational only, not an individualized legal opinion. Current qualified-trustee eligibility, fraudulent-transfer law, bankruptcy law, choice-of-law, forum/jurisdiction, tax, title, and creditor facts require professional review. No claim is made that Wyoming law guarantees asset protection in another state or that a Wyoming entity eliminates Florida obligations.

Primary source set: Wyoming Statutes Titles 4 and 17 and 2025 session laws; Florida Statutes Chapter 605; IRS Form 1041 instructions and LLC classification guidance.


## 2026-11-10 — Wyoming retrieval and Discord delivery refinement

Added two intent-specific lessons: `wyoming-single-member-llc-creditor-protection` and `transferring-llc-membership-interest-to-trust`. The former separates a personal judgment against a sole member from a claim against the LLC; the latter provides the operational transfer sequence and explains economic assignment versus admission as a member. Added seven regression prompts. Discord embed descriptions now use the full 4,096-character capacity and longer answers are sent as continuation embeds in separate messages; metadata remains on the final page.


## 2026-11-12 focused expansion

- Added **Probate Basics** and **Durable Power of Attorney** as distinct, sourced lessons. The Florida orientation links to the current Florida Statutes; users are directed to verify the governing jurisdiction and obtain licensed counsel.
- Converted the cost-basis exercise into a structured, tax-year-aware tutorial covering wallet location, FIFO versus specific identification, broker instructions, fee dispositions, reconciliation, and the Rev. Proc. 2024-28 transition safe harbor.
- Rebuilt **Crypto Transfers Between Your Own Wallets** as a procedural guide that preserves lot lineage and separates network-fee treatment from principal movement.
- Expanded the multisig lesson into a recovery/governance drill with signer-loss, threshold-loss, and signer-replacement checks.
- Updated the Academy subject-guide generator so the two new estate topics appear in the existing LLC / Trust / Estate subject guide, and restored the Cooking & Practical Skills guide entry so all 30 category groups are represented.
- Updated the tutorial renderer to display structured verification criteria, worksheet fields, and structured practice-scenario prompts.

The 2026-11-12 batch is a focused content and presentation improvement, not a legal or tax professional review. Confirm statutes and IRS guidance again before real-world action.

## 2026-11-12 — Phase 5 crypto custody and account-recovery tutorials

- Preserved all **326 topic IDs**; no new topics were added because these subjects already existed.
- Converted nine high-risk lessons from overview-only or text-only guidance into distinct structured tutorials: seed phrase security, cold-wallet operations, crypto trust funding, digital estate-key continuity, exchange account security, account recovery, MFA selection, passkey setup, and custodial counterparty review.
- Tutorials now include seven or more procedural steps, a task-specific practice scenario, verification criteria, a worksheet, assessment questions, stop conditions, and next actions.
- Strengthened cross-topic navigation between seed recovery, wallet backup, cold storage, hardware verification, estate planning, probate, POA, trust fundamentals, exchange security, MFA, passkeys, and custody risk.
- Added direct primary references to IRS estate/tax materials, Florida's digital-assets fiduciary statute, NIST SP 800-63B-4, FIDO Alliance passkey guidance, XRPL cryptographic-key documentation, and SEC Investor.gov custody guidance where relevant.
- Structured tutorial count increased from **74 to 83**; 243 topics still have no structured tutorial. They retain their Learn overview and are not falsely presented as bespoke step-by-step walkthroughs.
- Knowledge base remains **326 topics** with **418 distinct source URLs** across 320 sourced entries.
- Regression suite: **158 passed**. Python compilation passed.
- Preflight confirms 326 topics, 74 curated resources, and 30/30 Academy subject guides. It still reports expected local-environment warnings because this packaging environment has no production `.env`, `discord.py`, or `sentence-transformers`; no live Discord connection was attempted.

This is an instructional-quality expansion, not an independent legal, tax, custody, or cybersecurity certification. Trust funding, estate authority, exchange terms, and tax treatment remain fact-, provider-, jurisdiction-, and tax-year-specific.


## Phase 6 update — 2026-11-12

- Preserved **326 topic IDs**; no new duplicate topics added.
- Structured tutorials: **85**.
- Distinct source URLs across topic entries: **428**.
- Focused additions: Form 1099-DA reconciliation, crypto retirement due diligence, beneficiary coordination, wire-fraud prevention, and crypto-specific incident response.
- Security corrections: unsupported hardware-wallet exploit claim removed; purchase-channel, firmware, PIN, backup, hot-wallet, and FDIC/SIPC language revised to avoid overclaiming.
- See `KNOWLEDGE_BASE_UPGRADE_LEDGER_PHASE6.md` and `SOURCE_REVIEW_REGISTER.md`.


## Phase 8 — complete structured-tutorial coverage (2026-11-12)

- Added a structured tutorial to every remaining topic: **224** new tutorials.
- Final coverage: **326/326 topics** have a tutorial; **0** topics remain overview-only.
- All 54 detailed categories have tutorial coverage.
- Each Phase 8 tutorial contains an objective, prerequisites, equipment/context, at least five ordered steps, a practice scenario, verification criteria, assessment questions, safety/stop conditions, next steps, and a worksheet. Topic-specific procedure text is derived from that topic's existing answer rather than copied from a generic external template.
- The 224 newly authored tutorials are explicitly labeled `draft_for_subject_matter_review`; this is structured coverage, not a claim that every new lesson has passed the full field-guide quality standard or independent professional review.
- Six internal bot implementation topics have no external source URLs and are explicitly marked `internal_documentation_only`; their behavior should be checked against the local code/tests.
- Source-bearing topics remain **320/326**, with **432** distinct URLs. Existing resource review states were not promoted.
- Regression suite: **169 passed**. Python compilation passed.
- Preflight validated 326 topics, 74 curated resources, and 30 Academy guides. It still reports expected packaging limitations: no production token/guild ID and missing `discord.py` and `sentence-transformers`. No live Discord login or command sync was attempted.

**Next quality pass:** review the 224 draft tutorials in subject-specific batches, verify each source against the claims it supports, replace any broad procedure with model/jurisdiction-specific instructions where necessary, and promote status only after review.


## Phase 9 quality-review checkpoint (2026-11-12)

- All 326 topics retain structured tutorials.
- 11 high-risk wallet/custody tutorials were rewritten with task-specific procedures: backup design, physical backup storage, digital-seed exposure response, firmware updates, PIN handling, address verification, blind signing, wallet-drainer response, dust/address poisoning, multisig governance, and crypto inheritance.
- Two existing lessons were updated against current primary agency material: Form 1099-DA (2026 IRS instructions) and FDIC deposit-insurance boundaries.
- Review labels: 13 tutorials are **substantive but incomplete**; 212 Phase 8 tutorials remain **draft for subject-matter review**; 101 earlier tutorials have no Phase 9 promotion. No tutorial is labeled field-guide quality.
- The 11 rewritten wallet tutorials still require model-specific manufacturer/source verification before promotion. The IRS and FDIC updates have primary-source verification recorded.
- Phase 9 is a first quality-review tranche, not a declaration that all 326 topics are professionally or independently reviewed.
