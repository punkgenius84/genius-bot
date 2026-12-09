# Genius Bot Chapter Spec — "Grid-Down Standard"

You are rewriting topics for **Genius Bot**, a Discord learning bot for Wayne's community (Wayne's World After Dark). Members are adults with mixed skill levels — from total beginners to tradespeople and IT pros. Every chapter must reach the quality of the benchmark PDF:

Grid-Down Communications Field Guide (37 pages)

Use the Grid-Down Communications Field Guide (supplied by the server owner) as the quality benchmark.

## What makes the benchmark good (copy these habits)
- **Leveled paths up front.** "Just need it working this week? Do X. Want a real setup? Read parts 2–6. Going deep? Part 7."
- **Real numbers in tables.** Ranges, specs, dimensions, limits, fees, temperatures, pressures, times, thresholds, costs — whatever the subject's numbers are. Not "it depends."
- **Reality checks.** What people actually get vs. what the box/marketing/forum says.
- **Rules of thumb** a person remembers ("height × good antenna × low-loss coax beats watts").
- **Procedures** with ordered steps, what you should see when it worked, and when to stop.
- **Gear / tools / cost tiers** (Level 0 free → Level 1 budget → Level 2 solid → Level 3 serious), with Nov-2026 price ranges marked "approx., verify before buying."
- **Troubleshooting tables:** symptom → likely cause → fix.
- **Common mistakes** list.
- **Fill-in worksheets** people can copy.
- **Drills** and a self-test **with answers**.
- **Warnings only where they matter**, stated once, plainly. Legal limits stated as facts with the rule cited.

## Voice
- Direct, plain English, second person, imperative. Short paragraphs. Write like a sharp friend who knows the trade, not a compliance department.
- **No hedge-stacking.** Do not repeat "may," "varies," "consult a professional," "this is not advice" in every paragraph. One clear scope/limits line where it truly applies (legal, tax, medical, life-safety), and a real escalation point ("call an attorney when X" — specific trigger), is enough.
- Separate fact from estimate: estimates get a range and a date ("~$40–70, Nov 2026"). Never invent numbers, laws, product specs, or source support. If you can't verify a figure, leave it out or give a clearly labeled rule of thumb.
- Do NOT write "As an AI", do not mention Claude, do not address Wayne by name inside chapters.

## Research is required
Use WebSearch/WebFetch to verify every current fact: laws/regs/thresholds/tax figures (as of Nov 2026), product names/prices/specs, protocol parameters (e.g., XRPL reserves, fees), official procedures (USDA/NCHFP canning times, CDC/FDA temps, FCC rules, IRS forms, NIST/CISA/OWASP guidance). Prefer primary sources (agencies, statutes, standards bodies, official docs, manufacturer docs). Put the URLs you actually relied on into `sources`. Existing topic content in `genius_data.json` is a starting point only — it is often thin and over-hedged; fix errors you find.

## Content safety rules (hard)
- Defensive security / pentesting: authorized testing only, defensive framing, no working exploit code, no malware, no instructions for attacking systems you don't own. Tool usage at the level of official docs (e.g., `nmap` basic scans against your own lab) is fine.
- Food preservation / canning / curing / temps: only USDA / NCHFP / FSIS-tested processes and numbers; never invent processing times; say "no tested process exists" where true.
- Foraging / mushrooms: no "eat this" shortcuts; identification rules, lookalikes, poison control (1-800-222-1222 in U.S.).
- First aid / medical: stay at layperson first-aid level; when to call 911.
- Crypto: never instruct users to type a seed phrase into any computer, website, chat, or AI. Never request secrets in worksheets — worksheets record non-secret metadata only.
- Weapons, drugs, evading law enforcement, tax evasion: out of scope.

