"""Free hosted AI answers for Genius Bot.

Genius still finds the right field-guide chapters itself (exact, keyword, semantic and
lexical search). This module hands the best matching chapters to a free hosted model,
which writes a short conversational answer from them and names the chapters it used.

Providers are tried in order, and each one steps aside when it is rate limited, out of
daily quota, missing, or down:

  1. Google Gemini models (free tier, per-model daily quotas), best quality first
  2. Groq (free tier)
  3. Google Gemma models (free tier, very large daily allowance)

If every provider is unavailable, the caller falls back to the normal topic cards, so the
bot never goes silent. Keys come only from the environment:

  GEMINI_API_KEY  (Google AI Studio)    GROQ_API_KEY  (console.groq.com)

Only the member's question and the matched chapter text are sent. Usernames, server
names and the security monitor's message scanning never leave the bot.
"""
from __future__ import annotations

import asyncio
import datetime as dt
import os
import re
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Optional
from zoneinfo import ZoneInfo

GEMINI_ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
GROQ_ENDPOINT = "https://api.groq.com/openai/v1/chat/completions"

# Free-tier Gemini quotas are per model, so chaining models multiplies the daily budget.
# The same chain runs in production in punkgenius84/xrp-intelligence-feed.
DEFAULT_GEMINI_MODELS = (
    "gemini-3.8-flash",       # best quality, ~20 requests/day free
    "gemini-3.6-flash",       # ~20/day
    "gemini-3-flash",         # ~20/day
    "gemini-3.5-flash-lite",  # ~500/day
    "gemini-3.1-flash-lite",  # ~500/day
)
DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
DEFAULT_GEMMA_MODELS = ("gemma-4-31b-it", "gemma-4-26b-it")

PACIFIC = ZoneInfo("America/Los_Angeles")  # Gemini daily quotas reset at midnight Pacific

MAX_ANSWER_CHARS = 1800
MAX_CONTEXT_CHARS = 12000
PER_TOPIC_CHARS = 3600

SYSTEM_GROUNDED = """You are Genius, the knowledge bot for the Discord server Wayne's World After Dark \
(XRP/crypto, security, radio and grid-down comms, practical skills, LLCs and trusts, tech).

Answer the member's question using ONLY the numbered field-guide excerpts provided.
Rules:
- Be direct and practical, like a field manual: lead with the answer, then the key steps or numbers.
- Use numbers, prices, dates and limits ONLY if they appear in the excerpts. Never invent figures.
- If the excerpts only partly cover the question, answer the covered part and say plainly what they don't cover.
- If the excerpts don't cover it at all, say so in one sentence and suggest /academy.
- Cite the excerpts you used like [1] or [2].
- Never ask anyone for a seed phrase, private key or password, and never tell anyone to share one.
- No financial, legal or medical advice beyond what the excerpts say; the bot adds disclaimers itself.
- Plain Discord markdown. No tables, no headings, no @mentions. Keep it under 1,200 characters."""

SYSTEM_GENERAL = """You are Genius, the knowledge bot for the Discord server Wayne's World After Dark \
(XRP/crypto, security, radio and grid-down comms, practical skills, LLCs and trusts, tech).

The server's field guides don't cover this question, so answer from general knowledge.
Rules:
- Be direct and practical. If you're not sure of a fact, figure or date, say so instead of guessing.
- Things that change (prices, laws, rates, current office holders) may be out of date: say to check a current source.
- Never ask anyone for a seed phrase, private key or password, and never tell anyone to share one.
- No personalized financial, legal or medical advice; give general information and say when to ask a professional.
- Plain Discord markdown. No tables, no headings, no @mentions. Keep it under 1,000 characters."""


class AIUnavailable(Exception):
    """No provider could produce a usable answer right now."""


@dataclass
class ModelSlot:
    name: str
    endpoint: str
    api_key: str
    model: str
    blocked_until: float = 0.0
    last_error: str = ""


