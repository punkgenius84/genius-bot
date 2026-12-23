"""Open Trivia DB download for general trivia: a free, no-key question source (CC BY-SA 4.0).

The bot downloads every verified question in the chosen categories once, cleans them, and keeps them in
general_trivia_opentdb.json next to bot.py. Daily posts then never need the internet. The download runs in the
background (about 75 requests, one every 5.5 seconds as the API asks, so roughly 7 minutes) and refreshes every
GENERAL_TRIVIA_REFRESH_DAYS days to pick up new questions.

API: https://opentdb.com/api_config.php. Data license: https://creativecommons.org/licenses/by-sa/4.0/
"""
from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Awaitable, Callable, Optional

API = "https://opentdb.com/api.php"
TOKEN_API = "https://opentdb.com/api_token.php"
SOURCE = "Open Trivia DB (opentdb.com), CC BY-SA 4.0"
REQUEST_GAP_SECONDS = 5.5  # the API allows one request per 5 seconds per IP

# Verified question counts checked 2026-12-23 (api_count_global.php). Left out: video games (1,186),
# anime/manga, comics and cartoons (niche), politics and celebrities (date quickly).
DEFAULT_CATEGORIES = {
    9: "General Knowledge", 10: "Books", 11: "Film", 12: "Music", 13: "Musicals & Theatre", 14: "Television",
    16: "Board Games", 17: "Science & Nature", 18: "Computers", 19: "Mathematics", 20: "Mythology",
    21: "Sports", 22: "Geography", 23: "History", 25: "Art", 27: "Animals", 28: "Vehicles", 30: "Gadgets",
}

# Questions whose answer can change with time are dropped.
DATED = re.compile(r"\b(current(ly)?|as of|this year|latest|most recent(ly)?|recently|nowadays|right now|"
                   r"upcoming|will be|so far|to date|still|newest|reigning|incumbent)\b", re.I)


def _b64(text: str) -> str:
    return base64.b64decode(text).decode("utf-8", errors="replace").strip()


def clean_item(item: dict) -> Optional[dict]:
    """One API result (base64-encoded) -> a question in trivia_questions.json format, or None if it's unusable."""
    try:
        question = _b64(item["question"])
        correct = _b64(item["correct_answer"])
        wrong = [_b64(w) for w in item["incorrect_answers"]]
        category = _b64(item.get("category", "")) or "General"
        difficulty = _b64(item.get("difficulty", "")) or "medium"
        kind = _b64(item.get("type", "")) or "multiple"
    except (KeyError, ValueError, TypeError):
        return None
    if not question or not correct or len(question) > 300 or DATED.search(question):
        return None
    if kind == "boolean":
        if correct not in ("True", "False"):
            return None
        choices, answer = ["True", "False"], 0 if correct == "True" else 1
    else:
        choices, answer = [correct] + wrong, 0
    if not 2 <= len(choices) <= 4 or any(not c or len(c) > 80 for c in choices):
        return None
    if len({c.casefold() for c in choices}) != len(choices):
        return None
    if "&" in question and re.search(r"&[a-z#0-9]+;", question):  # leftover HTML entity
        return None
    category = category.split(": ", 1)[-1]
    qid = "otdb-" + hashlib.sha1(question.casefold().encode("utf-8")).hexdigest()[:12]
    return {"id": qid, "category": category, "question": question, "choices": choices, "answer": answer,
            "explanation": f"Category: {category}. Difficulty: {difficulty}.", "source": SOURCE}


Fetch = Callable[[str, dict], Awaitable[dict]]


async def download_all(fetch: Fetch, categories=None, *, sleep=asyncio.sleep, log=print) -> list[dict]:
    """Pull every question in the categories with one session token so nothing repeats.

    fetch(url, params) returns the decoded JSON. Response codes: 0 ok, 1 not enough left for that amount,
    2 bad parameter, 3 token not found, 4 token used up for this query, 5 rate limited.
    """
    categories = list(categories or DEFAULT_CATEGORIES)
    token_reply = await fetch(TOKEN_API, {"command": "request"})
    token = token_reply.get("token")
    if not token:
        raise RuntimeError("Open Trivia DB didn't give a session token")
    out: dict[str, dict] = {}
    dropped = 0
    for category in categories:
        amount = 50
        rate_waits = 0
        while amount >= 1:
            await sleep(REQUEST_GAP_SECONDS)
            reply = await fetch(API, {"amount": amount, "category": category, "encode": "base64", "token": token})
            code = reply.get("response_code")
            if code == 0:
                rate_waits = 0
                for item in reply.get("results", []):
                    q = clean_item(item)
                    if q is None:
                        dropped += 1
                    else:
                        out.setdefault(q["id"], q)
                continue
            if code == 5 and rate_waits < 5:
                rate_waits += 1
                await sleep(REQUEST_GAP_SECONDS * 2)
                continue
            if code in (1, 4):
                amount = {50: 25, 25: 10, 10: 5, 5: 1}.get(amount, 0)  # fewer left than asked for: ask for less
                continue
            if code == 3:
                raise RuntimeError("Open Trivia DB session token expired mid-download")
            break  # 2 (bad category) or repeated rate limits: skip this category
        log(f"[TRIVIA] Open Trivia DB: category {category} done, {len(out)} questions so far.")
    log(f"[TRIVIA] Open Trivia DB: {len(out)} questions kept, {dropped} dropped (dated, too long or broken).")
    return list(out.values())


def save(path: Path, questions: list[dict], now: Optional[datetime] = None) -> None:
    now = now or datetime.now(timezone.utc)
    data = {"source": SOURCE, "license": "https://creativecommons.org/licenses/by-sa/4.0/",
            "downloaded_at": now.isoformat(), "questions": questions}
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=0), encoding="utf-8")
    tmp.replace(path)


def load(path: Path) -> tuple[list[dict], Optional[datetime]]:
    """Questions and download time from the saved file; ([], None) if there isn't a usable one."""
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        when = datetime.fromisoformat(data["downloaded_at"])
        questions = [q for q in data.get("questions", []) if isinstance(q, dict) and str(q.get("id", "")).startswith("otdb-")]
        return questions, when
    except (OSError, ValueError, KeyError, TypeError):
        return [], None


async def aiohttp_fetch(url: str, params: dict) -> dict:
    import aiohttp  # ships with discord.py
    timeout = aiohttp.ClientTimeout(total=20)
    async with aiohttp.ClientSession(timeout=timeout, headers={"User-Agent": "GeniusBot/1.0 (Discord trivia)"}) as s:
        async with s.get(url, params=params) as resp:
            resp.raise_for_status()
            return await resp.json(content_type=None)
