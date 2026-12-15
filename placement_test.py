"""Placement tests for /genius-test: load, validate and score. Pure Python, no Discord and no outside services."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable, Optional

PLACEMENT_FILE = Path(__file__).resolve().parent / "placement_tests.json"
LETTERS = "ABCD"


def load_placement_tests(path: Path = PLACEMENT_FILE, live_keys: Optional[Iterable[str]] = None) -> dict:
    """Load and validate placement_tests.json. Returns {} if the file is missing so older installs keep working."""
    if not Path(path).exists():
        return {}
    doc = json.loads(Path(path).read_text(encoding="utf-8"))
    validate_placement_tests(doc, live_keys)
    return doc


def validate_placement_tests(doc: dict, live_keys: Optional[Iterable[str]] = None) -> None:
    keys = set(live_keys) if live_keys is not None else None
    if not isinstance(doc, dict) or not isinstance(doc.get("tracks"), dict) or not doc["tracks"]:
        raise ValueError("placement_tests.json must contain a non-empty tracks object.")
    mark = doc.get("pass_mark", 0.7)
    if not isinstance(mark, (int, float)) or not 0 < mark <= 1:
        raise ValueError("pass_mark must be between 0 and 1.")
    for track_id, track in doc["tracks"].items():
        levels = track.get("levels") or []
        numbers = [lvl.get("level") for lvl in levels]
        if numbers != list(range(1, len(numbers) + 1)):
            raise ValueError(f"{track_id}: levels must be numbered 1..n in order.")
        for lvl in levels:
            if not lvl.get("name") or not lvl.get("topics"):
                raise ValueError(f"{track_id}: level {lvl.get('level')} needs a name and topics.")
            if keys is not None:
                for key in lvl["topics"]:
                    if key not in keys:
                        raise ValueError(f"{track_id}: unknown topic {key}")
        questions = track.get("questions") or []
        for n in numbers:
            if not any(q.get("level") == n for q in questions):
                raise ValueError(f"{track_id}: level {n} has no questions.")
        for i, q in enumerate(questions):
            opts = q.get("options")
            if not q.get("prompt") or not isinstance(opts, list) or not 2 <= len(opts) <= len(LETTERS):
                raise ValueError(f"{track_id} question {i}: needs a prompt and 2 to 4 options.")
            if not isinstance(q.get("answer"), int) or not 0 <= q["answer"] < len(opts):
                raise ValueError(f"{track_id} question {i}: answer index out of range.")
            if q.get("level") not in numbers:
                raise ValueError(f"{track_id} question {i}: unknown level.")
            if keys is not None and q.get("topic") not in keys:
                raise ValueError(f"{track_id} question {i}: unknown topic {q.get('topic')}")


def ordered_questions(track: dict) -> list[dict]:
    """Questions sorted by level (stable), so the test runs from easy to hard."""
    return sorted(track["questions"], key=lambda q: q["level"])


def score_attempt(track: dict, answers: list[int], pass_mark: float = 0.7) -> dict:
    """Score answers given in ordered_questions() order.

    The member is placed at the highest level L where every level 1..L scored at least pass_mark.
    Placed level 0 means "start at Level 1". Recommended topics come from the next level up, or the
    top level's topics when everything is passed.
    """
    questions = ordered_questions(track)
    if len(answers) != len(questions):
        raise ValueError("answers must match the number of questions")
    per_level: dict[int, list[int]] = {lvl["level"]: [0, 0] for lvl in track["levels"]}
    missed = []
    for q, a in zip(questions, answers):
        per_level[q["level"]][1] += 1
        if a == q["answer"]:
            per_level[q["level"]][0] += 1
        else:
            missed.append(q)
    placed = 0
    for lvl in track["levels"]:
        right, total = per_level[lvl["level"]]
        if total and right / total >= pass_mark:
            placed = lvl["level"]
        else:
            break
    top = len(track["levels"])
    target = track["levels"][min(placed, top - 1)]
    return {
        "correct": sum(r for r, _ in per_level.values()),
        "total": len(questions),
        "per_level": per_level,
        "placed_level": placed,
        "completed_all": placed == top,
        "recommended_level": target["level"],
        "recommended_name": target["name"],
        "recommended_topics": list(target["topics"]),
        "missed": missed,
    }