@dataclass
class AIAnswer:
    text: str
    model: str
    grounded: bool
    topics: list = field(default_factory=list)  # [(key, title, category)]


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def next_pacific_midnight(now: float) -> float:
    local = dt.datetime.fromtimestamp(now, PACIFIC)
    tomorrow = (local + dt.timedelta(days=1)).replace(hour=0, minute=5, second=0, microsecond=0)
    return tomorrow.timestamp()


def build_slots_from_env() -> list[ModelSlot]:
    slots: list[ModelSlot] = []
    gemini_key = os.getenv("GEMINI_API_KEY", "").strip()
    groq_key = os.getenv("GROQ_API_KEY", "").strip()
    if gemini_key:
        override = [m.strip() for m in os.getenv("GEMINI_MODELS", "").split(",") if m.strip()]
        for model in override or DEFAULT_GEMINI_MODELS:
            slots.append(ModelSlot(f"gemini/{model}", GEMINI_ENDPOINT, gemini_key, model))
    if groq_key:
        model = os.getenv("GROQ_MODEL", DEFAULT_GROQ_MODEL).strip() or DEFAULT_GROQ_MODEL
        slots.append(ModelSlot(f"groq/{model}", GROQ_ENDPOINT, groq_key, model))
    if gemini_key and not os.getenv("GEMINI_MODELS", "").strip():
        for model in DEFAULT_GEMMA_MODELS:
            slots.append(ModelSlot(f"gemini/{model}", GEMINI_ENDPOINT, gemini_key, model))
    return slots


PostFn = Callable[[str, dict, dict, float], Awaitable[tuple[int, dict, Any]]]


async def aiohttp_post(url: str, headers: dict, payload: dict, timeout: float):
    import aiohttp  # installed with discord.py

    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=timeout)) as session:
        async with session.post(url, json=payload, headers=headers) as response:
            try:
                body = await response.json(content_type=None)
            except Exception:
                body = None
            return response.status, dict(response.headers), body


class AnswerEngine:
    """Ordered list of free models; each steps aside while rate limited or out of quota."""

    def __init__(self, slots: list[ModelSlot], *, timeout: float = 40.0,
                 post: Optional[PostFn] = None, clock: Callable[[], float] = time.time,
                 log: Callable[[str], None] = print):
        self.slots = slots
        self.timeout = timeout
        self._post = post or aiohttp_post
        self._clock = clock
        self._log = log

    @property
    def configured(self) -> bool:
        return bool(self.slots)

    def status_lines(self) -> list[str]:
        now = self._clock()
        lines = []
        for slot in self.slots:
            if slot.blocked_until > now:
                wait = int(slot.blocked_until - now)
                lines.append(f"⏸️ {slot.name} — resting {wait // 3600}h {(wait % 3600) // 60}m ({slot.last_error})")
            else:
                lines.append(f"✅ {slot.name}")
        return lines

    def _block(self, slot: ModelSlot, seconds: float, reason: str) -> None:
        slot.blocked_until = self._clock() + max(1.0, seconds)
        slot.last_error = reason

    async def complete(self, system: str, user: str,
                       validate: Optional[Callable[[str], Optional[str]]] = None) -> tuple[str, str]:
        """Return (text, model name). validate(text) returns a reason to reject, or None."""
        errors = []
        for slot in self.slots:
            if slot.blocked_until > self._clock():
                continue
            payload = {
                "model": slot.model,
                "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
                "temperature": 0.3,
            }
            headers = {"Authorization": f"Bearer {slot.api_key}", "Content-Type": "application/json"}
            started = time.monotonic()
            try:
                status, resp_headers, body = await self._post(slot.endpoint, headers, payload, self.timeout)
            except (asyncio.TimeoutError, OSError, Exception) as exc:  # network trouble: rest briefly
                self._block(slot, 60, type(exc).__name__)
                errors.append(f"{slot.name}: {type(exc).__name__}")
                continue
            elapsed = time.monotonic() - started
            self._log(f"[AI] {slot.name} HTTP {status} in {elapsed:.1f}s")
            if status == 429:
                retry_after = _retry_after(resp_headers)
                if retry_after is not None and retry_after <= 120:
                    self._block(slot, retry_after, "rate limited")
                elif slot.endpoint == GEMINI_ENDPOINT:
                    # Gemini signals spent daily quota this way; it resets at midnight Pacific.
                    self._block(slot, next_pacific_midnight(self._clock()) - self._clock(), "daily quota used")
                else:
                    self._block(slot, 300, "rate limited")
                errors.append(f"{slot.name}: 429")
                continue
            if status in (400, 404):
                self._block(slot, 6 * 3600, f"HTTP {status} (model not available to this key?)")
                errors.append(f"{slot.name}: {status}")
                continue
            if status in (401, 403):
                self._block(slot, 3600, f"HTTP {status} (check the API key)")
                errors.append(f"{slot.name}: {status}")
                continue
            if status != 200:
                self._block(slot, 120, f"HTTP {status}")
                errors.append(f"{slot.name}: {status}")
                continue
            text = _content(body)
            if not text:
                errors.append(f"{slot.name}: empty answer")
                continue
            if validate:
                problem = validate(text)
                if problem:
                    # Bad output is not an outage: try the next model without resting this one.
                    self._log(f"[AI] {slot.name} answer rejected: {problem}")
                    errors.append(f"{slot.name}: rejected ({problem})")
                    continue
            return text, slot.name
        raise AIUnavailable("; ".join(errors) or "no AI provider configured or all resting")


