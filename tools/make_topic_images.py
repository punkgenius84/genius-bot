"""Generate topic images for Genius Bot.

  python tools/make_topic_images.py cards [key ...]      quick-reference cards (all topics if no keys)
  python tools/make_topic_images.py diagrams [key ...]   custom diagrams from tools/diagram_specs.json
  python tools/make_topic_images.py wire                 point each topic's first image at its diagram/card

Cards are built from each chapter's own key-numbers table and fast-path bullets, so they never say
anything the chapter doesn't. Needs Pillow (requirements-dev.txt). The bot itself only ships the PNGs.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import imagekit as ik  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "genius_data.json"
CARDS = ROOT / "assets" / "images" / "cards"
DIAGRAMS = ROOT / "assets" / "images" / "diagrams"
SPECS = Path(__file__).resolve().parent / "diagram_specs.json"
REVIEWED = "Dec 2026"
BEST = re.compile(r"(?i)real-world numbers|numbers|cheat|at a glance|status")
PREFERRED = re.compile(r"(?i)number|cheat|at a glance|quick|reference|spec|cost|limit|threshold|deadline|fee|compare|options|choos")


def load():
    return json.loads(DATA.read_text(encoding="utf-8"))


def tables_with_headings(answer: str):
    """[(heading, header_cells, rows)] for every pipe table, in order."""
    out, heading = [], ""
    lines = answer.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("## ") or line.startswith("### "):
            heading = line.lstrip("#").strip()
        if line.strip().startswith("|") and i + 1 < len(lines) and re.match(r"^\s*\|[\s:|-]+\|\s*$", lines[i + 1]):
            header = [ik.clean_md(c) for c in line.strip().strip("|").split("|")]
            rows = []
            j = i + 2
            while j < len(lines) and lines[j].strip().startswith("|"):
                rows.append([ik.clean_md(c) for c in lines[j].strip().strip("|").split("|")])
                j += 1
            out.append((heading, header, rows))
            i = j
            continue
        i += 1
    return out


def pick_table(answer: str):
    candidates = [t for t in tables_with_headings(answer) if 2 <= len(t[1]) <= 5 and len(t[2]) >= 3]
    if not candidates:
        candidates = [t for t in tables_with_headings(answer) if 2 <= len(t[1]) <= 5 and t[2]]
    if not candidates:
        return None, ""

    def score(t):
        heading, header, rows = t
        digits = sum(bool(re.search(r"\d", c)) for r in rows for c in r)
        best_heading = 3 if BEST.search(heading) else (2 if PREFERRED.search(heading) else 0)
        return best_heading + (1 if PREFERRED.search(" ".join(header)) else 0) + min(digits, 12) / 6

    best = max(candidates, key=score)
    heading = re.sub(r"^\d+(\.\d+)*\.?\s*", "", best[0]).strip() or "Key numbers"
    rows = [r + [""] * (len(best[1]) - len(r)) for r in best[2]]
    return (best[1], [r[: len(best[1])] for r in rows]), heading


def fast_path_bullets(answer: str) -> list[str]:
    bullets = []
    in_fast = False
    for line in answer.splitlines():
        if line.startswith(">") and "fast path" in line.lower():
            in_fast = True
            # Drop the whole "**Fast path (...):**" label, including any parenthetical and closing **.
            rest = re.sub(r"(?i)^>\s*\*{0,2}\s*fast path\b(\s*\([^)]*\)?)?[^*:]*:?\s*\*{0,2}:?\s*", "", line).strip()
            rest = rest.lstrip("*: ").strip()
            if rest and len(rest) > 12:
                bullets.append(rest.lstrip("- ").strip())
            continue
        if in_fast:
            if line.startswith(">"):
                text = line.lstrip("> ").strip()
                if text.lower().startswith("**who this is for") or text.lower().startswith("who this is for"):
                    break
                if text.startswith("- ") or text.startswith("* "):
                    bullets.append(text[2:].strip())
            else:
                break
    return [b for b in bullets if b][:4]


def summary_line(entry: dict) -> str:
    text = ik.clean_md(entry.get("summary", ""))
    sentences = re.split(r"(?<=[.!?])\s+", text)
    out = ""
    for s in sentences:
        if len(out) + len(s) > 260:
            break
        out = f"{out} {s}".strip()
    if not out:  # one long sentence: cut at a word boundary
        out = text[:250].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return out


def make_card(key: str, entry: dict) -> Path:
    table, heading = pick_table(entry.get("answer", ""))
    path = CARDS / f"{key}.png"
    ik.card(path, title=ik.clean_md(entry.get("title", key)), summary=summary_line(entry),
            category=entry.get("category", ""), table=table, table_title=heading,
            bullets=fast_path_bullets(entry.get("answer", "")),
            footer=f"Wayne's World After Dark  •  Genius field guide quick reference  •  Reviewed {REVIEWED}  •  /genius {ik.clean_md(entry.get('title', key))}")
    return path


def make_diagram(key: str, entry: dict, spec: dict) -> Path:
    path = DIAGRAMS / f"{key}.png"
    ik.diagram(path, spec, category=entry.get("category", ""),
               footer=f"Wayne's World After Dark  •  Original instructional diagram  •  Reviewed {REVIEWED}")
    return path


def canonical(data):
    return {k: e for k, e in data.items() if "redirect_to" not in e}


def wire(data):
    """First image = custom diagram if present, else the card. Keeps any other curated images after it."""
    specs = json.loads(SPECS.read_text(encoding="utf-8")) if SPECS.exists() else {}
    for key, entry in canonical(data).items():
        images = [im for im in entry.get("images", []) or []
                  if not str(im.get("attachment", "")).startswith(("assets/images/cards/", "assets/images/diagrams/"))]
        generated = []
        if key in specs and (DIAGRAMS / f"{key}.png").exists():
            spec = specs[key]
            generated.append({
                "attachment": f"assets/images/diagrams/{key}.png",
                "alt": spec.get("alt") or f"Diagram: {spec['title']}",
                "caption": spec.get("caption") or f"{spec['title']}: original diagram summarizing this guide.",
                "credit": "Original instructional diagram created for Wayne's World After Dark",
                "license": "Original artwork; project use",
                "source": "Original instructional diagram created for Wayne's World After Dark",
            })
        if (CARDS / f"{key}.png").exists():
            title = ik.clean_md(entry.get("title", key))
            generated.append({
                "attachment": f"assets/images/cards/{key}.png",
                "alt": f"Quick-reference card for {title}: the guide's key numbers table and fast-path steps.",
                "caption": f"{title}: quick reference built from this guide's own tables. Verify prices and rules before acting.",
                "credit": "Original quick-reference card created for Wayne's World After Dark",
                "license": "Original artwork; project use",
                "source": "Original quick-reference card created for Wayne's World After Dark",
            })
        # Existing hand-made local diagrams stay first if no new custom diagram replaces them.
        local_old = [im for im in images if im.get("attachment") and key not in specs]
        remote = [im for im in images if not im.get("attachment")]
        replaced_local = [im for im in images if im.get("attachment") and key in specs]
        ordered = local_old + generated + remote
        if replaced_local:
            ordered = generated + remote
        entry["images"] = ordered[:8]
    return data


def main(argv):
    if not argv:
        print(__doc__)
        return 1
    cmd, keys = argv[0], argv[1:]
    data = load()
    topics = canonical(data)
    if cmd == "cards":
        for key in keys or sorted(topics):
            make_card(key, topics[key])
        print(f"cards: {len(keys or topics)}")
    elif cmd == "diagrams":
        specs = json.loads(SPECS.read_text(encoding="utf-8"))
        for key in keys or sorted(specs):
            make_diagram(key, topics[key], specs[key])
        print(f"diagrams: {len(keys or specs)}")
    elif cmd == "wire":
        raw = DATA.read_text(encoding="utf-8")
        data = wire(data)
        DATA.write_text(json.dumps(data, ensure_ascii=False, indent=2) + ("\n" if raw.endswith("\n") else ""), encoding="utf-8")
        print("wired")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
