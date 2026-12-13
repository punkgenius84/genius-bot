"""Overflow-proof image renderer for Genius Bot topic images.

Every string is measured and wrapped to the width of the box it goes in *before* anything is drawn,
and every draw call checks the text stays inside its box (OverflowError otherwise). Layouts grow
their height to fit the content instead of letting text spill.

Two kinds of images:
  * card(...)    — quick-reference card: title, summary, a key-numbers table, fast-path bullets
  * diagram(...) — custom diagrams from a small spec: flow (steps with arrows), columns (titled boxes
                   with bullets), tiers (Level 0-3), compare (side-by-side options)

Run only on a build machine (needs Pillow). The bot just ships the PNGs.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional

from PIL import Image, ImageDraw, ImageFont

FONT_DIRS = [Path("/usr/share/fonts/opentype/inter"), Path("/usr/share/fonts/truetype/dejavu"),
             Path("C:/Windows/Fonts")]
FONT_FILES = {
    "regular": ["Inter-Regular.otf", "DejaVuSans.ttf", "arial.ttf"],
    "medium": ["Inter-Medium.otf", "DejaVuSans.ttf", "arial.ttf"],
    "semibold": ["Inter-SemiBold.otf", "DejaVuSans-Bold.ttf", "arialbd.ttf"],
    "bold": ["Inter-Bold.otf", "DejaVuSans-Bold.ttf", "arialbd.ttf"],
    "black": ["Inter-ExtraBold.otf", "DejaVuSans-Bold.ttf", "arialbd.ttf"],
}
_font_cache: dict = {}


def font(weight: str, size: int) -> ImageFont.FreeTypeFont:
    key = (weight, size)
    if key not in _font_cache:
        for name in FONT_FILES[weight]:
            for folder in FONT_DIRS:
                path = folder / name
                if path.is_file():
                    _font_cache[key] = ImageFont.truetype(str(path), size)
                    break
            if key in _font_cache:
                break
        else:
            raise FileNotFoundError(f"no font for {weight}")
    return _font_cache[key]


# Calm, high-contrast palette; one accent per subject group.
BG = (246, 247, 249)
INK = (22, 33, 52)
MUTED = (88, 99, 118)
RULE = (214, 219, 227)
WHITE = (255, 255, 255)
ACCENTS = {
    "computer security": (37, 99, 235),
    "defensive security": (30, 64, 175),
    "crypto security": (194, 65, 12),
    "xrp": (2, 132, 199),
    "crypto tax": (124, 58, 237),
    "crypto finance": (147, 51, 234),
    "banking & finance": (5, 150, 105),
    "llc, trust & estate": (15, 118, 110),
    "food, foraging & harvest": (101, 163, 13),
    "outdoor skills": (21, 128, 61),
    "practical mechanics": (180, 83, 9),
    "preparedness": (185, 28, 28),
    "amateur radio": (190, 24, 93),
    "tech & troubleshooting": (71, 85, 105),
    "bot": (51, 65, 85),
}
WARN = (185, 28, 28)
GOOD = (21, 128, 61)


def accent_for(category: str) -> tuple:
    group = (category or "").split("/")[0].strip().casefold()
    return ACCENTS.get(group, (51, 65, 85))


def tint(color, amount=0.9):
    return tuple(int(c + (255 - c) * amount) for c in color)


def clean_md(text: str) -> str:
    text = str(text or "")
    text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
    text = re.sub(r"`([^`]*)`", r"\1", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"\1", text)
    text = re.sub(r"(?<!\w)\*([^*]+)\*(?!\w)", r"\1", text)
    text = re.sub(r"<[^>]+>", "", text)
    text = text.replace("\u00a0", " ")
    return " ".join(text.split())


def wrap(text: str, fnt, width: int) -> list[str]:
    """Greedy word wrap; words longer than the width are hard-broken."""
    lines: list[str] = []
    for paragraph in str(text).split("\n"):
        words = paragraph.split()
        if not words:
            lines.append("")
            continue
        line = ""
        for word in words:
            while fnt.getlength(word) > width:  # hard-break very long tokens
                cut = len(word)
                while cut > 1 and fnt.getlength(word[:cut] + "-") > width:
                    cut -= 1
                if line:
                    lines.append(line)
                    line = ""
                lines.append(word[:cut] + "-")
                word = word[cut:]
            candidate = f"{line} {word}".strip()
            if fnt.getlength(candidate) <= width:
                line = candidate
            else:
                lines.append(line)
                line = word
        if line:
            lines.append(line)
    return lines


def line_height(fnt) -> int:
    ascent, descent = fnt.getmetrics()
    return int((ascent + descent) * 1.22)


def text_block_height(lines: list[str], fnt) -> int:
    return len(lines) * line_height(fnt)


@dataclass
class Box:
    x: int
    y: int
    w: int
    h: int

    @property
    def right(self):
        return self.x + self.w

    @property
    def bottom(self):
        return self.y + self.h


class Canvas:
    def __init__(self, width: int, height: int):
        self.img = Image.new("RGB", (width, height), BG)
        self.d = ImageDraw.Draw(self.img)
        self.width, self.height = width, height

    def text_lines(self, lines: list[str], fnt, x: int, y: int, fill, bounds: Box) -> int:
        lh = line_height(fnt)
        for line in lines:
            if line:
                left, top, right, bottom = self.d.textbbox((x, y), line, font=fnt)
                if left < bounds.x - 1 or right > bounds.right + 1 or top < bounds.y - 1 or bottom > bounds.bottom + 1:
                    raise OverflowError(f"text {line!r} leaves its box {bounds}")
                self.d.text((x, y), line, font=fnt, fill=fill)
            y += lh
        return y

    def rbox(self, box: Box, fill, outline=None, width=2, radius=18):
        self.d.rounded_rectangle([box.x, box.y, box.right, box.bottom], radius=radius, fill=fill,
                                 outline=outline, width=width)

    def arrow(self, x1, y, x2, color, thickness=6):
        self.d.line([(x1, y), (x2 - 14, y)], fill=color, width=thickness)
        self.d.polygon([(x2, y), (x2 - 18, y - 12), (x2 - 18, y + 12)], fill=color)

    def down_arrow(self, x, y1, y2, color, thickness=6):
        self.d.line([(x, y1), (x, y2 - 14)], fill=color, width=thickness)
        self.d.polygon([(x, y2), (x - 12, y2 - 18), (x + 12, y2 - 18)], fill=color)

    def save(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        # Flat-color text graphics survive a 256-color palette with no visible loss at ~1/3 the size.
        self.img.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(
            path, "PNG", optimize=True)


W = 1600
PAD = 64


def _header(title: str, subtitle: str, category: str, accent) -> tuple[list, list, int]:
    """Measure the header; returns (title_lines, subtitle_lines, height)."""
    tf = font("black", 50)
    sf = font("regular", 26)
    tl = wrap(title, tf, W - 2 * PAD)[:3]
    sl = wrap(subtitle, sf, W - 2 * PAD) if subtitle else []
    if len(sl) > 3:
        sl = sl[:3]
        sl[-1] = _ellipsize(sl[-1], sf, W - 2 * PAD)
    h = 34 + 30 + 14 + text_block_height(tl, tf) + (10 + text_block_height(sl, sf) if sl else 0) + 26
    return tl, sl, h


def _ellipsize(line: str, fnt, width: int) -> str:
    while line and fnt.getlength(line + "…") > width:
        line = line.rsplit(" ", 1)[0] if " " in line else line[:-1]
    return line + "…"


def _draw_header(c: Canvas, tl, sl, category: str, accent, height: int):
    c.d.rectangle([0, 0, W, 10], fill=accent)
    chip_f = font("bold", 20)
    label = (category or "Genius field guide").split("/")[0].strip().upper()
    lw = int(chip_f.getlength(label)) + 28
    chip = Box(PAD, 34, lw, 34)
    c.rbox(chip, fill=tint(accent, 0.85), radius=17)
    c.text_lines([label], chip_f, PAD + 14, 39, accent, chip)
    y = 34 + 34 + 14
    tf = font("black", 50)
    area = Box(PAD, y - 4, W - 2 * PAD, height)
    y = c.text_lines(tl, tf, PAD, y, INK, area)
    if sl:
        y = c.text_lines(sl, font("regular", 26), PAD, y + 10, MUTED, area)
    return y


def _footer_height():
    return 70


def _draw_footer(c: Canvas, text: str):
    f = font("medium", 20)
    y = c.height - 52
    c.d.line([(PAD, y - 16), (W - PAD, y - 16)], fill=RULE, width=2)
    line = _ellipsize(text, f, W - 2 * PAD) if f.getlength(text) > W - 2 * PAD else text
    c.text_lines([line], f, PAD, y, MUTED, Box(PAD, y - 4, W - 2 * PAD, 40))


# ---------------------------------------------------------------------------
# Quick-reference card
# ---------------------------------------------------------------------------

def _layout_table(header: list[str], rows: list[list[str]], width: int, max_height: int):
    """Column widths from content, wrapped cells, rows dropped from the bottom if too tall."""
    hf, cf = font("bold", 23), font("regular", 23)
    cols = len(header)
    pad_x, pad_y = 18, 12
    # Natural width per column = longest word (min) and full text (pref)
    mins, prefs = [], []
    for i in range(cols):
        cells = [header[i]] + [r[i] if i < len(r) else "" for r in rows]
        words = [w for cell in cells for w in str(cell).split()] or [""]
        mins.append(max(max(cf.getlength(w) for w in words), hf.getlength(max(header[i].split() or [""], key=len))) + 2 * pad_x + 4)  # +4: rounding slack
        prefs.append(max(max(cf.getlength(c) for c in cells[1:] or [""]), hf.getlength(header[i])) + 2 * pad_x)
    total_pref = sum(prefs)
    if total_pref <= width:
        widths = [p * width / total_pref for p in prefs]
    else:
        widths = list(mins)
        spare = width - sum(widths)
        if spare < 0:  # even the minimums don't fit: shrink proportionally (wrap hard-breaks words)
            widths = [m * width / sum(mins) for m in mins]
        else:
            extra = [max(0.0, p - m) for p, m in zip(prefs, mins)]
            total_extra = sum(extra) or 1
            widths = [m + spare * e / total_extra for m, e in zip(mins, extra)]
    widths = [int(w) for w in widths]
    widths[-1] = width - sum(widths[:-1])

    def wrap_row(cells, fnt):
        wrapped = [wrap(str(cells[i]) if i < len(cells) else "", fnt, widths[i] - 2 * pad_x) for i in range(cols)]
        height = max(text_block_height(w, fnt) for w in wrapped) + 2 * pad_y
        return wrapped, height

    head = wrap_row(header, hf)
    body, used, dropped = [], head[1], 0
    for i, r in enumerate(rows):
        wrapped, h = wrap_row(r, cf)
        if used + h > max_height:
            dropped = len(rows) - i
            break
        body.append((wrapped, h))
        used += h
    return widths, head, body, dropped, used, (hf, cf, pad_x, pad_y)


def card(path: Path, *, title: str, summary: str, category: str, table: Optional[tuple[list, list]],
         bullets: list[str], footer: str, table_title: str = "Key numbers"):
    accent = accent_for(category)
    tl, sl, header_h = _header(title, summary, category, accent)
    inner = W - 2 * PAD
    sections_h = 0
    table_layout = None
    if table:
        hdr, rows = table
        table_layout = _layout_table(hdr, rows, inner, max_height=760)
        sections_h += 48 + table_layout[4] + (40 if table_layout[3] else 0) + 30
    bf = font("medium", 25)
    bullet_lines = []
    for b in bullets[:4]:
        lines = wrap(clean_md(b), bf, inner - 2 * 24 - 34)
        if len(lines) > 3:
            lines = lines[:3]
            lines[-1] = _ellipsize(lines[-1], bf, inner - 2 * 24 - 34)
        bullet_lines.append(lines)
    if bullet_lines:
        sections_h += 48 + sum(text_block_height(l, bf) + 12 for l in bullet_lines) + 40
    height = header_h + sections_h + _footer_height() + 20
    height = max(height, 640)
    c = Canvas(W, height)
    y = _draw_header(c, tl, sl, category, accent, header_h) + 26
    sec_f = font("bold", 26)

    if table_layout:
        widths, (hw, hh), body, dropped, used, (hf, cf, pad_x, pad_y) = table_layout
        c.text_lines([table_title.upper()], sec_f, PAD, y, accent, Box(PAD, y - 2, inner, 40))
        y += 48
        top = y
        c.rbox(Box(PAD, top, inner, used), fill=WHITE, outline=RULE, radius=14)
        c.d.rounded_rectangle([PAD, top, PAD + inner, top + hh], radius=14, fill=tint(accent, 0.86))
        c.d.rectangle([PAD, top + hh - 14, PAD + inner, top + hh], fill=tint(accent, 0.86))
        x = PAD
        for i, lines in enumerate(hw):
            cell = Box(x, top, widths[i], hh)
            c.text_lines(lines, hf, x + pad_x, top + pad_y, INK, cell)
            x += widths[i]
        y = top + hh
        for r, (wrapped, h) in enumerate(body):
            if r % 2 == 1:
                c.d.rectangle([PAD + 2, y, PAD + inner - 2, y + h], fill=(248, 249, 251))
            c.d.line([(PAD + 2, y), (PAD + inner - 2, y)], fill=RULE, width=1)
            x = PAD
            for i, lines in enumerate(wrapped):
                cell = Box(x, y, widths[i], h)
                c.text_lines(lines, font("semibold", 23) if i == 0 else cf, x + pad_x, y + pad_y, INK, cell)
                x += widths[i]
            y += h
        if dropped:
            note = f"+ {dropped} more row{'s' if dropped != 1 else ''} in the full guide"
            c.text_lines([note], font("medium", 21), PAD + 4, y + 10, MUTED, Box(PAD, y + 6, inner, 34))
            y += 40
        y += 30

    if bullet_lines:
        c.text_lines(["FAST PATH"], sec_f, PAD, y, accent, Box(PAD, y - 2, inner, 40))
        y += 48
        box_h = sum(text_block_height(l, bf) + 12 for l in bullet_lines) + 28
        c.rbox(Box(PAD, y, inner, box_h), fill=tint(accent, 0.93), outline=tint(accent, 0.6), radius=14)
        yy = y + 18
        for lines in bullet_lines:
            c.d.ellipse([PAD + 24, yy + 11, PAD + 36, yy + 23], fill=accent)
            yy = c.text_lines(lines, bf, PAD + 24 + 34, yy, INK, Box(PAD + 24 + 30, y, inner - 60, box_h)) + 12
        y += box_h
    _draw_footer(c, footer)
    c.save(path)
    return path


# ---------------------------------------------------------------------------
# Custom diagrams
# ---------------------------------------------------------------------------

def _measure_boxes(items: list[dict], box_w: int, title_f, body_f, pad=22):
    """For each item {title, lines|text, tone}: wrapped title and body lines plus the height needed."""
    measured = []
    for it in items:
        tl = wrap(clean_md(it.get("title", "")), title_f, box_w - 2 * pad)
        body = it.get("lines")
        if body is None:
            body = [it["text"]] if it.get("text") else []
        bullet = len(body) > 1
        indent = int(body_f.getlength("• ")) if bullet else 0
        bl = [(wrap(clean_md(b), body_f, box_w - 2 * pad - indent), bullet) for b in body]
        h = pad + text_block_height(tl, title_f) + (10 if bl else 0) + sum(text_block_height(x, body_f) + 6 for x, _ in bl) + pad
        measured.append((tl, bl, h))
    return measured


TONES = {"bad": WARN, "good": GOOD}


def _draw_box(c: Canvas, box: Box, tl, bl, title_f, body_f, color, pad=22):
    c.rbox(box, fill=tint(color, 0.92), outline=color, width=3)
    y = c.text_lines(tl, title_f, box.x + pad, box.y + pad, color, box)
    y += 10 if bl else 0
    for lines, bullet in bl:
        indent = 0
        if bullet:
            indent = int(body_f.getlength("• "))
            c.text_lines(["•"], body_f, box.x + pad, y, color, box)
        y = c.text_lines(lines, body_f, box.x + pad + indent, y, INK, box) + 6


def diagram(path: Path, spec: dict, *, category: str, footer: str):
    """spec = {title, subtitle?, sections: [ {type: flow|columns|tiers|compare, heading?, items:[...]} ], note?}"""
    accent = accent_for(category)
    tl, sl, header_h = _header(spec["title"], spec.get("subtitle", ""), category, accent)
    inner = W - 2 * PAD
    title_f, body_f = font("bold", 26), font("regular", 23)
    sec_f = font("bold", 26)
    plans = []
    total = header_h + 20
    for section in spec["sections"]:
        items = section["items"]
        kind = section.get("type", "columns")
        per_row = section.get("per_row") or min(len(items), 4 if kind != "compare" else 3)
        gap = 64 if kind == "flow" else 28
        box_w = int((inner - gap * (per_row - 1)) / per_row)
        measured = _measure_boxes(items, box_w, title_f, body_f)
        rows = [measured[i:i + per_row] for i in range(0, len(measured), per_row)]
        row_heights = [max(m[2] for m in r) for r in rows]
        sec_h = (48 if section.get("heading") else 0) + sum(row_heights) + (len(rows) - 1) * (60 if kind == "flow" else 28)
        plans.append((section, kind, per_row, gap, box_w, measured, rows, row_heights))
        total += sec_h + 36
    note_lines = wrap(clean_md(spec.get("note", "")), font("medium", 24), inner - 48) if spec.get("note") else []
    if note_lines:
        total += text_block_height(note_lines, font("medium", 24)) + 48 + 20
    total += _footer_height()
    c = Canvas(W, max(total, 640))
    y = _draw_header(c, tl, sl, category, accent, header_h) + 20
    for section, kind, per_row, gap, box_w, measured, rows, row_heights in plans:
        if section.get("heading"):
            c.text_lines([clean_md(section["heading"]).upper()], sec_f, PAD, y, accent, Box(PAD, y - 2, inner, 40))
            y += 48
        index = 0
        for r, row in enumerate(rows):
            x = PAD
            rh = row_heights[r]
            for j, (tl_, bl_, _h) in enumerate(row):
                item = section["items"][index]
                color = TONES.get(item.get("tone"), accent)
                if kind == "tiers":
                    color = [MUTED, accent, accent, INK][min(index, 3)] if not item.get("tone") else color
                _draw_box(c, Box(x, y, box_w, rh), tl_, bl_, title_f, body_f, color)
                if kind == "flow" and j < len(row) - 1:
                    c.arrow(x + box_w + 8, y + rh // 2, x + box_w + gap - 8, accent)
                x += box_w + gap
                index += 1
            y += rh
            if r < len(rows) - 1:
                if kind == "flow":
                    c.down_arrow(PAD + inner - box_w // 2, y + 8, y + 52, accent)
                    y += 60
                else:
                    y += 28
        y += 36
    if note_lines:
        nf = font("medium", 24)
        nh = text_block_height(note_lines, nf) + 40
        box = Box(PAD, y, inner, nh)
        c.rbox(box, fill=WHITE, outline=RULE, radius=14)
        c.text_lines(note_lines, nf, PAD + 24, y + 20, INK, box)
    _draw_footer(c, footer)
    c.save(path)
    return path
