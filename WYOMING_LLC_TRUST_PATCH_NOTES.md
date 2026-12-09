# Wyoming LLC & Trust Knowledge Expansion — 316-topic base

## Compatibility
This patch is designed for the `Waynes_World_After_Dark_business_knowledge_expansion_316_topics.zip` release. Apply it after that expansion. It is not based on the later LLC retrieval precision patch and does not replace `bot.py`, `.env`, runtime configuration, curated resources, or the user's existing hardening files.

## Contents
- `genius_data.json`: five Wyoming/Florida asset-planning lessons; total 321 topics.
- `academy_guides.json`: LLC Academy pathway expanded with the five lesson links and explanatory module.
- `search_regression_cases.json`: nine targeted Wyoming LLC/trust/Florida prompts.
- `test_genius_search.py`: release count assertion updated from 316 to 321.
- `README.md`, `KNOWLEDGE_BASE_AUDIT.md`, `CHANGELOG.md`: counts and audit notes updated.

## Legal scope
The lessons distinguish Wyoming's LLC charging-order statute from Wyoming's Qualified Spendthrift Trust Act, and both from an ordinary revocable trust. They explain trust-owned LLC membership interests, the LLC's ownership of underlying assets, trustee/member/manager authority, transfer/admission mechanics, federal tax classification, fraudulent-transfer and bankruptcy concerns, and Florida foreign qualification for a Florida-based owner/operator.

This is educational knowledge content, not individualized legal advice. Wyoming law does not guarantee that every out-of-state court will apply it, does not protect LLC assets from claims against the LLC, and does not erase personal torts, guarantees, fraudulent transfers, tax, or Florida compliance obligations.

## Validation
- JSON parsing: validated.
- Topic count: 321 (316 + 5).
- New topic source fields and related-key references: validated.
- Academy topic links: validated against the new keys.
- Regression suite and existing compatible tests: 139 passed; 3 runtime-hardening/environment tests were excluded because this knowledge-only patch intentionally does not replace `.gitignore` or dependency files.


## Follow-up retrieval and delivery refinement (2026-11-10)

This follow-up builds on the 321-topic Wyoming release and produces a 323-topic knowledge base. It adds two focused lessons: `wyoming-single-member-llc-creditor-protection` and `transferring-llc-membership-interest-to-trust`. It also tightens overlapping keywords on the broader charging-order and trust-ownership entries.

The bot now uses the full Discord embed description capacity and sends genuinely longer answers as continuation embeds in separate messages. This prevents the 3,500-character artificial cutoff that removed the final steps of some checklists. The patch also moves pytest to development requirements and ignores the local unanswered-question log.

Install these files over the existing project after backing up the listed files. Keep `.env` untouched. This patch includes `bot.py`, knowledge/guide/search files, tests, docs, `.gitignore`, and dependency manifests; it does not include the bot token or local runtime state.