## Discord rendering constraints (hard — the validator checks these)
- `answer` is Markdown. The bot splits it into ~3000-char pages at blank lines, and converts Markdown pipe tables into labeled blocks. So:
  - Every block between blank lines (a paragraph, list, or table) must be **≤ 2,500 characters**.
  - Tables: ≤ 5 columns, short cells, header row + `|---|` separator row. Up to ~12 rows; split bigger tables.
  - Use `#` for the chapter title (once) and `##` for numbered parts, `###` for sub-parts. The bot builds a "jump to section" menu from `##` headings, so give them short clear names (≤ 60 chars), e.g. `## 4. Real-world numbers`.
  - No HTML, no images, no footnote syntax, no code blocks longer than 25 lines.
- Tutorial step `detail` ≤ 900 characters each. Every list item elsewhere in `tutorial` ≤ 350 characters.

## Chapter architecture (adapt; skip parts that don't fit the subject, never pad)
```
# <Title>
> **Fast path:** 3–6 bullets for someone who needs the result today.
> **Who this is for / levels:** beginner → intermediate → advanced path through the parts.

## 1. The big picture         — what it is, what problem it solves, what it does NOT solve
## 2. How it actually works   — mechanism, key terms (a terms table helps)
## 3. Real-world numbers      — cheat-sheet table(s) + reality check
## 4. Choosing your path      — decision table / options compared / when NOT to do this
## 5. Step-by-step            — the procedure(s): numbered, expected result, stop conditions
## 6. Worked example          — realistic scenario with the arithmetic/decisions shown
## 7. Gear, tools & costs     — Level 0/1/2/3 tiers, required vs optional, recurring costs
## 8. Safety, legal & limits  — real hazards, rules with citations, escalation triggers
## 9. Troubleshooting         — symptom → cause → fix table
## 10. Common mistakes
## 11. Worksheet              — fill-in fields (copyable)
## 12. Drills & self-test     — drills + 5–8 questions, then answers
## 13. Sources & review       — reviewed date, what would change this chapter
```
Depth target: enough to actually do the thing and understand why. Typical answers land **12,000–30,000 characters**; a genuinely narrow topic can be 7,000–12,000. Never pad. Never repeat the same paragraph in `answer` and `tutorial` — the answer *teaches*, the tutorial *walks the learner through one hands-on task*.

### Merged duplicates
Some topics absorb duplicates (listed in your assignment as `absorbs`). Read those old topics too; cover everything they covered, and add their search phrases to `keywords`.

## Output format — one JSON file per topic
Write one JSON file per topic and merge it into genius_data.json (keep `images`, `merged_topics`, and `downloads`).
```json
{
  "id": "<topic_id>",
  "title": "Clear title (≤ 120 chars)",
  "summary": "2–4 sentence plain-English summary (≤ 600 chars) — used in search results",
  "keywords": ["15–30 phrases people actually type, incl. questions and slang"],
  "answer": "# ... full Markdown chapter ...",
  "tutorial": {
    "objective": "one sentence",
    "level": "Beginner | Beginner to intermediate | ...",
    "duration": "e.g. 45–90 minutes",
    "prerequisites": ["..."],
    "equipment": ["..."],
    "steps": [{"title": "short", "detail": "≤900 chars, what to do + what you should see"}],
    "practice_scenario": {"prompt": "...", "expected_output": "..."},
    "verification": ["how you know it worked", "..."],
    "assessment": ["question 1", "..."],
    "answer_key": ["answer 1", "..."],
    "safety_stop": "when to stop / escalate",
    "next_steps": ["..."],
    "worksheet": {"fields": ["Field label: ____", "..."]},
    "references": ["https://..."]
  },
  "sources": ["https://... (6+ for substantial topics; primary first)"],
  "related": ["other canonical topic ids from the provided list only"],
  "time_sensitive": true,
  "review_triggers": ["what change would require an update"]
}
```
Tutorial: 8–12 steps; ≥ 5 verification items; assessment and answer_key the same length (5–8); worksheet ≥ 8 fields; ≥ 4 references.

## Validate before you finish
Run `python -m pytest test_field_guide_chapters.py` after merging; it enforces these limits.
