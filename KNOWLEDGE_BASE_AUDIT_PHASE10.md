# Phase 10 — Field-Guide Quality Audit and First Rewrite Tranche

**Updated:** 2026-11-12  
**Working base:** Phase 9 archive  
**Benchmark:** User-provided *Grid-Down Communications Field Guide — Complete Edition (2026)*

## Scope and honesty statement

This phase begins the transition from tutorial-count completion to substantive, usable reference chapters. All **326 topic IDs** are retained. A structural inventory was generated for every topic and is stored in `PHASE10_TOPIC_AUDIT_MATRIX.csv`.

The matrix records observable signals such as chapter length, tutorial steps, worksheets, practice, sources, and review metadata. It is a triage aid only: keyword/field presence is not proof of factual accuracy, completeness, or field-guide quality. **No topic is certified as `field_guide_quality` in this phase.**

## Current review-status snapshot

- Total topics: **326**
- Phase 10 rewritten chapters pending further subject/source review: **5**
- Existing topics marked `draft_for_subject_matter_review`: **212**
- Existing topics marked `substantive_but_incomplete`: **13**
- Topics with no recorded tutorial review status: **96**
- Other statuses: **{}**

The 5 rewritten chapters are deliberately labeled `phase10_rewritten_pending_review`, not certified complete. They received substantial instructional rewrites, but a separate claim-level source review and final subject-matter check remain necessary.

## First rewrite tranche

- `hurricane-flood-preparedness` — hurricane/flood risk, local evacuation decision-making, storm timeline, communications, worksheets, drills.
- `72-hour-emergency-kit` — supply calculations, home vs go-bag layers, medical continuity, equipment, inventory and drill.
- `home-emergency-plan-family` — accountability, contacts, meeting points, roles, accessibility, privacy, worksheets and no-phone drill.
- `ham-radio-getting-started` — US licensing path, legal limits, station setup, safe operation, local-source verification and training path.
- `portable-generator-safe-operation` — CO safety, 20-foot placement, load planning, transfer-switch boundary, fueling, wet-weather and emergency response.

Each chapter now includes a standalone instructional body, task-specific tutorial, prerequisites, ordered steps, a practice scenario, assessment criteria, stop conditions, primary references, and a review date. Local, legal, and manufacturer-specific details remain subject to current verification.

## Benchmark applied

The supplied communications field guide is used as a structural and instructional benchmark: practical progression, layered options, operational procedures, examples, worksheets, training/drills, safety, and further study. Its radio-specific technical values are not copied into unrelated subjects. Each domain must use its own authoritative sources and acceptance criteria.

## Next audit stages

1. Manually review all 326 chapters by domain, not by word count.
2. Prioritize life-safety and high-consequence subjects: medical/first aid, food preservation, generator/electrical, crypto custody, tax/legal, cybersecurity, and bot operations.
3. Validate each substantive claim against primary sources and identify claims requiring licensed professional or subject-matter review.
4. Expand only to the depth each task warrants; merge/retire duplicates rather than padding.
5. Add topic-specific tests for required procedures, worksheets, source metadata, and safety boundaries while preserving the current Discord interaction model.

## Verification boundaries

This phase modifies knowledge content and adds an audit matrix, tests, and ledger. It does not prove live Discord operation. The packaging environment does not include the production Discord token/guild ID or optional runtime dependencies. No live Discord test is claimed.