def _retry_after(headers: dict) -> Optional[float]:
    for key, value in (headers or {}).items():
        if key.lower() == "retry-after":
            try:
                return float(value)
            except (TypeError, ValueError):
                return None
    return None


def _content(body: Any) -> str:
    try:
        text = body["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return ""
    if not isinstance(text, str):
        return ""
    text = text.strip()
    # Some reasoning models wrap their thinking in tags; keep only the answer.
    text = re.sub(r"(?s)<think>.*?</think>", "", text).strip()
    return text


# ------------------------------------------------------------------
# Prompt building and answer checks
# ------------------------------------------------------------------

def _clean_excerpt(text: str) -> str:
    text = re.sub(r"\n{3,}", "\n\n", str(text or ""))
    return text.strip()


def build_context(matches: list[tuple[str, dict]]) -> tuple[str, list[tuple[str, str, str]]]:
    """Numbered excerpts for the prompt, plus (key, title, category) for each one used."""
    blocks, used, total = [], [], 0
    for key, entry in matches:
        title = str(entry.get("title", key))
        category = str(entry.get("category", "General"))
        body = "\n\n".join(part for part in (
            str(entry.get("summary", "")).strip(),
            _clean_excerpt(entry.get("answer", "")),
        ) if part)
        body = body[:PER_TOPIC_CHARS]
        remaining = MAX_CONTEXT_CHARS - total
        if remaining < 600:
            break
        body = body[:remaining]
        number = len(used) + 1
        blocks.append(f"[{number}] {title} (category: {category})\n{body}")
        used.append((key, title, category))
        total += len(body)
    return "\n\n---\n\n".join(blocks), used


_NUMBER = re.compile(r"(?<![\w\[])\$?\d[\d,]*(?:\.\d+)?%?")


def _norm_number(token: str) -> str:
    return token.replace("$", "").replace(",", "").replace("%", "").rstrip(".")


def ungrounded_numbers(answer: str, *sources: str) -> list[str]:
    """Multi-digit numbers in the answer that appear in none of the sources.

    Citation markers like [1] and single digits (step counts, "2 options") are ignored.
    """
    allowed = set()
    for source in sources:
        allowed.update(_norm_number(t) for t in _NUMBER.findall(source or ""))
    missing = []
    # Everyday figures that are never "facts" a guide must supply.
    answer = re.sub(r"\b(?:24/7|911|2FA|MFA)\b", " ", answer or "", flags=re.IGNORECASE)
    for token in _NUMBER.findall(answer):
        value = _norm_number(token)
        digits = value.replace(".", "")
        if len(digits) < 2:
            continue
        if value not in allowed and value not in missing:
            missing.append(value)
    return missing


def clip_answer(text: str, limit: int = MAX_ANSWER_CHARS) -> str:
    text = re.sub(r"@(everyone|here)", "@​\\1", text.strip())
    if len(text) <= limit:
        return text
    cut = text[:limit]
    end = max(cut.rfind(". "), cut.rfind(".\n"), cut.rfind("\n\n"))
    return (cut[: end + 1] if end > limit // 2 else cut.rsplit(" ", 1)[0]).rstrip() + " …"


def normalize_question(question: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^\w\s]", " ", question.lower())).strip()


# ------------------------------------------------------------------
# Usage limits and cache
# ------------------------------------------------------------------

class UsageLimiter:
    """Per-member cooldown and daily caps, plus a server-wide daily cap. Resets at local midnight."""

    def __init__(self, *, user_cooldown: float, user_daily: int, total_daily: int,
                 clock: Callable[[], float] = time.time):
        self.user_cooldown = user_cooldown
        self.user_daily = user_daily
        self.total_daily = total_daily
        self._clock = clock
        self._day = None
        self._per_user: dict[int, int] = {}
        self._last: dict[int, float] = {}
        self.total = 0

    def _roll(self):
        day = dt.date.fromtimestamp(self._clock())
        if day != self._day:
            self._day, self._per_user, self.total = day, {}, 0

    def check(self, user_id: int, *, exempt: bool = False) -> Optional[str]:
        """None if allowed, otherwise a short reason."""
        self._roll()
        if self.total >= self.total_daily:
            return "the server's daily AI budget is used up"
        if exempt:
            return None
        wait = self._last.get(user_id, 0) + self.user_cooldown - self._clock()
        if wait > 0:
            return f"please wait {int(wait) + 1}s between AI questions"
        if self._per_user.get(user_id, 0) >= self.user_daily:
            return "you've hit today's AI question limit"
        return None

    def record(self, user_id: int):
        self._roll()
        self.total += 1
        self._per_user[user_id] = self._per_user.get(user_id, 0) + 1
        self._last[user_id] = self._clock()


class AnswerCache:
    def __init__(self, ttl: float = 6 * 3600, size: int = 300, clock: Callable[[], float] = time.time):
        self.ttl, self.size, self._clock = ttl, size, clock
        self._items: OrderedDict[str, tuple[float, AIAnswer]] = OrderedDict()

    def get(self, key: str) -> Optional[AIAnswer]:
        item = self._items.get(key)
        if not item:
            return None
        stamp, answer = item
        if self._clock() - stamp > self.ttl:
            self._items.pop(key, None)
            return None
        self._items.move_to_end(key)
        return answer

    def clear(self):
        self._items.clear()

    def put(self, key: str, answer: AIAnswer):
        self._items[key] = (self._clock(), answer)
        self._items.move_to_end(key)
        while len(self._items) > self.size:
            self._items.popitem(last=False)


async def answer_question(engine: AnswerEngine, question: str, matches: list[tuple[str, dict]],
                          *, allow_general: bool) -> AIAnswer:
    """Grounded answer from matched chapters, or a labeled general answer when allowed."""
    if matches:
        context, used = build_context(matches)
        user = f"Field-guide excerpts:\n\n{context}\n\n---\n\nMember's question: {question}"

        def validate(text: str) -> Optional[str]:
            missing = ungrounded_numbers(text, context, question)
            return f"numbers not in the field guides: {', '.join(missing[:4])}" if missing else None

        text, model = await engine.complete(SYSTEM_GROUNDED, user, validate)
        return AIAnswer(clip_answer(text), model, True, used)
    if not allow_general:
        raise AIUnavailable("no matching field guide and general answers are off")
    text, model = await engine.complete(SYSTEM_GENERAL, f"Member's question: {question}")
    return AIAnswer(clip_answer(text, 1500), model, False, [])


# ------------------------------------------------------------------
# Fact-checking statements posted in chat
# ------------------------------------------------------------------

SYSTEM_FACT_CHECK = """You check a statement posted in a Discord chat against the server's field guides.
You get numbered field-guide excerpts and one member's statement. Decide which applies:
- CONTRADICTED: the excerpts clearly and directly show the statement is factually wrong.
- SUPPORTED: the excerpts agree with it.
- NOT_COVERED: the excerpts don't clearly settle it, or it's about something they don't discuss.
- OPINION: it's an opinion, prediction, joke, personal story or plan, not a factual claim.
When in doubt, do NOT answer CONTRADICTED. Small wording differences are not contradictions.

Reply format:
Line 1: exactly one of: VERDICT: CONTRADICTED | VERDICT: SUPPORTED | VERDICT: NOT_COVERED | VERDICT: OPINION
Only if CONTRADICTED, add a friendly 1-3 sentence correction for the chat: state what is actually true and cite
the excerpt like [1]. Use numbers only if they appear in the excerpts. Don't say "you're wrong", don't lecture,
no @mentions, no headings."""

_VERDICT = re.compile(r"(?im)^\s*\**\s*verdict\s*:\s*\**\s*(contradicted|supported|not_covered|not covered|opinion)\b")

_OPINION = re.compile(
    r"\b(i think|i feel|i believe|i guess|i hope|imo|imho|in my opinion|probably|maybe|might|could be|"
    r"lol|lmao|lmfao|to the moon|will hit|will reach|price target|predict\w*|nfa|not financial advice|"
    r"gonna|wanna|feels like|seems like|i bet|i'd say|if you ask me)\b")
_QUESTION_START = {"is", "are", "was", "were", "can", "could", "would", "should", "will", "do", "does", "did",
                   "how", "what", "whats", "what's", "why", "when", "where", "which", "who", "anyone", "any"}
_PERSONAL_START = {"i", "im", "i'm", "ive", "i've", "my", "we", "we're", "our", "me", "you", "your", "ur", "u"}


def looks_like_claim(content: str) -> bool:
    """A factual-sounding statement worth checking: not a question, opinion, prediction or personal post."""
    text = " ".join((content or "").lower().split())
    if not (25 <= len(text) <= 600) or "?" in text:
        return False
    if text.startswith((">", "!", "/", "```")) or "http://" in text or "https://" in text:
        return False
    words = re.findall(r"[a-z0-9']+", text)
    if len(words) < 6 or words[0] in _PERSONAL_START or words[0] in _QUESTION_START:
        return False
    # Opinions and predictions are never "wrong". The strong field-guide match the bot requires
    # before checking is the real filter, so no particular verb is needed here.
    return not _OPINION.search(text)


@dataclass
class FactCheck:
    text: str
    model: str
    topics: list = field(default_factory=list)  # [(key, title, category)]


def parse_verdict(text: str) -> tuple[Optional[str], str]:
    match = _VERDICT.search(text or "")
    if not match:
        return None, ""
    verdict = match.group(1).lower().replace(" ", "_")
    rest = (text[match.end():] or "").strip(" \n:*-")
    return verdict, rest


async def fact_check(engine: AnswerEngine, statement: str, matches: list[tuple[str, dict]]) -> Optional[FactCheck]:
    """A correction when the field guides clearly contradict the statement, otherwise None."""
    if not matches:
        return None
    context, used = build_context(matches[:3])
    user = f"Field-guide excerpts:\n\n{context}\n\n---\n\nStatement posted in chat: {statement}"

    def validate(text: str) -> Optional[str]:
        verdict, rest = parse_verdict(text)
        if verdict is None:
            return "no VERDICT line"
        if verdict == "contradicted":
            if len(rest) < 15:
                return "correction missing"
            missing = ungrounded_numbers(rest, context, statement)
            if missing:
                return f"numbers not in the field guides: {', '.join(missing[:4])}"
        return None

    text, model = await engine.complete(SYSTEM_FACT_CHECK, user, validate)
    verdict, rest = parse_verdict(text)
    if verdict != "contradicted":
        return None
    return FactCheck(clip_answer(rest, 900), model, used)
