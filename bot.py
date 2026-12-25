#!/usr/bin/env python3
"""
Genius Bot — Community Learning Assistant

Features:
- Discord slash commands
- Semantic search using Sentence Transformers
- Deterministic lexical/title fallback
- Selective conversational participation
- Structured learning and tutorials through `/academy`
- Moderator-only knowledge reload
- Category browsing
- Topic listing
- Search debugging
"""

import asyncio
import json
import os
import re
from datetime import datetime, timezone
from collections import defaultdict
from pathlib import Path
from typing import Optional

import discord

import ai_answer
import placement_test
import security_monitor
import badges
import opentdb
import trivia
import welcome
from discord import app_commands
from discord.ext import commands, tasks
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

try:
    from sentence_transformers import SentenceTransformer, util
except Exception as exc:  # Semantic search is optional; lexical search must still work.
    SentenceTransformer = None
    util = None
    SEMANTIC_IMPORT_ERROR = exc
else:
    SEMANTIC_IMPORT_ERROR = None


# ============================================================
# CONFIG
# ============================================================

DATA_FILE = BASE_DIR / "genius_data.json"
RESOURCE_FILE = BASE_DIR / "curated_resources.json"
ACADEMY_GUIDES_FILE = BASE_DIR / "academy_guides.json"
GAP_LOG_FILE = BASE_DIR / "unanswered_questions.jsonl"
QUESTION_GAP_LOGGING_ENABLED = os.getenv("QUESTION_GAP_LOGGING_ENABLED", "false").strip().lower() == "true"
MAX_GAP_LOG_ENTRIES = 2000

TOKEN = os.getenv("DISCORD_BOT_TOKEN", "").strip()

try:
    GUILD_ID = int(os.getenv("DISCORD_GUILD_ID", "0"))
except ValueError:
    GUILD_ID = 0

MOD_ROLE_NAME = os.getenv("MOD_ROLE_NAME", "Moderator").strip()  # Legacy fallback.
try:
    MOD_ROLE_ID = int(os.getenv("MOD_ROLE_ID", "0"))
except ValueError:
    MOD_ROLE_ID = 0

AUTO_REPLY_ENABLED = (
    os.getenv("AUTO_REPLY_ENABLED", "true").strip().lower() == "true"
)

try:
    AUTO_REPLY_COOLDOWN = int(os.getenv("AUTO_REPLY_COOLDOWN", "300"))
except ValueError:
    AUTO_REPLY_COOLDOWN = 300

# hybrid = answer direct mentions/replies plus carefully selected public questions.
# mentions = only direct mentions/replies; questions = passive questions only; off = no message listener replies.
AUTO_REPLY_MODE = os.getenv("AUTO_REPLY_MODE", "hybrid").strip().lower()
if AUTO_REPLY_MODE not in {"off", "mentions", "questions", "hybrid"}:
    AUTO_REPLY_MODE = "hybrid"

def _parse_id_set(value: str):
    ids = set()
    for part in value.split(","):
        part = part.strip()
        if part.isdigit() and int(part) > 0:
            ids.add(int(part))
    return ids

AUTO_REPLY_CHANNEL_ALLOWLIST = _parse_id_set(os.getenv("AUTO_REPLY_CHANNEL_ALLOWLIST", ""))

# Security monitor: flags wallet/account trading, seed/key requests, shared access,
# aged-account offers, sybil recruitment, and removes posted wallet secrets.
def _env_bool(name: str, default: bool) -> bool:
    return os.getenv(name, "true" if default else "false").strip().lower() in {"1", "true", "yes", "on"}


SECURITY_MONITOR_ENABLED = _env_bool("SECURITY_MONITOR_ENABLED", True)
SECURITY_DELETE_SECRETS = _env_bool("SECURITY_DELETE_SECRETS", True)
SECURITY_PUBLIC_WARNINGS = _env_bool("SECURITY_PUBLIC_WARNINGS", True)
# Delete high-severity solicitations (seed/key requests, wallet/account sales, shared access, sybil recruiting).
# Medium findings and messages phrased as questions are never deleted, only DM'd + reported.
SECURITY_DELETE_SOLICITATIONS = _env_bool("SECURITY_DELETE_SOLICITATIONS", True)
SECURITY_DM_AUTHORS = _env_bool("SECURITY_DM_AUTHORS", True)
SECURITY_EXEMPT_MODERATORS = _env_bool("SECURITY_EXEMPT_MODERATORS", True)
try:
    SECURITY_ALERT_CHANNEL_ID = int(os.getenv("SECURITY_ALERT_CHANNEL_ID", "0") or 0)
except ValueError:
    SECURITY_ALERT_CHANNEL_ID = 0
try:
    SECURITY_WARNING_COOLDOWN = max(0, int(os.getenv("SECURITY_WARNING_COOLDOWN_SECONDS", "600")))
except ValueError:
    SECURITY_WARNING_COOLDOWN = 600
SECURITY_EVENT_LOG = os.getenv("SECURITY_EVENT_LOG", "security_events.jsonl").strip()
# Ban members who post scams (airdrop/giveaway scams by default). Only members who joined within
# SECURITY_BAN_MAX_MEMBER_DAYS are banned (0 = any member); older members are deleted, warned and alerted.
# Moderators are never banned. Needs the bot's Ban Members permission.
SECURITY_BAN_SCAMMERS = _env_bool("SECURITY_BAN_SCAMMERS", True)
SECURITY_BAN_CATEGORIES = frozenset(
    c.strip() for c in os.getenv("SECURITY_BAN_CATEGORIES", "airdrop_scam").split(",") if c.strip())
try:
    SECURITY_BAN_MAX_MEMBER_DAYS = max(0, int(os.getenv("SECURITY_BAN_MAX_MEMBER_DAYS", "7")))
except ValueError:
    SECURITY_BAN_MAX_MEMBER_DAYS = 7
try:
    # Also removes the banned member's other messages from this many recent hours (Discord allows up to 168).
    SECURITY_BAN_DELETE_MESSAGE_HOURS = min(168, max(0, int(os.getenv("SECURITY_BAN_DELETE_MESSAGE_HOURS", "1"))))
except ValueError:
    SECURITY_BAN_DELETE_MESSAGE_HOURS = 1
AUTO_REPLY_CHANNEL_DENYLIST = _parse_id_set(os.getenv("AUTO_REPLY_CHANNEL_DENYLIST", ""))
try:
    PASSIVE_CHANNEL_COOLDOWN = max(0, int(os.getenv("PASSIVE_CHANNEL_COOLDOWN", "90")))
except ValueError:
    PASSIVE_CHANNEL_COOLDOWN = 90
try:
    DIRECT_REPLY_COOLDOWN = max(0, int(os.getenv("DIRECT_REPLY_COOLDOWN", "10")))
except ValueError:
    DIRECT_REPLY_COOLDOWN = 10
# Which menu groups may answer unsolicited messages. "all" (the default since Part 1.9) covers
# every public group; Bot / Deployment topics stay moderator-only either way. Set a comma-separated
# list (e.g. "tech & troubleshooting,xrp") to narrow it. Category disclaimers still apply.
DEFAULT_PASSIVE_REPLY_CATEGORIES = {
    "all",
}
PASSIVE_REPLY_CATEGORIES = {
    item.strip().casefold() for item in os.getenv(
        "PASSIVE_REPLY_CATEGORIES",
        ",".join(sorted(DEFAULT_PASSIVE_REPLY_CATEGORIES)),
    ).split(",") if item.strip()
}

SEMANTIC_SEARCH_ENABLED = (
    os.getenv("SEMANTIC_SEARCH_ENABLED", "true").strip().lower() == "true"
)

SEMANTIC_MODEL = os.getenv(
    "SEMANTIC_MODEL",
    "all-MiniLM-L6-v2",
).strip()

try:
    SEMANTIC_THRESHOLD = float(
        os.getenv("SEMANTIC_THRESHOLD", "0.42")
    )
except ValueError:
    SEMANTIC_THRESHOLD = 0.42

try:
    SEMANTIC_TOP_K = int(
        os.getenv("SEMANTIC_TOP_K", "3")
    )
except ValueError:
    SEMANTIC_TOP_K = 3

SEMANTIC_DEBUG = (
    os.getenv("SEMANTIC_DEBUG", "false").strip().lower() == "true"
)

# Conservative threshold for the lexical fallback.
# Semantic search remains the primary matching system.
LEXICAL_THRESHOLD = 0.42
try:
    PASSIVE_SEMANTIC_THRESHOLD = float(os.getenv("PASSIVE_SEMANTIC_THRESHOLD", "0.60"))
except ValueError:
    PASSIVE_SEMANTIC_THRESHOLD = 0.60
PASSIVE_SEMANTIC_THRESHOLD = min(1.0, max(0.0, PASSIVE_SEMANTIC_THRESHOLD))
SEMANTIC_THRESHOLD = min(1.0, max(0.0, SEMANTIC_THRESHOLD))
AUTO_REPLY_COOLDOWN = max(0, AUTO_REPLY_COOLDOWN)
SEMANTIC_TOP_K = max(1, min(25, SEMANTIC_TOP_K))


# ============================================================
# FREE HOSTED AI ANSWERS (see ai_answer.py)
# ============================================================

# On by default whenever GEMINI_API_KEY and/or GROQ_API_KEY is set.
AI_ENABLED = _env_bool("AI_ENABLED", True)
# Let the AI answer direct questions (/genius, @Genius) that no field guide covers,
# clearly labeled as a general answer. Passive replies never use general answers.
AI_GENERAL_ANSWERS = _env_bool("AI_GENERAL_ANSWERS", True)
# Use AI wording for passive replies too (still only when a field guide matches confidently).
AI_PASSIVE_REPLIES = _env_bool("AI_PASSIVE_REPLIES", True)
AI_CONTEXT_TOPICS = max(1, min(6, ai_answer._env_int("AI_CONTEXT_TOPICS", 4)))
AI_CONTEXT_MIN_SCORE = ai_answer._env_float("AI_CONTEXT_MIN_SCORE", 0.35)
ai_engine = ai_answer.AnswerEngine(ai_answer.build_slots_from_env(),
                                   timeout=ai_answer._env_float("AI_TIMEOUT_SECONDS", 40))
ai_limiter = ai_answer.UsageLimiter(
    user_cooldown=ai_answer._env_float("AI_USER_COOLDOWN_SECONDS", 15),
    user_daily=ai_answer._env_int("AI_USER_DAILY_LIMIT", 40),
    total_daily=ai_answer._env_int("AI_DAILY_LIMIT", 600),
)
ai_cache = ai_answer.AnswerCache()

# Fact-check replies: when a member posts a statement a field guide clearly contradicts, the bot replies
# with a short, friendly correction. Only on strong guide matches, never on opinions or predictions.
AI_FACT_CHECK = _env_bool("AI_FACT_CHECK", True)
FACT_CHECK_THRESHOLD = min(1.0, max(0.0, ai_answer._env_float("FACT_CHECK_THRESHOLD", 0.55)))
FACT_CHECK_CHANNEL_COOLDOWN = max(0, ai_answer._env_int("FACT_CHECK_CHANNEL_COOLDOWN_SECONDS", 600))
FACT_CHECK_CHANNEL_CHECK_INTERVAL = max(0, ai_answer._env_int("FACT_CHECK_CHANNEL_CHECK_INTERVAL_SECONDS", 60))
fact_check_limiter = ai_answer.UsageLimiter(
    user_cooldown=ai_answer._env_float("FACT_CHECK_USER_COOLDOWN_SECONDS", 120),
    user_daily=ai_answer._env_int("FACT_CHECK_USER_DAILY_LIMIT", 15),
    total_daily=ai_answer._env_int("FACT_CHECK_DAILY_LIMIT", 150),
)
last_fact_check_reply: dict[tuple, float] = {}
last_fact_check_attempt: dict[tuple, float] = {}


# ============================================================
# DAILY XRP TRIVIA + WELCOME MESSAGE (see trivia.py, welcome.py)
# ============================================================

def _env_int_safe(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)).strip() or default)
    except ValueError:
        return default


TRIVIA_ENABLED = _env_bool("TRIVIA_ENABLED", True)
TRIVIA_CHANNEL_ID = _env_int_safe("TRIVIA_CHANNEL_ID", 0)
TRIVIA_CHANNEL_NAME = os.getenv("TRIVIA_CHANNEL_NAME", "xrp-trivia").strip().lstrip("#")
TRIVIA_TIMEZONE_NAME = os.getenv("TRIVIA_TIMEZONE", "America/New_York").strip() or "America/New_York"
TRIVIA_TZ, TRIVIA_TZ_LABEL = trivia.resolve_timezone(TRIVIA_TIMEZONE_NAME)
try:
    TRIVIA_POST_TIME = trivia.parse_post_time(os.getenv("TRIVIA_POST_TIME", "12:00"))
except ValueError:
    print("[TRIVIA] TRIVIA_POST_TIME must look like 12:00 or 19:30; using 12:00.")
    TRIVIA_POST_TIME = trivia.parse_post_time("12:00")
TRIVIA_POINTS_CORRECT = max(0, _env_int_safe("TRIVIA_POINTS_CORRECT", 10))
TRIVIA_FIRST_BONUS = max(0, _env_int_safe("TRIVIA_FIRST_BONUS", 5))
TRIVIA_QUESTIONS_FILE = BASE_DIR / "trivia_questions.json"
# General (non-XRP) trivia: its own channel, time and leaderboard. Its top 3 hold moving titles
# (Genius, Savant, Smart); everyone else who plays gets Participation Trophy.
GENERAL_TRIVIA_ENABLED = _env_bool("GENERAL_TRIVIA_ENABLED", True)
GENERAL_TRIVIA_CHANNEL_ID = _env_int_safe("GENERAL_TRIVIA_CHANNEL_ID", 0)
GENERAL_TRIVIA_CHANNEL_NAME = os.getenv("GENERAL_TRIVIA_CHANNEL_NAME", "general-trivia").strip().lstrip("#")
# 10 a day by default, every 90 minutes from 9:00 AM to 10:30 PM. Each new question reveals the last one.
GENERAL_TRIVIA_DEFAULT_TIMES = "9:00,10:30,12:00,13:30,15:00,16:30,18:00,19:30,21:00,22:30"
try:
    GENERAL_TRIVIA_POST_TIMES = trivia.parse_post_times(os.getenv("GENERAL_TRIVIA_POST_TIMES", GENERAL_TRIVIA_DEFAULT_TIMES))
except ValueError:
    print("[TRIVIA] GENERAL_TRIVIA_POST_TIMES must look like 9:00,10:30,12:00; using the default 10 a day.")
    GENERAL_TRIVIA_POST_TIMES = trivia.parse_post_times(GENERAL_TRIVIA_DEFAULT_TIMES)
GENERAL_TRIVIA_QUESTIONS_FILE = BASE_DIR / "general_trivia_questions.json"
# Free Open Trivia DB questions (CC BY-SA 4.0, no key), downloaded once into this file and refreshed now and then.
GENERAL_TRIVIA_OPENTDB = _env_bool("GENERAL_TRIVIA_OPENTDB", True)
GENERAL_TRIVIA_OPENTDB_FILE = BASE_DIR / os.getenv("GENERAL_TRIVIA_OPENTDB_FILE", "general_trivia_opentdb.json").strip()
GENERAL_TRIVIA_REFRESH_DAYS = max(1, _env_int_safe("GENERAL_TRIVIA_REFRESH_DAYS", 90))
try:
    GENERAL_TRIVIA_CATEGORIES = [int(c) for c in os.getenv("GENERAL_TRIVIA_CATEGORIES", "").split(",") if c.strip()] \
        or list(opentdb.DEFAULT_CATEGORIES)
except ValueError:
    GENERAL_TRIVIA_CATEGORIES = list(opentdb.DEFAULT_CATEGORIES)
# "all" = titles follow the all-time leaderboard; "month" = they follow this month's.
_titles_period = os.getenv("GENERAL_TRIVIA_TITLES_PERIOD", "month").strip().lower()
GENERAL_TRIVIA_TITLES_PERIOD = _titles_period if _titles_period in ("week", "month", "all") else "month"
TRIVIA_DB_FILE = BASE_DIR / os.getenv("TRIVIA_DB_FILE", "trivia.db").strip()
BADGES_ENABLED = _env_bool("BADGES_ENABLED", True)
BADGES_DB_FILE = BASE_DIR / os.getenv("BADGES_DB_FILE", "badges.db").strip()
# Give each badge a matching Discord role so it shows in the member list. Needs Manage Roles, and
# Genius Bot's own role must sit ABOVE the badge roles in Server Settings > Roles.
BADGE_ROLES_ENABLED = _env_bool("BADGE_ROLES_ENABLED", True)
BADGE_ROLES_CREATE = _env_bool("BADGE_ROLES_CREATE", True)  # create missing roles (with a color each)
BADGE_ROLES_HOIST = _env_bool("BADGE_ROLES_HOIST", False)   # list badge holders separately in the member list

# The welcome message tags (pings) only the new member. It needs the privileged Server Members
# intent: turn it on in the Developer Portal (Bot > Privileged Gateway Intents) before WELCOME_ENABLED=true,
# or Discord refuses the bot's login.
WELCOME_ENABLED = _env_bool("WELCOME_ENABLED", False)
WELCOME_CHANNEL_ID = _env_int_safe("WELCOME_CHANNEL_ID", 0)
WELCOME_CHANNEL_NAME = os.getenv("WELCOME_CHANNEL_NAME", "welcome").strip().lstrip("#")
WELCOME_CHANNELS = welcome.parse_list(os.getenv("WELCOME_CHANNELS"), welcome.DEFAULT_CHANNELS)
WELCOME_PRODUCTS = welcome.parse_list(os.getenv("WELCOME_PRODUCTS"), welcome.DEFAULT_PRODUCTS)
WELCOME_SHOP_LINK = os.getenv("WELCOME_SHOP_LINK", "").strip()
WELCOME_EXTRA_LINE = os.getenv("WELCOME_EXTRA_LINE", "").strip()


# ============================================================
# DISCORD SETUP
# ============================================================

intents = discord.Intents.default()
# Request the privileged Message Content intent only when passive replies are enabled.
# Slash commands do not require this intent. This lets command-only deployments work
# without enabling Message Content in the Discord Developer Portal.
# The security monitor also needs to read message text.
intents.message_content = AUTO_REPLY_ENABLED or SECURITY_MONITOR_ENABLED
# Join events for the welcome message need the privileged Server Members intent (off unless WELCOME_ENABLED).
intents.members = WELCOME_ENABLED

# ============================================================
# GLOBAL STATE
# ============================================================

genius_db = {}
DOWNLOAD_EXTENSIONS = {".docx", ".pdf", ".txt", ".md"}
topic_redirects: dict[str, str] = {}
curated_resources = []
academy_guides = {}
semantic_model = None  # Compatibility/debug mirrors; search reads the immutable state pointer.
semantic_embeddings = None
semantic_keys = []
semantic_index_state = None

last_auto_reply = {}
last_passive_channel_reply = {}


# ============================================================
# DATA LOADING
# ============================================================

def load_genius_data():
    """Validate a complete candidate database before replacing live state."""
    global genius_db

    if not DATA_FILE.exists():
        raise FileNotFoundError(f"Knowledge file not found: {DATA_FILE}")

    with DATA_FILE.open("r", encoding="utf-8") as f:
        candidate = json.load(f)

    if not isinstance(candidate, dict):
        raise ValueError("genius_data.json must contain a JSON object.")

    # Merged duplicate topics are kept as lightweight redirect records so old
    # topic IDs, bookmarks, and guide references keep resolving to one canonical
    # chapter. Redirect records never appear in menus or search results.
    candidate_redirects = {}
    for key, entry in list(candidate.items()):
        if isinstance(entry, dict) and "redirect_to" in entry:
            target = entry.get("redirect_to")
            if not isinstance(target, str) or not target.strip():
                raise ValueError(f"Topic {key!r}: redirect_to must be a topic ID.")
            candidate_redirects[key] = target
            del candidate[key]
    for key, target in candidate_redirects.items():
        if target not in candidate:
            raise ValueError(f"Redirect {key!r} points to missing or chained topic {target!r}.")

    for key, entry in candidate.items():
        if not isinstance(key, str) or not isinstance(entry, dict):
            raise ValueError(f"Invalid topic record: {key!r}")
        for field in ("title", "category", "answer"):
            if not isinstance(entry.get(field), str) or not entry[field].strip():
                raise ValueError(f"Topic {key!r} has a missing/invalid {field}.")
        if not isinstance(entry.get("keywords", []), list) or not all(
            isinstance(item, str) and item.strip() for item in entry.get("keywords", [])
        ):
            raise ValueError(f"Topic {key!r}: keywords must be a list of non-empty strings.")
        if not isinstance(entry.get("sources", []), list):
            raise ValueError(f"Topic {key!r}: sources must be a list.")
        if not all(
            isinstance(source, str)
            and source.strip() == source
            and source.startswith(("https://", "http://"))
            and len(source) <= 2048
            for source in entry.get("sources", [])
        ):
            raise ValueError(f"Topic {key!r}: sources must contain clean HTTP(S) URLs no longer than 2048 characters.")
        downloads = entry.get("downloads", [])
        if not isinstance(downloads, list) or len(downloads) > 5:
            raise ValueError(f"Topic {key!r}: downloads must be a list containing at most 5 records.")
        for download_index, download in enumerate(downloads):
            if not isinstance(download, dict) or not isinstance(download.get("title"), str) or not download["title"].strip():
                raise ValueError(f"Topic {key!r}: download {download_index} needs a title.")
            relative = download.get("path")
            if not isinstance(relative, str) or not relative.strip() or Path(relative).suffix.lower() not in DOWNLOAD_EXTENSIONS:
                raise ValueError(f"Topic {key!r}: download {download_index} path must be a .docx, .pdf, .txt, or .md file.")
            download_path = (BASE_DIR / relative).resolve()
            try:
                download_path.relative_to(BASE_DIR.resolve())
            except ValueError as exc:
                raise ValueError(f"Topic {key!r}: download {download_index} must stay inside the bot folder.") from exc
            if not download_path.is_file() or download_path.stat().st_size > 8 * 1024 * 1024:
                raise ValueError(f"Topic {key!r}: download {download_index} is missing or larger than 8 MB.")
        images = entry.get("images", [])
        if not isinstance(images, list) or len(images) > 8:
            raise ValueError(f"Topic {key!r}: images must be a list containing at most 8 records.")
        for image_index, image in enumerate(images):
            if not isinstance(image, dict):
                raise ValueError(f"Topic {key!r}: image {image_index} must be an object.")
            for field in ("alt", "caption", "source"):
                value = image.get(field)
                if not isinstance(value, str) or not value.strip() or value.strip() != value:
                    raise ValueError(f"Topic {key!r}: image {image_index} requires a clean {field} string.")

            # Curated images may be either HTTPS-hosted images or local project
            # attachments. Local assets are used for reliable Discord rendering.
            image_url = image.get("url")
            attachment = image.get("attachment")
            if bool(image_url) == bool(attachment):
                raise ValueError(
                    f"Topic {key!r}: image {image_index} must define exactly one of url or attachment."
                )
            if image_url is not None:
                if (not isinstance(image_url, str) or image_url.strip() != image_url
                        or not image_url.startswith("https://") or len(image_url) > 2048):
                    raise ValueError(f"Topic {key!r}: image {image_index} URL must be HTTPS and no longer than 2048 characters.")
                if not image["source"].startswith("https://") or len(image["source"]) > 2048:
                    raise ValueError(f"Topic {key!r}: image {image_index} source must be an HTTPS attribution/source URL.")
            else:
                if (not isinstance(attachment, str) or not attachment.strip()
                        or attachment.strip() != attachment or len(attachment) > 500):
                    raise ValueError(f"Topic {key!r}: image {image_index} attachment must be a clean relative path.")
                asset_path = (BASE_DIR / attachment).resolve()
                try:
                    asset_path.relative_to(BASE_DIR.resolve())
                except ValueError as exc:
                    raise ValueError(f"Topic {key!r}: image {image_index} attachment escapes the project directory.") from exc
                if not asset_path.is_file():
                    raise ValueError(f"Topic {key!r}: image {image_index} attachment file does not exist: {attachment!r}.")
            if len(image["alt"]) > 500 or len(image["caption"]) > 500:
                raise ValueError(f"Topic {key!r}: image {image_index} alt text/caption exceeds 500 characters.")
            for optional_field in ("credit", "license"):
                optional_value = image.get(optional_field)
                if optional_value is not None and (
                    not isinstance(optional_value, str)
                    or not optional_value.strip()
                    or optional_value.strip() != optional_value
                    or len(optional_value) > 300
                ):
                    raise ValueError(f"Topic {key!r}: image {image_index} has invalid {optional_field} metadata.")
        if "summary" in entry and (not isinstance(entry["summary"], str) or not entry["summary"].strip()):
            raise ValueError(f"Topic {key!r}: summary must be a non-empty string when provided.")
        if not isinstance(entry.get("related", []), list):
            raise ValueError(f"Topic {key!r}: related must be a list.")
        if not all(isinstance(item, str) for item in entry.get("related", [])):
            raise ValueError(f"Topic {key!r}: related entries must be strings.")

    for key, entry in candidate.items():
        for related in entry.get("related", []):
            if related == key or related not in candidate:
                raise ValueError(f"Topic {key!r}: invalid related topic {related!r}.")

    genius_db = candidate
    topic_redirects.clear()
    topic_redirects.update(candidate_redirects)
    return genius_db


def resolve_topic_key(key: str) -> str:
    """Map a merged/retired topic ID to its canonical chapter ID."""
    return topic_redirects.get(key, key)


def get_topic(key: str):
    """Return the canonical topic record for a live or redirected topic ID."""
    return genius_db.get(resolve_topic_key(key))


# ============================================================
# TEXT HELPERS
# ============================================================

def normalize_text(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9\s]", " ", text)
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def topic_text(key: str, entry: dict) -> str:
    """
    Build the string that gets embedded for semantic search.

    IMPORTANT: this must stay well under the embedding model's token limit
    (all-MiniLM-L6-v2 hard-truncates at 256 tokens, roughly 1000-1100 characters).
    A handful of answers in genius_data.json run 1500-4000+ characters; stuffing
    the full answer in here either gets silently truncated or, even when it fits,
    dilutes the embedding by averaging meaning across a long block of prose instead
    of representing what the topic is actually about.

    Fix: entries with a long answer carry a short "summary" field written specifically
    for embedding. topic_text() uses that when present and falls back to the full
    answer for entries that are already short enough not to need one. The full
    "answer" field is untouched and still goes to Discord in build_embed() -- only
    what gets embedded changes, never what gets displayed.
    """
    title = entry.get("title", "")
    category = entry.get("category", "")
    keywords = entry.get("keywords", [])

    if isinstance(keywords, list):
        keyword_text = " ".join(str(x) for x in keywords)
    else:
        keyword_text = str(keywords)

    embed_text = entry.get("summary") or entry.get("answer", "")

    return " ".join(
        [
            str(key),
            str(title),
            str(category),
            keyword_text,
            str(embed_text),
        ]
    )


# ============================================================
# LEXICAL SEARCH
# ============================================================

LEXICAL_STOP_WORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "could",
    "do", "does", "for", "from", "get", "give", "how", "i", "in", "is",
    "it", "me", "my", "of", "on", "or", "please", "should", "the", "to",
    "what", "when", "where", "which", "who", "why", "with", "would", "you",
    "your", "tell", "about", "some", "any", "please", "help", "want", "need",
    "have", "new",
}


def _topic_anchor_tokens(key: str, entry: dict):
    """Return topic-identifying words, excluding long answer prose."""
    keywords = entry.get("keywords", [])
    if not isinstance(keywords, list):
        keywords = [str(keywords)]
    identity = " ".join([
        str(key), str(entry.get("title", "")), str(entry.get("category", "")),
        " ".join(str(item) for item in keywords),
    ])
    return set(normalize_text(identity).split()) - LEXICAL_STOP_WORDS


def _has_topic_anchor(query: str, key: str, entry: dict) -> bool:
    """Require more than a generic shared word before returning a topic."""
    query_tokens = set(normalize_text(query).split()) - LEXICAL_STOP_WORDS
    if not query_tokens:
        return False
    overlap = query_tokens.intersection(_topic_anchor_tokens(key, entry))
    # Multi-word questions need at least two identifying terms. This blocks
    # accidental matches such as "build a fire" -> "Build a Discord Bot".
    required = 1 if len(query_tokens) == 1 else 2
    return len(overlap) >= required


_LEXICAL_INDEX_CACHE: dict = {"db_id": None, "size": None, "anchors": {}, "idf": {}, "phrases": {}}


def _lexical_index():
    """Anchor tokens, keyword phrases, and token rarity for the live knowledge base (rebuilt on reload)."""
    import math
    cache = _LEXICAL_INDEX_CACHE
    if cache["db_id"] == id(genius_db) and cache["size"] == len(genius_db):
        return cache
    anchors, phrases, document_frequency = {}, {}, {}
    for key, entry in genius_db.items():
        tokens = _topic_anchor_tokens(key, entry)
        anchors[key] = tokens
        for token in tokens:
            document_frequency[token] = document_frequency.get(token, 0) + 1
        keyword_list = entry.get("keywords", []) if isinstance(entry.get("keywords", []), list) else []
        phrase_sets = []
        for phrase in [entry.get("title", "")] + keyword_list:
            phrase_tokens = frozenset(normalize_text(str(phrase)).split()) - LEXICAL_STOP_WORDS
            if len(phrase_tokens) >= 2:
                phrase_sets.append(phrase_tokens)
        phrases[key] = phrase_sets
    total = max(1, len(genius_db))
    idf = {token: math.log(1 + total / count) for token, count in document_frequency.items()}
    cache.update({"db_id": id(genius_db), "size": len(genius_db), "anchors": anchors, "idf": idf, "phrases": phrases})
    return cache


def _lexical_scores(query: str):
    """Score topic identity, not incidental words buried in long answers.

    Overlap is weighted by how rare each word is across topics, so a topic with
    a long keyword list cannot win on common words alone; a complete multi-word
    keyword phrase found in the question earns a bonus.
    """
    query_tokens = set(normalize_text(query).split()) - LEXICAL_STOP_WORDS
    if not query_tokens:
        return {}
    index = _lexical_index()
    idf = index["idf"]
    default_idf = max(idf.values(), default=1.0)
    query_weight = sum(idf.get(token, default_idf) for token in query_tokens)

    scores = {}
    for key, entry in genius_db.items():
        topic_tokens = index["anchors"].get(key) or _topic_anchor_tokens(key, entry)
        overlap = query_tokens.intersection(topic_tokens)
        required = 1 if len(query_tokens) == 1 else 2
        if len(overlap) < required:
            continue

        score = sum(idf.get(token, default_idf) for token in overlap) / query_weight
        best_phrase = max((len(p) for p in index["phrases"].get(key, []) if p <= query_tokens), default=0)
        if best_phrase:
            score += 0.15 * best_phrase / len(query_tokens)
        title_tokens = set(normalize_text(entry.get("title", "")).split())
        title_overlap = query_tokens.intersection(title_tokens)
        if title_overlap:
            # Reward title agreement, but normalize by title length so a broad
            # one-word concept beats a narrower subtopic on a generic query.
            score += 0.20 * len(title_overlap) / len(query_tokens) / max(1, len(title_tokens))
        scores[key] = score
    return scores


def find_match(query: str):
    """
    Existing deterministic keyword/title matching used by
    passive auto-replies.
    """

    query_clean = normalize_text(query)

    if not query_clean:
        return None

    # Exact case-sensitive slug wins before normalized aliases (important for
    # distinct identifiers such as `rLUSD` and `rlusd`).
    if query in genius_db:
        return query, genius_db[query]

    # Exact normalized slug match.
    for key, entry in genius_db.items():
        if query_clean == normalize_text(key):
            return key, entry

    # Exact title match.
    for key, entry in genius_db.items():
        title = entry.get("title", "")

        if query_clean == normalize_text(title):
            return key, entry

    scores = _lexical_scores(query)

    if not scores:
        return None

    key = max(scores, key=scores.get)

    if scores[key] <= 0:
        return None

    return key, genius_db[key]


def confident_lexical_match(query: str):
    """
    Conservative lexical fallback.

    Semantic search is the primary matching system. This fallback
    only returns a result when the lexical evidence is strong enough
    to justify an answer.

    Exact topic/title matches are always accepted. Otherwise, the
    normalized lexical score must clear LEXICAL_THRESHOLD.
    """

    query_clean = normalize_text(query)

    # Strongest possible match: preserve exact case-sensitive identifiers.
    if query in genius_db:
        return query, genius_db[query]

    # Then accept normalized slug or exact title aliases.
    for key, entry in genius_db.items():
        title = normalize_text(entry.get("title", ""))

        if query_clean == normalize_text(key) or query_clean == title:
            return key, entry

    # Score the query against the knowledge base.
    scores = _lexical_scores(query)

    if not scores:
        return None

    key = max(scores, key=scores.get)
    score = scores.get(key, 0.0)

    # Reject weak/incidental keyword matches.
    if score < LEXICAL_THRESHOLD:
        return None

    return key, genius_db[key]


# ============================================================
# SEMANTIC SEARCH
# ============================================================

def build_semantic_index():
    """Build a replacement semantic index off-thread; swap only after success.

    On failure the previous working index remains available. At startup that means
    lexical fallback remains active until a successful build completes.
    """
    global semantic_model, semantic_embeddings, semantic_keys, semantic_index_state

    if not SEMANTIC_SEARCH_ENABLED:
        print("[SEARCH] Semantic search disabled; using lexical search.")
        return False
    if SentenceTransformer is None or util is None:
        print(f"[SEARCH] Semantic dependencies unavailable: {SEMANTIC_IMPORT_ERROR}")
        return False

    try:
        model = SentenceTransformer(SEMANTIC_MODEL)
        keys = list(genius_db.keys())
        documents = [topic_text(key, genius_db[key]) for key in keys]
        embeddings = model.encode(
            documents, convert_to_tensor=True,
            normalize_embeddings=True, show_progress_bar=False,
        )
        # One pointer assignment publishes the complete, internally consistent index.
        semantic_index_state = (model, tuple(keys), embeddings)
        semantic_model, semantic_keys, semantic_embeddings = model, keys, embeddings
        print(f"[SEARCH] Semantic index ready: {len(keys)} topics using {SEMANTIC_MODEL}")
        return True
    except Exception as exc:
        print(f"[SEARCH] Semantic index rebuild failed; keeping prior index (if any): {type(exc).__name__}: {exc}")
        return False


def search_genius(query: str, top_k: Optional[int] = None):
    # Snapshot a single immutable index generation so reload cannot mix model,
    # keys, and embeddings from different builds.
    index_state = semantic_index_state
    if not query or not query.strip() or not index_state:
        return []
    model, keys, embeddings = index_state
    if top_k is None:
        top_k = SEMANTIC_TOP_K
    top_k = max(1, min(int(top_k), 25, len(keys)))
    try:
        query_embedding = model.encode(
            query, convert_to_tensor=True, normalize_embeddings=True,
        )
        scores = util.cos_sim(query_embedding, embeddings)[0]
        top_results = scores.topk(min(top_k, len(keys)))
        results = []
        for score, index in zip(top_results.values, top_results.indices):
            key = keys[int(index)]
            if key in genius_db:
                results.append({"key": key, "entry": genius_db[key], "score": float(score)})
        return results
    except Exception as exc:
        print(f"[SEARCH] Semantic query failed; lexical fallback active: {type(exc).__name__}: {exc}")
        return []


def confident_semantic_match(query: str, threshold: Optional[float] = None):
    results = search_genius(query, SEMANTIC_TOP_K)
    if not results:
        return None
    required_threshold = SEMANTIC_THRESHOLD if threshold is None else threshold
    for candidate in results:
        if SEMANTIC_DEBUG:
            print(f"[SEMANTIC] query={query!r} candidate={candidate['key']!r} score={candidate['score']:.3f}")
        if candidate["score"] < required_threshold:
            continue
        # Similarity alone is not enough: require topic-specific lexical support.
        # This prevents semantically adjacent but unrelated results from being
        # presented as factual answers while still allowing a valid lower-ranked hit.
        if not _has_topic_anchor(query, candidate["key"], candidate["entry"]):
            if SEMANTIC_DEBUG:
                print(f"[SEMANTIC] rejected unsupported topic anchor: {candidate['key']!r}")
            continue
        return candidate["key"], candidate["entry"], candidate["score"]
    return None


# ============================================================
# COMBINED SEARCH
# ============================================================

def is_internal_topic(key: str, entry: dict | None = None) -> bool:
    """Deployment documentation is never exposed through member-facing features."""
    entry = entry if isinstance(entry, dict) else genius_db.get(key, {})
    return str(entry.get("category", "")).strip().casefold() == "bot / deployment"


def member_can_manage_genius(member) -> bool:
    permissions = getattr(member, "guild_permissions", None)
    if permissions and getattr(permissions, "manage_guild", False):
        return True
    roles = getattr(member, "roles", [])
    if MOD_ROLE_ID and any(getattr(role, "id", None) == MOD_ROLE_ID for role in roles):
        return True
    # Backward-compatible name fallback; configure MOD_ROLE_ID for reliable access control.
    return bool(MOD_ROLE_NAME and MOD_ROLE_NAME in {getattr(role, "name", "") for role in roles})


def can_manage_genius(interaction: discord.Interaction) -> bool:
    return member_can_manage_genius(interaction.user)


def passive_topic_allowed(entry: dict) -> bool:
    """Allow passive replies by exact category or by top-level menu group (e.g. 'tech & troubleshooting')."""
    category = str(entry.get("category", "")).strip().casefold()
    group = category.split("/")[0].strip()
    if is_internal_topic("", entry):
        return False
    return "all" in PASSIVE_REPLY_CATEGORIES or category in PASSIVE_REPLY_CATEGORIES or group in PASSIVE_REPLY_CATEGORIES


def exact_keyword_match(query: str, allow_internal: bool = False):
    """Resolve a complete keyword phrase before semantic similarity can drift.

    Meaningful query tokens must match the complete keyword phrase. This lets
    `/genius pizza` select the Pizza Guide without allowing a generic word such
    as "phishing" or "wifi" inside a longer question to hijack retrieval.
    """
    query_tokens = set(normalize_text(query).split()) - LEXICAL_STOP_WORDS
    if not query_tokens:
        return None
    matches = []
    for key, entry in genius_db.items():
        if is_internal_topic(key, entry) and not allow_internal:
            continue
        keywords = entry.get("keywords", [])
        if not isinstance(keywords, list):
            continue
        for keyword in keywords:
            phrase_tokens = set(normalize_text(str(keyword)).split()) - LEXICAL_STOP_WORDS
            if phrase_tokens and phrase_tokens == query_tokens:
                matches.append(key)
                break
    matches = list(dict.fromkeys(matches))
    if len(matches) == 1:
        key = matches[0]
        return {"key": key, "entry": genius_db[key], "score": 1.0, "method": "keyword"}
    return None


def get_best_match(query: str, allow_internal: bool = False):
    """Prefer exact identifiers/titles, then semantic, then lexical evidence."""
    query_clean = normalize_text(query)
    query = resolve_topic_key(query.strip()) if query.strip() in topic_redirects else query
    if query in genius_db:
        if is_internal_topic(query, genius_db[query]) and not allow_internal:
            return None
        return {"key": query, "entry": genius_db[query], "score": 1.0, "method": "exact"}
    if query_clean:
        for key, entry in genius_db.items():
            if query_clean == normalize_text(key) or query_clean == normalize_text(entry.get("title", "")):
                if is_internal_topic(key, entry) and not allow_internal:
                    return None
                return {"key": key, "entry": entry, "score": 1.0, "method": "exact"}

    keyword_match = exact_keyword_match(query, allow_internal=allow_internal)
    if keyword_match:
        return keyword_match

    semantic_match = confident_semantic_match(query)

    if semantic_match and (allow_internal or not is_internal_topic(semantic_match[0], semantic_match[1])):
        return {
            "key": semantic_match[0],
            "entry": semantic_match[1],
            "score": semantic_match[2],
            "method": "semantic",
        }

    lexical_scores = _lexical_scores(query)
    if lexical_scores:
        eligible = [(key, score) for key, score in lexical_scores.items()
                    if allow_internal or not is_internal_topic(key, genius_db[key])]
        if eligible:
            key, score = max(eligible, key=lambda item: item[1])
            if score >= LEXICAL_THRESHOLD:
                return {"key": key, "entry": genius_db[key], "score": None, "method": "lexical"}

    return None


# ============================================================
# EMBEDS
# ============================================================

def render_discord_markdown(text: str) -> str:
    """Convert Markdown tables into readable Discord-native sections.

    Discord does not render Markdown tables. Leaving pipe-delimited source in an
    embed makes field manuals look broken, so each table row becomes a compact
    labeled block. Paragraph boundaries are retained for safe page splitting.
    """
    lines = str(text or "").splitlines()
    output = []
    index = 0

    def cells(line):
        value = line.strip()
        if value.startswith("|"):
            value = value[1:]
        if value.endswith("|"):
            value = value[:-1]
        return [part.strip() for part in value.split("|")]

    def is_separator(line):
        parts = cells(line)
        return bool(parts) and all(
            part and all(char in "-: " for char in part) and "-" in part
            for part in parts
        )

    while index < len(lines):
        if ("|" in lines[index] and index + 1 < len(lines)
                and "|" in lines[index + 1] and is_separator(lines[index + 1])):
            headers = cells(lines[index])
            index += 2
            rendered_rows = []
            while index < len(lines) and "|" in lines[index] and lines[index].strip():
                values = cells(lines[index])
                if len(values) == len(headers):
                    label = values[0] or f"Item {len(rendered_rows) + 1}"
                    details = [
                        f"• **{header}:** {value}"
                        for header, value in zip(headers[1:], values[1:])
                        if value
                    ]
                    rendered_rows.append("**" + label + "**" + ("\n" + "\n".join(details) if details else ""))
                else:
                    rendered_rows.append(" • ".join(value for value in values if value))
                index += 1
            output.append("\n\n".join(rendered_rows))
            continue
        output.append(lines[index])
        index += 1

    return "\n".join(output)


# --- Category disclaimers -------------------------------------------------
DISCLAIMER_FINANCE = "⚠️ Educational only — not financial or investment advice. DYOR."
DISCLAIMER_LEGAL_TAX = "⚠️ Educational only — not legal or tax advice. Ask a licensed attorney or CPA about your situation."
DISCLAIMER_MEDICAL_FOOD = "⚠️ Educational only — not medical advice. Emergency: call 911. If you can't 100% ID it, don't eat it."
DISCLAIMER_SECURITY_TESTING = "⚠️ Educational only — test only systems you own or have written permission to test."


def category_disclaimer(category: str) -> str:
    """Return the disclaimer line for a topic category or menu group ('' if none applies)."""
    c = str(category or "").casefold()
    if any(word in c for word in ("tax", "llc", "trust", "estate")):
        return DISCLAIMER_LEGAL_TAX
    if any(word in c for word in ("crypto", "xrp", "banking", "finance")):
        return DISCLAIMER_FINANCE
    if any(word in c for word in ("first aid", "food", "forag", "harvest", "canning")):
        return DISCLAIMER_MEDICAL_FOOD
    if "pentest" in c or "defensive security" in c:
        return DISCLAIMER_SECURITY_TESTING
    return ""


def apply_disclaimer(embed, category: str):
    """Prefix the embed footer with the category disclaimer (footer limit 2048)."""
    line = category_disclaimer(category)
    if not line:
        return embed
    current = embed.footer.text if embed.footer and embed.footer.text else ""
    embed.set_footer(text=(f"{line}\n{current}" if current else line)[:2048])
    return embed


def build_embed(
    key: str,
    entry: dict,
    method: str = "semantic",
    score: Optional[float] = None,
):
    """Build a Discord embed while respecting both per-field and total limits."""
    title = str(entry.get("title", key))[:256]
    answer = render_discord_markdown(str(entry.get("answer", "No answer is available for this topic.")))
    category = str(entry.get("category", "General"))[:256]

    # Discord allows a 4,096-character embed description and 6,000 combined
    # characters per embed. Use the full description capacity; delivery helpers
    # below send continuation pages as separate messages for genuinely longer
    # knowledge entries instead of silently cutting off the answer.
    description_limit = 4096
    description = answer[:description_limit]
    if len(answer) > description_limit:
        description = answer[:description_limit].rsplit(" ", 1)[0]

    embed = discord.Embed(
        title=title,
        description=description,
        color=discord.Color.blurple(),
    )
    embed.add_field(name="Category", value=category or "General", inline=True)

    # Display only the image explicitly curated for this exact topic.
    add_topic_image(embed, entry)

    sources = entry.get("sources", [])
    if sources:
        # Keep complete URLs where possible; never slice a URL mid-link.
        source_lines = []
        remaining = 600
        for url in sources[:4]:
            line = f"• {str(url)}"
            if len(line) > remaining:
                break
            source_lines.append(line)
            remaining -= len(line) + 1
        if source_lines:
            embed.add_field(name="Sources", value="\n".join(source_lines), inline=False)
    else:
        embed.add_field(
            name="Source note",
            value="No source links are attached to this knowledge entry. Verify time-sensitive or high-stakes details against current primary sources.",
            inline=False,
        )

    related = entry.get("related", [])
    valid_related = [str(item) for item in related if item in genius_db
                     and not is_internal_topic(item, genius_db[item])]
    if valid_related:
        related_titles = [str(genius_db[item].get("title", item)) for item in valid_related[:6]]
        related_text = ", ".join(related_titles)
        embed.add_field(name="Related topics", value=related_text[:600], inline=False)

    if method == "exact":
        embed.set_footer(text="Exact topic/title match • verify current details where applicable")
    elif method == "semantic" and score is not None:
        embed.set_footer(text=f"Genius semantic match • similarity {score:.2f}; not a factual confidence score")
    elif method == "lexical":
        embed.set_footer(text="Genius keyword/title fallback • verify current rules/details for high-stakes decisions")

    apply_disclaimer(embed, entry.get("category", ""))
    return embed


def build_embed_pages(key: str, entry: dict, method: str = "semantic", score: Optional[float] = None):
    """Build one or more complete Discord embeds without dropping long answers."""
    answer = render_discord_markdown(str(entry.get("answer", "No answer is available for this topic.")))
    limit = 3900  # leaves room for title/footer/metadata within Discord's 6,000 total
    chunks = []
    remaining = answer.strip()
    while remaining:
        if len(remaining) <= limit:
            chunks.append(remaining)
            break
        cut = remaining.rfind("\n\n", 0, limit)
        if cut < limit // 2:
            cut = remaining.rfind(" ", 0, limit)
        if cut < limit // 2:
            cut = limit
        chunks.append(remaining[:cut].rstrip())
        remaining = remaining[cut:].lstrip()
    if not chunks:
        chunks = [""]

    pages = []
    for index, chunk in enumerate(chunks, start=1):
        page_entry = dict(entry)
        page_entry["answer"] = chunk
        if index > 1:
            page_entry["title"] = f"{entry.get('title', key)} (continued {index}/{len(chunks)})"
            page_entry["images"] = []  # the image file is uploaded with page 1 only
        if index < len(chunks):
            page_entry["sources"] = []
            page_entry["related"] = []
        pages.append(build_embed(key, page_entry, method, score))
    return pages


async def send_embed_pages(destination, key: str, entry: dict, method: str = "semantic", score: Optional[float] = None, *, reply: bool = False, ephemeral: bool = False):
    """Deliver an answer without flooding the channel.

    Short answers are sent whole. Long field-guide chapters are delivered as one
    message: a private paginated guide for ephemeral slash-command replies, or a
    compact public card whose buttons open private copies for each member.
    """
    rendered = render_discord_markdown(str(entry.get("answer", "")))
    if len(rendered) > 3900:
        files = topic_image_files(entry)
        if hasattr(destination, "followup") and ephemeral:
            view = AcademyLearnPaginationView(key, 0)
            view.message = await destination.followup.send(
                embed=build_learning_page_embed(key, entry, 0), view=view, files=files, ephemeral=True, wait=True)
            return
        embed = build_topic_card_embed(key, entry, method, score)
        view = TopicCardView(key)
        if reply:
            view.message = await destination.reply(embed=embed, files=files, view=view, mention_author=False)
        elif hasattr(destination, "followup"):
            view.message = await destination.followup.send(embed=embed, files=files, view=view, ephemeral=ephemeral, wait=True)
        else:
            view.message = await destination.channel.send(embed=embed, files=files, view=view)
        return
    pages = build_embed_pages(key, entry, method, score)
    for index, embed in enumerate(pages):
        files = topic_image_files(entry) if index == 0 else []
        if index == 0 and reply:
            await destination.reply(embed=embed, files=files, mention_author=False)
        elif hasattr(destination, "followup"):
            await destination.followup.send(embed=embed, files=files, ephemeral=ephemeral)
        else:
            await destination.channel.send(embed=embed, files=files)



# Reading views stay live this long after the LAST click (discord.py restarts the timer on every
# interaction). Long field-guide pages take more than 5 minutes to read.
READING_VIEW_TIMEOUT = int(os.getenv("READING_VIEW_TIMEOUT_SECONDS", "1800"))
MENU_VIEW_TIMEOUT = int(os.getenv("MENU_VIEW_TIMEOUT_SECONDS", "900"))

TUTORIAL_PAGE_BUDGET = 3900  # Discord caps an embed at 6,000 characters in total; leave room for title, image, references, footer.
TUTORIAL_FIELDS_PER_PAGE = 20  # Discord allows 25 fields; leave room for metadata.


def _chunk_field_lines(name: str, lines: list[str], limit: int = 1000) -> list[tuple[str, str]]:
    """Split a list of lines into Discord field values without cutting a line."""
    fields: list[tuple[str, str]] = []
    current = ""
    for line in lines:
        line = str(line)
        if len(line) > limit:
            line = line[: limit - 1].rsplit(" ", 1)[0] + "…"
        addition = ("\n" if current else "") + line
        if current and len(current) + len(addition) > limit:
            fields.append((name if not fields else f"{name} (cont.)", current))
            current = line
        else:
            current += addition
    if current:
        fields.append((name if not fields else f"{name} (cont.)", current))
    return fields


def tutorial_fields(key: str, entry: dict) -> list[tuple[str, str]]:
    """Every tutorial section as (field name, value) pairs, in teaching order."""
    lesson = entry.get("tutorial")
    if not isinstance(lesson, dict):
        return []
    fields: list[tuple[str, str]] = [
        ("Level", str(lesson.get("level", "Self-paced"))[:200]),
        ("Estimated time", str(lesson.get("duration", "Self-paced"))[:200]),
    ]
    for field_name, field_key in (("Before you begin", "prerequisites"), ("What you need", "equipment")):
        values = lesson.get(field_key, [])
        if values:
            fields += _chunk_field_lines(field_name, [f"• {value}" for value in values])
    steps = lesson.get("steps", [])
    step_lines = []
    for index, step in enumerate(steps[:14], 1):
        if isinstance(step, dict):
            step_lines.append(f"**{index}. {step.get('title', f'Step {index}')}**\n{step.get('detail', '')}")
        else:
            step_lines.append(f"**{index}.** {step}")
    # Each step stays whole; long walkthroughs continue across fields and pages.
    part = 1
    current = ""
    for chunk in step_lines:
        chunk = chunk[:1000]
        addition = ("\n\n" if current else "") + chunk
        if current and len(current) + len(addition) > 1000:
            fields.append((f"Walkthrough (part {part})", current))
            part += 1
            current = chunk
        else:
            current += addition
    if current:
        fields.append((f"Walkthrough (part {part})", current))
    for field_name, field_key in (("Practice scenario", "practice_scenario"), ("Example exchange", "sample_exchange"),
                                  ("Verify the result", "verification"), ("Check your work", "assessment"),
                                  ("Answer key (tap to reveal)", "answer_key"),
                                  ("Safety and stop conditions", "safety_stop"), ("What to do next", "next_steps"),
                                  ("Worksheet", "worksheet")):
        value = lesson.get(field_key)
        if not value:
            continue
        if field_key == "answer_key" and isinstance(value, list):
            fields += _chunk_field_lines(field_name, [f"{n}. ||{item}||" for n, item in enumerate(value, 1)])
        elif field_key == "assessment" and isinstance(value, list):
            fields += _chunk_field_lines(field_name, [f"{n}. {item}" for n, item in enumerate(value, 1)])
        elif isinstance(value, list):
            fields += _chunk_field_lines(field_name, [f"• {item}" for item in value])
        elif isinstance(value, dict) and field_key == "practice_scenario":
            body = str(value.get("prompt", ""))
            expected = value.get("expected_output") or value.get("expected_outcome")
            if expected:
                body += "\n\n**Expected output:** " + str(expected)
            fields += _chunk_field_lines(field_name, body.split("\n"))
        elif isinstance(value, dict) and field_key == "worksheet":
            items = value.get("fields", [])
            fields += _chunk_field_lines(field_name, ["Complete these fields:"] + [f"• {item}" for item in items])
        elif isinstance(value, dict):
            fields += _chunk_field_lines(field_name, [f"**{name}:** {detail}" for name, detail in value.items()])
        else:
            fields += _chunk_field_lines(field_name, str(value).split("\n"))
    return fields


def paginate_tutorial_fields(fields: list[tuple[str, str]], objective_len: int = 0) -> list[list[tuple[str, str]]]:
    """Group tutorial fields into pages that fit Discord's per-embed totals."""
    pages: list[list[tuple[str, str]]] = []
    current: list[tuple[str, str]] = []
    used = objective_len
    for name, value in fields:
        size = len(name) + len(value)
        if current and (used + size > TUTORIAL_PAGE_BUDGET or len(current) >= TUTORIAL_FIELDS_PER_PAGE):
            pages.append(current)
            current, used = [], 0
        current.append((name, value))
        used += size
    if current:
        pages.append(current)
    return pages or [[]]


def tutorial_page_count(key: str, entry: dict) -> int:
    lesson = entry.get("tutorial")
    if not isinstance(lesson, dict):
        return 1
    objective = str(lesson.get("objective", ""))[:1500]
    return len(paginate_tutorial_fields(tutorial_fields(key, entry), len(objective)))


def build_tutorial_embed(key: str, entry: dict, page: int = 0):
    """Render a genuinely structured tutorial when one is authored; never relabel the overview as a tutorial.

    Long tutorials are split across pages so no embed exceeds Discord's 6,000-character total.
    """
    title = str(entry.get("title", key))[:220]
    lesson = entry.get("tutorial")
    total_pages = 1
    if not isinstance(lesson, dict):
        embed = discord.Embed(
            title=f"Guided tutorial: {title}"[:256],
            description=(
                "A dedicated step-by-step exercise has not been authored for this topic yet. "
                "The Learn button contains the current overview. We will not pretend that repeating "
                "that overview is a hands-on tutorial."
            ),
            color=discord.Color.orange(),
        )
        embed.add_field(name="Suggested next step", value="Ask Genius a specific practical question, or use the Resources button for reviewed learning material.", inline=False)
        page = 0
    else:
        objective = str(lesson.get("objective", "Follow the steps and complete the practice exercise."))[:1500]
        pages = paginate_tutorial_fields(tutorial_fields(key, entry), len(objective))
        total_pages = len(pages)
        page = max(0, min(page, total_pages - 1))
        suffix = f" • Part {page + 1}/{total_pages}" if total_pages > 1 else ""
        embed = discord.Embed(
            title=f"Tutorial: {title}{suffix}"[:256],
            description=objective if page == 0 else f"*Continued — {objective[:300]}*",
            color=discord.Color.green(),
        )
        for name, value in pages[page]:
            embed.add_field(name=name[:256], value=value[:1024], inline=name in {"Level", "Estimated time"})

    if page == total_pages - 1:
        embed.add_field(name="Learning subject", value=str(entry.get("category", "General"))[:256], inline=True)
        curated = find_curated_resources(str(entry.get("title", key)), topic_key=key)
        references = lesson.get("references", []) if isinstance(lesson, dict) else []
        if curated:
            lines = [f"• [{item['title']}]({item['url']}) — {item['publisher']} ({item.get('link_status', 'not checked').replace('_', ' ')})" for item in curated[:3]]
            embed.add_field(name="Further study", value="\n".join(lines)[:1000], inline=False)
        elif references or entry.get("sources"):
            lines = [f"• {url}" for url in (references or entry.get("sources", []))[:4]]
            embed.add_field(name="Primary references", value="\n".join(lines)[:1000], inline=False)
    if page == 0:
        add_topic_image(embed, entry)
    footer = "Training material only • link presence does not imply content endorsement • follow local procedures"
    if total_pages > 1:
        footer = f"Tutorial page {page + 1} of {total_pages} • " + footer
    embed.set_footer(text=footer)
    apply_disclaimer(embed, entry.get("category", ""))
    return embed


def load_curated_resources():
    """Load curated learning resources; never infer content-review status from link reachability."""
    global curated_resources
    if not RESOURCE_FILE.exists():
        curated_resources = []
        return curated_resources
    with RESOURCE_FILE.open("r", encoding="utf-8") as handle:
        candidate = json.load(handle)
    if not isinstance(candidate, dict) or not isinstance(candidate.get("resources"), list):
        raise ValueError("curated_resources.json must contain a resources list.")
    seen_ids = set()
    seen_urls = set()
    for item in candidate["resources"]:
        if not isinstance(item, dict):
            raise ValueError("Invalid curated resource record.")
        for field in ("id", "title", "subject", "url", "publisher", "resource_type", "trust_level", "link_status", "content_review_status"):
            if not isinstance(item.get(field), str) or not item[field].strip():
                raise ValueError(f"Curated resource missing {field}.")
        resource_id = item["id"].strip()
        url = item["url"].strip()
        if resource_id.casefold() in seen_ids or url in seen_urls:
            raise ValueError(f"Duplicate curated resource ID or URL: {resource_id}")
        if not url.startswith("https://") or any(ch.isspace() for ch in url):
            raise ValueError(f"Curated resource URL must be a clean HTTPS URL: {resource_id}")
        if item["content_review_status"] not in {"not_reviewed", "reviewed", "needs_update", "rejected"}:
            raise ValueError(f"Invalid content review status for {resource_id}")
        if item["link_status"] not in {"working", "inconclusive", "broken", "search_result_verified", "not_checked"}:
            raise ValueError(f"Invalid link status for {resource_id}")
        topics = item.get("topics", [])
        if not isinstance(topics, list) or not all(isinstance(tag, str) and tag.strip() for tag in topics):
            raise ValueError(f"Invalid topic tags for {resource_id}")
        if len(set(topics)) != len(topics):
            raise ValueError(f"Duplicate topic tags for {resource_id}")
        unknown_topics = [tag for tag in topics if tag not in genius_db]
        if unknown_topics:
            raise ValueError(f"Curated resource has unknown topic tags: {resource_id}: {unknown_topics}")
        # A resource cannot be marked reviewed without an auditable reviewer/date.
        if item["content_review_status"] == "reviewed":
            if not item.get("content_reviewed_on") or not item.get("reviewed_by"):
                raise ValueError(f"Reviewed resource requires content_reviewed_on and reviewed_by: {resource_id}")
        seen_ids.add(resource_id.casefold())
        seen_urls.add(url)
    curated_resources = candidate["resources"]
    return curated_resources


def load_academy_guides():
    """Load and validate one substantial subject guide for every Academy menu category."""
    global academy_guides
    if not ACADEMY_GUIDES_FILE.exists():
        raise FileNotFoundError("academy_guides.json is required for the Academy subject-guide feature.")
    with ACADEMY_GUIDES_FILE.open("r", encoding="utf-8") as handle:
        candidate = json.load(handle)
    if not isinstance(candidate, dict) or not isinstance(candidate.get("guides"), list):
        raise ValueError("academy_guides.json must contain a guides list.")
    validated = {}
    for guide in candidate["guides"]:
        if not isinstance(guide, dict):
            raise ValueError("Invalid Academy guide record.")
        category = str(guide.get("category", "")).strip()
        title = str(guide.get("title", "")).strip()
        content = str(guide.get("content", "")).strip()
        if not category or not title or len(content) < 2000:
            raise ValueError(f"Academy guide is missing required content: {category or 'unknown category'}")
        if category in validated:
            raise ValueError(f"Duplicate Academy guide category: {category}")
        sources = guide.get("sources", [])
        if not isinstance(sources, list) or any(not isinstance(url, str) or not url.startswith("https://") for url in sources):
            raise ValueError(f"Invalid Academy guide sources: {category}")
        course_records = guide.get("university_courses", [])
        if not isinstance(course_records, list):
            raise ValueError(f"Invalid university course list: {category}")
        for course in course_records:
            if not isinstance(course, dict) or not str(course.get("url", "")).startswith("https://"):
                raise ValueError(f"Invalid university course record: {category}")
        topic_keys = guide.get("topics", [])
        if not isinstance(topic_keys, list) or any(not isinstance(item, dict) or item.get("key") not in genius_db for item in topic_keys):
            raise ValueError(f"Invalid or unknown topic mapping in Academy guide: {category}")
        validated[category] = guide
    # Validate the complete source guide catalog, including the hidden Bot / Deployment
    # guide. That category is intentionally excluded from member-facing Academy menus,
    # but its guide remains part of the maintained internal knowledge catalog.
    expected = {
        (str(entry.get("category", "General")).strip().split("/")[0].strip()
         if "/" in str(entry.get("category", "General"))
         else str(entry.get("category", "General")).strip() or "General")
        for entry in genius_db.values()
    }
    actual = set(validated)
    if expected != actual:
        missing = sorted(expected - actual)
        extra = sorted(actual - expected)
        raise ValueError(f"Academy guide coverage mismatch; missing={missing}, extra={extra}")
    academy_guides = validated
    return academy_guides


RESOURCE_MATCH_STOP_WORDS = LEXICAL_STOP_WORDS | {
    "control", "security", "guide", "guidance", "learning", "learn", "tutorial",
    "resource", "resources", "basics", "basic", "introduction", "intro",
}


def find_curated_resources(query: str, limit: int = 6, topic_key: str | None = None):
    """Return only resources with an explicit topic-tag match or strong content-title match.

    Publisher names are deliberately excluded: generic words in an organization's name
    must never make an unrelated resource appear relevant.
    """
    raw_query = normalize_text(query).replace(" ", "-")
    query_terms = set(normalize_text(query).split()) - RESOURCE_MATCH_STOP_WORDS
    ranked = []
    for item in curated_resources:
        # Never recommend a confirmed broken link or content explicitly flagged
        # for replacement. Inconclusive/blocked links remain visible with their
        # status so a web-retrieval block is not misreported as a dead page.
        if item.get("link_status") == "broken" or item.get("content_review_status") in {"needs_update", "rejected"}:
            continue
        tags = {normalize_text(str(tag)).replace(" ", "-") for tag in item.get("topics", [])}
        # When a concrete KB topic is selected, tags are the only allowed route.
        # Do not fall back to fuzzy title overlap: that is how unrelated resources
        # can leak into an otherwise correctly selected lesson.
        if topic_key:
            if topic_key.casefold() in tags:
                ranked.append((100, item))
            continue
        if raw_query in tags:
            ranked.append((100, item))
            continue
        content_text = normalize_text(" ".join([
            item.get("title", ""), item.get("subject", ""),
        ]))
        content_terms = set(content_text.split()) - RESOURCE_MATCH_STOP_WORDS
        overlap = len(query_terms & content_terms)
        # Require at least two distinctive shared terms and substantial query coverage.
        if len(query_terms) >= 2 and overlap >= 2 and overlap / len(query_terms) >= 0.6:
            ranked.append((overlap, item))
    ranked.sort(key=lambda pair: (-pair[0], pair[1].get("title", "")))
    return [item for _, item in ranked[:limit]]


# ============================================================
# INTERACTIVE LEARNING NAVIGATION
# ============================================================

def academy_category_groups():
    """Group detailed KB categories into a manageable top-level menu."""
    groups = defaultdict(list)
    for key, entry in genius_db.items():
        if is_internal_topic(key, entry):
            continue
        category = str(entry.get("category", "General")).strip() or "General"
        group = category.split("/")[0].strip() if "/" in category else category
        groups[group].append(key)
    return {name: sorted(keys, key=lambda k: str(genius_db[k].get("title", k)).casefold())
            for name, keys in sorted(groups.items(), key=lambda pair: pair[0].casefold())}


class AcademyTopicSelect(discord.ui.Select):
    def __init__(self, category: str, keys: list[str], page: int):
        self.category = category
        self.keys = keys
        self.page = page
        start = page * 25
        page_keys = keys[start:start + 25]
        options = [discord.SelectOption(
            label=str(genius_db[key].get("title", key))[:100],
            value=key,
            description=str(genius_db[key].get("summary", "Open this learning topic"))[:100],
        ) for key in page_keys]
        super().__init__(placeholder="Choose a topic to learn…", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        key = resolve_topic_key(self.values[0])
        entry = genius_db.get(key)
        if not entry:
            await interaction.response.send_message("That topic is no longer available. Run `/academy` again.", ephemeral=True)
            return
        embed = discord.Embed(
            title=str(entry.get("title", key))[:256],
            description=str(entry.get("summary", "Choose how you would like to study this topic."))[:4000],
            color=discord.Color.blurple(),
        )
        embed.add_field(name="Category", value=str(entry.get("category", "General"))[:256], inline=True)
        embed.add_field(name="Next step", value="Choose a lesson, tutorial, or resources below.", inline=False)
        await interaction.response.edit_message(embed=embed, view=AcademyActionView(key))


class AcademyTopicView(discord.ui.View):
    def __init__(self, category: str, keys: list[str], page: int = 0):
        super().__init__(timeout=MENU_VIEW_TIMEOUT)
        self.category = category
        self.keys = keys
        self.page = page
        self.add_item(AcademyTopicSelect(category, keys, page))
        if category in academy_guides:
            guide_button = discord.ui.Button(label="Subject Guide", style=discord.ButtonStyle.success, emoji="📘")
            guide_button.callback = self.open_subject_guide
            self.add_item(guide_button)
        pages = max(1, (len(keys) + 24) // 25)
        if pages > 1:
            previous = discord.ui.Button(label="Previous", style=discord.ButtonStyle.secondary, disabled=page == 0)
            next_button = discord.ui.Button(label="Next", style=discord.ButtonStyle.secondary, disabled=page >= pages - 1)
            previous.callback = self.go_previous
            next_button.callback = self.go_next
            self.add_item(previous)
            self.add_item(next_button)

    async def open_subject_guide(self, interaction: discord.Interaction):
        guide = academy_guides.get(self.category)
        if not guide:
            await interaction.response.send_message("A subject guide is not available for this category yet.", ephemeral=True)
            return
        view = AcademyGuidePaginationView(self.category, 0)
        await interaction.response.edit_message(
            content=f"**{self.category} — Subject Guide**",
            embed=build_academy_guide_embed(self.category, 0),
            view=view,
        )
        view.message = await interaction.original_response()

    async def _change_page(self, interaction: discord.Interaction, page: int):
        pages = max(1, (len(self.keys) + 24) // 25)
        page = max(0, min(page, pages - 1))
        await interaction.response.edit_message(
            content=f"**{self.category}** — choose a topic (page {page + 1} of {pages}).",
            view=AcademyTopicView(self.category, self.keys, page),
        )

    async def go_previous(self, interaction: discord.Interaction):
        await self._change_page(interaction, self.page - 1)

    async def go_next(self, interaction: discord.Interaction):
        await self._change_page(interaction, self.page + 1)


def build_academy_guide_embed(category: str, page: int = 0):
    guide = academy_guides.get(category, {})
    pages = split_learning_answer(guide.get("content", ""), limit=2800)
    page = max(0, min(page, len(pages) - 1))
    title = str(guide.get("title", category))[:190]
    embed = discord.Embed(
        title=f"Subject Guide: {title} • Part {page + 1}/{len(pages)}"[:256],
        description=pages[page],
        color=discord.Color.dark_teal(),
    )
    if page == 0:
        topics = guide.get("topics", [])
        embed.add_field(name="Topics in this subject", value=str(len(topics)), inline=True)
        embed.add_field(name="Academic resources", value=str(len(guide.get("university_courses", []))), inline=True)
    if page == len(pages) - 1:
        courses = guide.get("university_courses", [])
        if courses:
            lines = [f"• [{item['title']}]({item['url']}) — {item.get('note', '')}" for item in courses[:3]]
            embed.add_field(name="University and academic courses", value="\n".join(lines)[:1000], inline=False)
        sources = guide.get("sources", [])
        if sources:
            embed.add_field(name="Primary and specialist references", value="\n".join(f"• {url}" for url in sources[:5])[:1000], inline=False)
    embed.set_footer(text=f"Genius Academy subject guide • Page {page + 1} of {len(pages)} • University links are supplementary learning material")
    apply_disclaimer(embed, category)
    return embed


class AcademyGuidePaginationView(discord.ui.View):
    def __init__(self, category: str, page: int = 0):
        super().__init__(timeout=READING_VIEW_TIMEOUT)
        self.message = None
        self.category = category
        guide = academy_guides.get(category, {})
        self.pages = split_learning_answer(guide.get("content", ""), limit=2800)
        self.page = max(0, min(page, len(self.pages) - 1))
        self.previous_button.disabled = self.page == 0
        self.next_button.disabled = self.page >= len(self.pages) - 1

    async def on_timeout(self):
        for child in self.children:
            if hasattr(child, "disabled"):
                child.disabled = True
        if self.message:
            try:
                await self.message.edit(view=self)
            except (discord.NotFound, discord.HTTPException):
                pass

    async def _show(self, interaction: discord.Interaction, page: int):
        if self.category not in academy_guides:
            await interaction.response.send_message("That subject guide is no longer available. Run `/academy` again.", ephemeral=True)
            return
        page = max(0, min(page, len(self.pages) - 1))
        view = AcademyGuidePaginationView(self.category, page)
        await interaction.response.edit_message(
            embed=build_academy_guide_embed(self.category, page),
            view=view,
        )
        view.message = await interaction.original_response()

    @discord.ui.button(label="Previous part", style=discord.ButtonStyle.secondary, disabled=True)
    async def previous_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._show(interaction, self.page - 1)

    @discord.ui.button(label="Next part", style=discord.ButtonStyle.primary)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._show(interaction, self.page + 1)

    @discord.ui.button(label="Browse topics", style=discord.ButtonStyle.success, emoji="📚")
    async def browse_topics_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        groups = academy_category_groups()
        keys = groups.get(self.category, [])
        pages = max(1, (len(keys) + 24) // 25)
        await interaction.response.edit_message(
            content=f"**{self.category}** — choose a topic (page 1 of {pages}).",
            embed=None,
            view=AcademyTopicView(self.category, keys, 0),
        )


class AcademyCategorySelect(discord.ui.Select):
    def __init__(self, groups: dict, page: int = 0):
        self.groups = groups
        self.page = page
        # Discord select menus accept at most 25 options. The knowledge base
        # can grow beyond that, so subject areas use the same bounded paging
        # approach as the topic menu.
        page_groups = list(groups.items())[page * 25:(page + 1) * 25]
        options = [discord.SelectOption(
            label=name[:100], value=name,
            description=f"{len(keys)} learning topics"[:100],
        ) for name, keys in page_groups]
        super().__init__(placeholder="Choose a subject area…", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        category = self.values[0]
        keys = self.groups.get(category, [])
        pages = max(1, (len(keys) + 24) // 25)
        await interaction.response.edit_message(
            content=f"**{category}** — choose a topic (page 1 of {pages}).",
            embed=None,
            view=AcademyTopicView(category, keys),
        )


class AcademyCategoryView(discord.ui.View):
    def __init__(self, groups: dict | None = None, page: int = 0):
        super().__init__(timeout=MENU_VIEW_TIMEOUT)
        self.groups = groups if groups is not None else academy_category_groups()
        self.page = max(0, page)
        self.pages = max(1, (len(self.groups) + 24) // 25)
        self.page = min(self.page, self.pages - 1)
        self.add_item(AcademyCategorySelect(self.groups, self.page))
        if self.pages > 1:
            previous = discord.ui.Button(
                label="Previous subjects", style=discord.ButtonStyle.secondary,
                disabled=self.page == 0,
            )
            next_button = discord.ui.Button(
                label="More subjects", style=discord.ButtonStyle.secondary,
                disabled=self.page >= self.pages - 1,
            )
            previous.callback = self.go_previous
            next_button.callback = self.go_next
            self.add_item(previous)
            self.add_item(next_button)

    async def _change_page(self, interaction: discord.Interaction, page: int):
        page = max(0, min(page, self.pages - 1))
        await interaction.response.edit_message(
            content=f"**Genius Academy** — choose a subject area (page {page + 1} of {self.pages}).",
            embed=None,
            view=AcademyCategoryView(self.groups, page),
        )

    async def go_previous(self, interaction: discord.Interaction):
        await self._change_page(interaction, self.page - 1)

    async def go_next(self, interaction: discord.Interaction):
        await self._change_page(interaction, self.page + 1)


class AcademyRelatedSelect(discord.ui.Select):
    def __init__(self, current_key: str):
        entry = genius_db.get(current_key, {})
        related = [key for key in entry.get("related", []) if key in genius_db and key != current_key
                   and not is_internal_topic(key, genius_db[key])][:25]
        options = [discord.SelectOption(
            label=str(genius_db[key].get("title", key))[:100],
            value=key,
            description=str(genius_db[key].get("summary", "Open this related topic"))[:100],
        ) for key in related]
        super().__init__(placeholder="Explore a related topic…", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        key = resolve_topic_key(self.values[0])
        entry = genius_db.get(key)
        if not entry:
            await interaction.response.send_message("That related topic is no longer available. Run `/academy` again.", ephemeral=True)
            return
        embed = discord.Embed(
            title=str(entry.get("title", key))[:256],
            description=str(entry.get("summary", "Choose how you would like to study this topic."))[:4000],
            color=discord.Color.blurple(),
        )
        embed.add_field(name="Category", value=str(entry.get("category", "General"))[:256], inline=True)
        embed.add_field(name="Next step", value="Choose a lesson, tutorial, or resources below.", inline=False)
        await interaction.response.edit_message(embed=embed, view=AcademyActionView(key))



def split_learning_answer(answer: str, limit: int = 3000) -> list[str]:
    """Render Discord-safe text, then split long lessons at paragraph boundaries."""
    answer = render_discord_markdown(str(answer))
    paragraphs = [part.strip() for part in answer.split("\n\n") if part.strip()]
    pages: list[str] = []
    current = ""
    for paragraph in paragraphs:
        while len(paragraph) > limit:
            if current:
                pages.append(current)
                current = ""
            cut = paragraph.rfind(" ", 0, limit)
            if cut < 1:
                cut = limit
            pages.append(paragraph[:cut].strip())
            paragraph = paragraph[cut:].strip()
        addition = ("\n\n" if current else "") + paragraph
        if len(current) + len(addition) > limit:
            if current:
                pages.append(current)
            current = paragraph
        else:
            current += addition
    if current:
        pages.append(current)
    return pages or ["No learning content is available for this topic yet."]


# Remote topic images that go through a redirect (Wikimedia "Special:FilePath" links) are
# resolved once at startup to the direct upload.wikimedia.org file, because Discord does not
# reliably follow redirects for embed images. None = the image is gone (404), so it is skipped.
resolved_image_urls: dict[str, Optional[str]] = {}
IMAGE_FETCH_HEADERS = {"User-Agent": "GeniusBot/1.0 (Discord knowledge bot; github.com/punkgenius84)"}


def remote_topic_image_urls() -> list[str]:
    urls = []
    for entry in genius_db.values():
        images = entry.get("images") if isinstance(entry, dict) else None
        if isinstance(images, list) and images and isinstance(images[0], dict):
            url = images[0].get("url")
            if isinstance(url, str) and url.startswith("https://") and url not in urls:
                urls.append(url)
    return urls


async def resolve_remote_images(urls: Optional[list[str]] = None, *, timeout: float = 20.0) -> dict[str, str]:
    """Follow each remote image link once. Returns {url: status note} for /genius-check."""
    import aiohttp

    report: dict[str, str] = {}
    client_timeout = aiohttp.ClientTimeout(total=timeout)
    async with aiohttp.ClientSession(timeout=client_timeout, headers=IMAGE_FETCH_HEADERS) as session:
        for url in urls if urls is not None else remote_topic_image_urls():
            try:
                async with session.get(url, allow_redirects=True) as response:
                    kind = response.headers.get("Content-Type", "")
                    final = str(response.url)
                    if response.status == 200 and kind.startswith("image/"):
                        resolved_image_urls[url] = final if final.startswith("https://") else url
                        size = response.headers.get("Content-Length")
                        report[url] = f"OK ({kind}{', ' + str(round(int(size) / 1e6, 1)) + ' MB' if size and size.isdigit() else ''})"
                    elif response.status in (404, 410):
                        resolved_image_urls[url] = None
                        report[url] = f"MISSING (HTTP {response.status}), image hidden"
                    else:
                        report[url] = f"HTTP {response.status} {kind or ''}".strip() + ", left as is"
            except Exception as exc:  # network trouble: keep the original link
                report[url] = f"could not check ({type(exc).__name__}), left as is"
    return report


def topic_image_files(entry: dict):
    """Return a fresh Discord file for a topic's explicitly curated local image."""
    images = entry.get("images", [])
    if not isinstance(images, list) or not images or not isinstance(images[0], dict):
        return []
    relative = images[0].get("attachment")
    if not isinstance(relative, str) or not relative.strip():
        return []
    path = (BASE_DIR / relative).resolve()
    try:
        path.relative_to(BASE_DIR.resolve())
    except ValueError:
        return []
    if not path.is_file():
        return []
    return [discord.File(str(path), filename=path.name)]


def topic_download_files(entry: dict):
    """Fresh Discord files for a topic's reference downloads (templates, worksheets)."""
    files = []
    for download in entry.get("downloads", [])[:5]:
        path = (BASE_DIR / str(download.get("path", ""))).resolve()
        try:
            path.relative_to(BASE_DIR.resolve())
        except ValueError:
            continue
        if path.is_file():
            files.append(discord.File(str(path), filename=path.name))
    return files


def add_topic_image(embed: discord.Embed, entry: dict):
    """Attach only imagery explicitly curated on this exact topic record."""
    images = entry.get("images", [])
    if not isinstance(images, list) or not images or not isinstance(images[0], dict):
        return embed
    image = images[0]
    caption = str(image.get("caption", "")).strip()
    alt = str(image.get("alt", "")).strip()
    attachment = image.get("attachment")
    if isinstance(attachment, str) and attachment.strip():
        path = (BASE_DIR / attachment).resolve()
        try:
            path.relative_to(BASE_DIR.resolve())
        except ValueError:
            return embed
        if not path.is_file():
            return embed
        embed.set_image(url=f"attachment://{path.name}")
    else:
        url = image.get("url", "")
        source = image.get("source", "")
        if not (isinstance(url, str) and url.startswith("https://")
                and isinstance(source, str) and source.startswith("https://")):
            return embed
        url = resolved_image_urls.get(url, url)
        if url is None:  # the remote image is gone; show no broken-image box
            return embed
        embed.set_image(url=url)
    note = caption or alt or "Instructional reference image."
    if alt and alt.casefold() != note.casefold():
        note += f"\n{alt}"
    credit = str(image.get("credit", "")).strip()
    license_name = str(image.get("license", "")).strip()
    attribution = " — ".join(part for part in (credit, license_name) if part)
    if attribution:
        note += f"\nCredit/license: {attribution}"
    source = image.get("source", "")
    if isinstance(source, str) and source.startswith("https://") and not attachment:
        note += f"\n[Image source]({source})"
    embed.add_field(name="Topic image", value=note[:1000], inline=False)
    return embed


def build_learning_page_embed(key: str, entry: dict, page: int = 0):
    pages = split_learning_answer(entry.get("answer", ""))
    page = max(0, min(page, len(pages) - 1))
    title = str(entry.get("title", key))[:210]
    embed = discord.Embed(
        title=f"Learn: {title} • Part {page + 1}/{len(pages)}"[:256],
        description=pages[page],
        color=discord.Color.blurple(),
    )
    if page == 0:
        embed.add_field(name="Category", value=str(entry.get("category", "General"))[:256], inline=True)
        add_topic_image(embed, entry)
    if page == len(pages) - 1:
        sources = entry.get("sources", [])
        if sources:
            lines = [f"• {url}" for url in sources[:4]]
            embed.add_field(name="Sources", value="\n".join(lines)[:1000], inline=False)
        related = [genius_db[item].get("title", item) for item in entry.get("related", [])
                   if item in genius_db and item != key and not is_internal_topic(item, genius_db[item])]
        if related:
            embed.add_field(name="Related topics", value=", ".join(str(item) for item in related[:6])[:1000], inline=False)
    embed.set_footer(text=f"Learning material • Page {page + 1} of {len(pages)} • Use the Academy tutorial button for a guided exercise")
    apply_disclaimer(embed, entry.get("category", ""))
    return embed


def learning_sections(entry: dict) -> list[tuple[str, int]]:
    """Map each `##` chapter heading to the Learn page that contains it."""
    sections: list[tuple[str, int]] = []
    for page_index, page_text in enumerate(split_learning_answer(entry.get("answer", ""))):
        for line in page_text.splitlines():
            stripped = line.strip()
            if stripped.startswith("## ") and not stripped.startswith("### "):
                heading = stripped[3:].strip().strip("*").strip()
                if heading:
                    sections.append((heading, page_index))
    return sections


class LearnSectionSelect(discord.ui.Select):
    def __init__(self, key: str, sections: list[tuple[str, int]], current_page: int):
        self.key = key
        options = []
        for index, (heading, page_index) in enumerate(sections[:25]):
            options.append(discord.SelectOption(
                label=heading[:100],
                value=f"{index}:{page_index}",
                description=f"Part {page_index + 1}",
                default=False,
            ))
        super().__init__(placeholder="Jump to a section…", min_values=1, max_values=1, options=options, row=1)

    async def callback(self, interaction: discord.Interaction):
        page = int(self.values[0].split(":", 1)[1])
        view = self.view
        if isinstance(view, AcademyLearnPaginationView):
            await view._show(interaction, page)


class AcademyLearnPaginationView(discord.ui.View):
    def __init__(self, key: str, page: int = 0):
        super().__init__(timeout=READING_VIEW_TIMEOUT)
        self.message = None
        self.key = key
        entry = genius_db.get(key, {})
        self.pages = split_learning_answer(entry.get("answer", ""))
        self.page = max(0, min(page, len(self.pages) - 1))
        self.previous_button.disabled = self.page == 0
        self.next_button.disabled = self.page >= len(self.pages) - 1
        sections = learning_sections(entry)
        if len(sections) >= 2:
            self.add_item(LearnSectionSelect(key, sections, self.page))

    async def on_timeout(self):
        for child in self.children:
            if hasattr(child, "disabled"):
                child.disabled = True
        if self.message:
            try:
                await self.message.edit(view=self)
            except (discord.NotFound, discord.HTTPException):
                pass

    async def _show(self, interaction: discord.Interaction, page: int):
        entry = get_topic(self.key)
        if not entry:
            await interaction.response.send_message("That topic is no longer available. Run `/academy` again.", ephemeral=True)
            return
        view = AcademyLearnPaginationView(self.key, page)
        await interaction.response.edit_message(
            embed=build_learning_page_embed(self.key, entry, page),
            view=view,
            attachments=topic_image_files(entry) if page == 0 else [],
        )
        view.message = await interaction.original_response()

    @discord.ui.button(label="Previous part", style=discord.ButtonStyle.secondary, disabled=True)
    async def previous_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._show(interaction, self.page - 1)

    @discord.ui.button(label="Next part", style=discord.ButtonStyle.primary)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._show(interaction, self.page + 1)

    @discord.ui.button(label="Tutorial", style=discord.ButtonStyle.success, emoji="🧭")
    async def tutorial_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        entry = get_topic(self.key)
        if not entry:
            await interaction.response.send_message("That topic is no longer available. Run `/academy` again.", ephemeral=True)
            return
        view = AcademyTutorialView(self.key, 0)
        await interaction.response.edit_message(
            embed=build_tutorial_embed(self.key, entry, 0),
            view=view,
            attachments=topic_image_files(entry),
        )
        view.message = await interaction.original_response()

    @discord.ui.button(label="Back to lesson options", style=discord.ButtonStyle.secondary)
    async def back_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        entry = get_topic(self.key)
        if not entry:
            await interaction.response.send_message("That topic is no longer available. Run `/academy` again.", ephemeral=True)
            return
        await interaction.response.edit_message(embed=topic_overview_embed(self.key, entry), view=AcademyActionView(self.key), attachments=[])


def build_resources_embed(key: str, entry: dict) -> discord.Embed:
    curated = find_curated_resources(str(entry.get("title", key)), topic_key=key)
    lines = []
    for url in entry.get("sources", [])[:6]:
        lines.append(f"• {url}")
    for item in curated[:5]:
        lines.append(f"• [{item['title']}]({item['url']}) — {item['publisher']} · link: {item.get('link_status', 'not checked').replace('_', ' ')} · material: {item.get('content_review_status', 'not_reviewed').replace('_', ' ')}")
    embed = discord.Embed(title=f"Resources: {entry.get('title', key)}"[:256], description="\n".join(lines)[:4000] if lines else "No learning links are attached to this topic yet.", color=discord.Color.blurple())
    downloads = entry.get("downloads", [])
    if downloads:
        embed.add_field(name="Downloads (attached below)", value="\n".join(f"📎 **{d['title']}** — {d.get('description', '')}".strip(" —") for d in downloads)[:1000], inline=False)
    embed.set_footer(text="A listed link is not automatically reviewed or endorsed. Verify current guidance before acting.")
    return embed


def chapter_fast_path(entry: dict, limit: int = 1800) -> str:
    """Return the chapter's opening quick-start block (the '> Fast path' box) when present."""
    answer = str(entry.get("answer", ""))
    quoted = [line for line in answer.splitlines() if line.startswith(">")]
    if quoted:
        text = "\n".join(quoted)
    else:
        blocks = [block for block in answer.split("\n\n") if block.strip() and not block.lstrip().startswith("# ")]
        text = blocks[0] if blocks else ""
    text = render_discord_markdown(text)
    if len(text) > limit:
        text = text[:limit].rsplit("\n", 1)[0] + "\n…"
    return text


def build_topic_card_embed(key: str, entry: dict, method: str = "semantic", score: Optional[float] = None) -> discord.Embed:
    """Compact public answer card for long chapters; the full guide opens privately per member."""
    summary = str(entry.get("summary", "")).strip()
    fast = chapter_fast_path(entry)
    description = summary + ("\n\n" + fast if fast else "")
    embed = discord.Embed(title=str(entry.get("title", key))[:256], description=description[:4000], color=discord.Color.blurple())
    embed.add_field(name="Category", value=str(entry.get("category", "General"))[:256], inline=True)
    embed.add_field(name="Full field guide", value=f"{len(split_learning_answer(entry.get('answer', '')))} parts • tap **Read the full guide** below (only you will see it)", inline=True)
    add_topic_image(embed, entry)
    if method == "exact":
        embed.set_footer(text="Exact topic/title match • verify current details where applicable")
    elif method == "semantic" and score is not None:
        embed.set_footer(text=f"Genius semantic match • similarity {score:.2f}; not a factual confidence score")
    else:
        embed.set_footer(text="Genius keyword match • verify current rules/details for high-stakes decisions")
    apply_disclaimer(embed, entry.get("category", ""))
    return embed


class TopicCardView(discord.ui.View):
    """Buttons on a public answer card. Each opens a private (ephemeral) copy for the member who taps it."""

    def __init__(self, key: str):
        super().__init__(timeout=3600)
        self.key = key
        self.message = None

    async def on_timeout(self):
        for child in self.children:
            if hasattr(child, "disabled"):
                child.disabled = True
        if self.message:
            try:
                await self.message.edit(view=self)
            except (discord.NotFound, discord.HTTPException):
                pass

    @discord.ui.button(label="Read the full guide", style=discord.ButtonStyle.primary, emoji="📘")
    async def read_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        entry = get_topic(self.key)
        if not entry:
            await interaction.response.send_message("That topic is no longer available.", ephemeral=True)
            return
        view = AcademyLearnPaginationView(self.key, 0)
        await interaction.response.send_message(embed=build_learning_page_embed(self.key, entry, 0), view=view,
                                                files=topic_image_files(entry), ephemeral=True)
        view.message = await interaction.original_response()

    @discord.ui.button(label="Tutorial", style=discord.ButtonStyle.success, emoji="🧭")
    async def tutorial_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        entry = get_topic(self.key)
        if not entry:
            await interaction.response.send_message("That topic is no longer available.", ephemeral=True)
            return
        view = AcademyTutorialView(self.key, 0)
        await interaction.response.send_message(embed=build_tutorial_embed(self.key, entry, 0), view=view,
                                                files=topic_image_files(entry), ephemeral=True)
        view.message = await interaction.original_response()

    @discord.ui.button(label="Resources", style=discord.ButtonStyle.secondary, emoji="🔗")
    async def resources_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        entry = get_topic(self.key)
        if not entry:
            await interaction.response.send_message("That topic is no longer available.", ephemeral=True)
            return
        await interaction.response.send_message(embed=build_resources_embed(self.key, entry), files=topic_download_files(entry), ephemeral=True)


def topic_overview_embed(key: str, entry: dict) -> discord.Embed:
    embed = discord.Embed(title=str(entry.get("title", key))[:256], description=str(entry.get("summary", "Choose a learning option."))[:4000], color=discord.Color.blurple())
    embed.add_field(name="Category", value=str(entry.get("category", "General"))[:256], inline=True)
    embed.add_field(name="Next step", value="Choose a lesson, tutorial, or resources.", inline=False)
    return embed


class AcademyTutorialView(discord.ui.View):
    """Page through a long tutorial without exceeding Discord's embed limits."""

    def __init__(self, key: str, page: int = 0):
        super().__init__(timeout=READING_VIEW_TIMEOUT)
        self.message = None
        self.key = key
        entry = genius_db.get(key, {})
        self.total = tutorial_page_count(key, entry)
        self.page = max(0, min(page, self.total - 1))
        self.previous_button.disabled = self.page == 0
        self.next_button.disabled = self.page >= self.total - 1

    async def on_timeout(self):
        for child in self.children:
            if hasattr(child, "disabled"):
                child.disabled = True
        if self.message:
            try:
                await self.message.edit(view=self)
            except (discord.NotFound, discord.HTTPException):
                pass

    async def _show(self, interaction: discord.Interaction, page: int):
        entry = get_topic(self.key)
        if not entry:
            await interaction.response.send_message("That topic is no longer available. Run `/academy` again.", ephemeral=True)
            return
        view = AcademyTutorialView(self.key, page)
        await interaction.response.edit_message(
            embed=build_tutorial_embed(self.key, entry, view.page),
            view=view,
            attachments=topic_image_files(entry) if view.page == 0 else [],
        )
        view.message = await interaction.original_response()

    @discord.ui.button(label="Previous", style=discord.ButtonStyle.secondary, disabled=True)
    async def previous_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._show(interaction, self.page - 1)

    @discord.ui.button(label="Next", style=discord.ButtonStyle.primary)
    async def next_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._show(interaction, self.page + 1)

    @discord.ui.button(label="Learn", style=discord.ButtonStyle.secondary, emoji="📘")
    async def learn_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        entry = get_topic(self.key)
        if not entry:
            await interaction.response.send_message("That topic is no longer available. Run `/academy` again.", ephemeral=True)
            return
        view = AcademyLearnPaginationView(self.key, 0)
        await interaction.response.edit_message(
            embed=build_learning_page_embed(self.key, entry, 0), view=view, attachments=topic_image_files(entry)
        )
        view.message = await interaction.original_response()

    @discord.ui.button(label="Back to lesson options", style=discord.ButtonStyle.secondary)
    async def back_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        entry = get_topic(self.key)
        if not entry:
            await interaction.response.send_message("That topic is no longer available. Run `/academy` again.", ephemeral=True)
            return
        await interaction.response.edit_message(embed=topic_overview_embed(self.key, entry), view=AcademyActionView(self.key), attachments=[])


class AcademyActionView(discord.ui.View):
    def __init__(self, key: str):
        super().__init__(timeout=READING_VIEW_TIMEOUT)
        self.key = key
        related = [item for item in genius_db.get(key, {}).get("related", []) if item in genius_db and item != key]
        if related:
            self.add_item(AcademyRelatedSelect(key))

    @discord.ui.button(label="Learn", style=discord.ButtonStyle.primary, emoji="📘")
    async def learn_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        entry = get_topic(self.key)
        if not entry:
            await interaction.response.send_message("That topic is no longer available. Run `/academy` again.", ephemeral=True)
            return
        embed = build_learning_page_embed(self.key, entry, 0)
        view = AcademyLearnPaginationView(self.key, 0)
        await interaction.response.edit_message(
            embed=embed, view=view, attachments=topic_image_files(entry)
        )
        view.message = await interaction.original_response()

    @discord.ui.button(label="Tutorial", style=discord.ButtonStyle.success, emoji="🧭")
    async def tutorial_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        entry = get_topic(self.key)
        if not entry:
            await interaction.response.send_message("That topic is no longer available. Run `/academy` again.", ephemeral=True)
            return
        embed = build_tutorial_embed(self.key, entry, 0)
        view = AcademyTutorialView(self.key, 0)
        await interaction.response.edit_message(embed=embed, view=view, attachments=topic_image_files(entry))
        view.message = await interaction.original_response()

    @discord.ui.button(label="Resources", style=discord.ButtonStyle.secondary, emoji="🔗")
    async def resources_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        entry = get_topic(self.key)
        if not entry:
            await interaction.response.send_message("That topic is no longer available. Run `/academy` again.", ephemeral=True)
            return
        embed = build_resources_embed(self.key, entry)
        await interaction.response.edit_message(embed=embed, view=self, attachments=topic_download_files(entry))

    @discord.ui.button(label="All subjects", style=discord.ButtonStyle.secondary, emoji="📚")
    async def all_subjects_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        groups = academy_category_groups()
        pages = max(1, (len(groups) + 24) // 25)
        await interaction.response.edit_message(
            content=f"**Genius Academy** — choose a subject area (page 1 of {pages}).",
            embed=None,
            view=AcademyCategoryView(groups, 0),
        )



# ============================================================
# COMMAND REGISTRATION
# ============================================================

class GeniusBot(commands.Bot):
    async def setup_hook(self):
        # Guild sync makes updated commands appear immediately in the configured server.
        if GUILD_ID <= 0:
            raise RuntimeError("DISCORD_GUILD_ID must be a positive server ID.")
        guild = discord.Object(id=GUILD_ID)
        self.tree.copy_global_to(guild=guild)
        # Persistent trivia buttons: answers on earlier posts keep working after a restart.
        self.add_view(TriviaAnswerView(4))
        synced = await self.tree.sync(guild=guild)
        print(f"[DISCORD] Synced {len(synced)} slash commands to guild {GUILD_ID}.")
        if any(trivia_ready(t) for t in TRIVIA_GAMES) and not trivia_scheduler.is_running():
            trivia_scheduler.start()

    async def on_ready(self):
        start_opentdb_download_if_needed()
        if not getattr(self, "_badge_roles_backfilled", False):
            self._badge_roles_backfilled = True
            task = asyncio.get_running_loop().create_task(backfill_badge_roles())
            _badge_role_tasks.add(task)
            task.add_done_callback(_badge_role_tasks.discard)
        if not getattr(self, "_images_resolved", False):
            self._images_resolved = True
            report = await resolve_remote_images()
            bad = {u: r for u, r in report.items() if not r.startswith("OK")}
            print(f"[IMAGES] {len(report) - len(bad)}/{len(report)} remote topic images OK"
                  + ("".join(f"\n[IMAGES] {r}: {u}" for u, r in bad.items()) if bad else ""))
        print(f"[AI] {'ON' if ai_ready() else 'OFF'}"
              + (f" | chain: {' -> '.join(slot.name for slot in ai_engine.slots)}" if ai_ready() else
                 " (set GEMINI_API_KEY and/or GROQ_API_KEY in .env to turn on AI answers)"))
        print(f"Logged in as {self.user} — {len(genius_db)} Genius Bot knowledge topics loaded. "
              f"Passive replies: {'enabled' if AUTO_REPLY_ENABLED else 'disabled'}.")
        alert_channel = bot.get_channel(SECURITY_ALERT_CHANNEL_ID) if SECURITY_ALERT_CHANNEL_ID else None
        print(f"[SECURITY] Monitor: {'ON' if SECURITY_MONITOR_ENABLED else 'OFF'} | "
              f"delete secrets: {'yes' if SECURITY_DELETE_SECRETS else 'no'} | "
              f"public warnings: {'yes' if SECURITY_PUBLIC_WARNINGS else 'no'} | "
              f"delete solicitations: {'yes' if SECURITY_DELETE_SOLICITATIONS else 'no'} | "
              f"DM authors: {'yes' if SECURITY_DM_AUTHORS else 'no'} | "
              f"moderators exempt from warnings: {'yes' if SECURITY_EXEMPT_MODERATORS else 'no'} | "
              f"alert channel: {('#' + alert_channel.name) if alert_channel else ('NOT FOUND (' + str(SECURITY_ALERT_CHANNEL_ID) + ')' if SECURITY_ALERT_CHANNEL_ID else 'not set')}")


bot = GeniusBot(command_prefix="!", intents=intents,
                 allowed_mentions=discord.AllowedMentions.none())  # bot output never pings anyone


EXPIRED_BUTTON_GRACE_SECONDS = 2.2


@bot.listen("on_interaction")
async def answer_expired_buttons(interaction: discord.Interaction):
    """Give a clear message instead of Discord's "This interaction failed" when a menu has expired.

    Live views answer within milliseconds. If a button/select click is still unanswered after a short
    grace period, no view is listening any more (it timed out or the bot restarted), so say so.
    """
    if interaction.type != discord.InteractionType.component:
        return
    await asyncio.sleep(EXPIRED_BUTTON_GRACE_SECONDS)
    if interaction.response.is_done():
        return
    try:
        await interaction.response.send_message(
            "⏳ This menu expired (menus close after a while idle, or when the bot restarts). "
            "Run `/academy` or `/genius` again to pick up where you left off.",
            ephemeral=True,
        )
    except (discord.InteractionResponded, discord.NotFound, discord.HTTPException):
        pass


# ============================================================
# /genius
# ============================================================

# ============================================================
# AI ANSWERS
# ============================================================

GENERAL_AI_NOTE = ("General AI answer, not from the Genius field guides. It can be wrong or out of date: "
                   "double-check before acting. Not financial, legal or medical advice.")


def ai_ready() -> bool:
    return AI_ENABLED and ai_engine.configured


def ai_context_matches(question: str, best: Optional[dict] = None, allow_internal: bool = False,
                       passive: bool = False) -> list[tuple[str, dict]]:
    """Chapters to hand the AI: the best match first, then close semantic or lexical neighbours."""
    picked: list[tuple[str, dict]] = []

    def add(key: str):
        key = resolve_topic_key(key) if key in topic_redirects else key
        entry = genius_db.get(key)
        if not entry or "redirect_to" in entry:
            return
        if is_internal_topic(key, entry) and not allow_internal:
            return
        if passive and not passive_topic_allowed(entry):
            return
        if all(existing != key for existing, _ in picked):
            picked.append((key, entry))

    if best:
        add(best["key"])
    strong = max(AI_CONTEXT_MIN_SCORE + 0.15, SEMANTIC_THRESHOLD + 0.1)
    for hit in search_genius(question, top_k=AI_CONTEXT_TOPICS + 3):
        if hit["score"] < AI_CONTEXT_MIN_SCORE:
            continue
        # Like the card search, require topic-specific words unless similarity is very high.
        if hit["score"] >= strong or _has_topic_anchor(question, hit["key"], hit["entry"]):
            add(hit["key"])
    if len(picked) < AI_CONTEXT_TOPICS:
        lexical = sorted(_lexical_scores(question).items(), key=lambda item: item[1], reverse=True)
        for key, score in lexical[:AI_CONTEXT_TOPICS]:
            if score >= LEXICAL_THRESHOLD:
                add(key)
    return picked[:AI_CONTEXT_TOPICS]


async def get_ai_answer(question: str, user_id: int, *, best: Optional[dict] = None,
                        allow_internal: bool = False, passive: bool = False, exempt: bool = False):
    """An AIAnswer, or None when AI is off, over budget or unavailable (callers then show topic cards)."""
    if not ai_ready() or (passive and not AI_PASSIVE_REPLIES):
        return None
    if security_monitor.scan_message(question).has_secret:
        return None  # never send a wallet secret to a third-party service
    matches = await asyncio.to_thread(ai_context_matches, question, best, allow_internal, passive)
    if passive and not matches:
        return None
    cache_key = ai_answer.normalize_question(question) + ("|mod" if allow_internal else "") + ("|p" if passive else "")
    cached = ai_cache.get(cache_key)
    if cached:
        return cached
    reason = ai_limiter.check(user_id, exempt=exempt)
    if reason:
        print(f"[AI] skipped ({reason}); showing topic cards")
        return None
    try:
        answer = await ai_answer.answer_question(
            ai_engine, question, matches, allow_general=AI_GENERAL_ANSWERS and not passive)
    except ai_answer.AIUnavailable as exc:
        print(f"[AI] unavailable, showing topic cards instead: {exc}")
        return None
    ai_limiter.record(user_id)
    ai_cache.put(cache_key, answer)
    return answer


def build_ai_embed(question: str, answer) -> discord.Embed:
    title = " ".join(question.split())
    title = title if len(title) <= 240 else title[:239] + "…"
    embed = discord.Embed(title=f"🧠 {title}", description=answer.text[:4000],
                          color=discord.Color.teal() if answer.grounded else discord.Color.dark_grey())
    model = answer.model.split("/", 1)[-1]
    if answer.grounded and answer.topics:
        lines = [f"[{i}] **{title_}** — `/genius {title_}`" for i, (_, title_, _cat) in enumerate(answer.topics[:4], 1)]
        embed.add_field(name="From the Genius field guides", value="\n".join(lines)[:1000], inline=False)
        count = len(answer.topics)
        embed.set_footer(text=f"AI answer written from {count} Genius field guide{'s' if count != 1 else ''} • {model} • "
                              "tap Read the full guide for the complete chapter")
        apply_disclaimer(embed, answer.topics[0][2])
    else:
        embed.set_footer(text=f"{GENERAL_AI_NOTE} • {model}")
    return embed


async def send_ai_answer(destination, question: str, answer, *, reply: bool = False, ephemeral: bool = False):
    embed = build_ai_embed(question, answer)
    view = TopicCardView(answer.topics[0][0]) if answer.grounded and answer.topics else None
    kwargs = {"embed": embed}
    if view is not None:
        kwargs["view"] = view
    if reply:
        message = await destination.reply(mention_author=False, **kwargs)
    elif hasattr(destination, "followup"):
        message = await destination.followup.send(ephemeral=ephemeral, wait=True, **kwargs)
    else:
        message = await destination.channel.send(**kwargs)
    if view is not None:
        view.message = message


@bot.tree.command(
    name="genius",
    description="Ask Genius a question",
)
@app_commands.describe(
    question="Your question"
)
async def genius(
    interaction: discord.Interaction,
    question: str,
):
    await interaction.response.defer(ephemeral=True)

    allow_internal = can_manage_genius(interaction)
    if security_monitor.scan_message(question).has_secret:
        await interaction.followup.send(
            "⚠️ That looks like a wallet secret (seed phrase or private key). I didn't send it anywhere. "
            "Never type a secret into Discord, and if it's a real one, move your funds to a new wallet now.",
            ephemeral=True)
        return
    note_research(interaction.user.id)

    result = get_best_match(question, allow_internal=allow_internal)

    # A topic asked for by name opens its guide; real questions get an AI answer built from the guides.
    if not result or result["method"] not in ("exact", "keyword"):
        answer = await get_ai_answer(question, interaction.user.id, best=result,
                                     allow_internal=allow_internal, exempt=allow_internal)
        if answer:
            await send_ai_answer(interaction, question, answer, ephemeral=True)
            return

    if not result:
        await interaction.followup.send(
            "I don't have a confident match for that question "
            "in my current Genius knowledge base."
        )
        return

    await send_embed_pages(
        interaction, result["key"], result["entry"],
        result["method"], result["score"], ephemeral=True,
    )


def _send_topic_guidance(question: str):
    """Resolve a subject against the trusted local knowledge base."""
    return get_best_match(question)


@bot.tree.command(name="academy", description="Browse subjects, choose a topic, and start learning")
async def academy(interaction: discord.Interaction):
    note_research(interaction.user.id)
    groups = academy_category_groups()
    await interaction.response.send_message(
        "**Welcome to Genius Academy**\nChoose a subject area below. Then choose a topic and select Learn, Tutorial, or Resources.\nNot sure where to start in Electronics or Survival? Run `/genius-test`.",
        view=AcademyCategoryView(),
        ephemeral=True,
    )


# Learning, tutorials, and resources are intentionally accessed through /academy.


def build_help_embed(include_mod: bool = False) -> discord.Embed:
    """Plain-English directions for members; moderator tools are listed only for moderators."""
    topics = sum(1 for entry in genius_db.values() if "redirect_to" not in entry)
    embed = discord.Embed(
        title="How to use Genius Bot",
        description=(
            f"Genius is the server's field-guide library: **{topics} guides** on XRP and crypto, markets, "
            "security, money and LLCs, radio, preparedness and more. What it sends you with a slash "
            "command is private (only you see it), except the trivia leaderboard, which everyone can see."
        ),
        color=discord.Color.blurple(),
    )
    embed.add_field(name="❓ Ask a question: /genius", value=(
        "Type `/genius` and your question in plain words, e.g. `/genius how do I freeze my credit`.\n"
        "• Name a topic and you get that guide.\n"
        "• Ask a real question and you get a short AI answer written **only from the guides**, with the "
        "guides it used listed underneath. Tap **Read the full guide** to go deeper.\n"
        "• AI answers have a small daily limit per person; if you hit it, you still get the guide."
    ), inline=False)
    embed.add_field(name="📚 Browse and learn: /academy", value=(
        "Pick a subject, then a topic, then choose:\n"
        "• **Learn**: the full field guide, with a menu to jump between sections.\n"
        "• **Tutorial**: a hands-on walkthrough with steps, a worksheet and a self-test with answers.\n"
        "• **Resources**: hand-picked official links.\n"
        "• **Subject Guide**: the overview for that whole subject."
    ), inline=False)
    embed.add_field(name="🎯 Find your level: /genius-test", value=(
        "A short multiple-choice placement test for **Electronics** or **Survival**. It scores each level, "
        "tells you where to start and opens the right guides. Answers are never saved."
    ), inline=False)
    embed.add_field(name="🧠 Daily trivia: XRP and general", value=(
        "Two daily questions: XRP trivia and general trivia, each in its own channel with its own leaderboard. "
        "Tap A, B, C or D: one answer each, points for a right answer and a bonus for the first right answer. "
        "The answer shows when the next question posts.\n"
        "• `/trivia-leaderboard`: the top players this week, this month or all time (pick the game). "
        "`back:1` shows last week's or last month's board.\n"
        "• `/trivia-champions`: winners of past weeks and months; `year:` shows who won the most months and weeks.\n"
        "• `/trivia-stats`: your points, rank and streak (private).\n"
        "• General trivia's top 3 hold 🧠 Genius, 🎓 Savant and 💡 Smart until someone passes them; "
        "everyone else who plays gets 🏅 Participation Trophy."
    ), inline=False)
    embed.add_field(name="🏅 Badges: /badges", value=(
        "Earn 🌱 XRP Rookie, 🔬 Crypto Researcher, 📈 Market Watcher, 🛡️ Scam Hunter and 🏆 Trivia Champion "
        "by taking part. Each one also gives you a matching server role to show off. `/badges` shows yours "
        "and how to earn the rest (private). Badges show on the leaderboard."
    ), inline=False)
    embed.add_field(name="🔎 Search by keyword: /genius-search", value=(
        "Lists the closest matching guides, e.g. `/genius-search gmrs` or `/genius-search liquidation`."
    ), inline=False)
    embed.add_field(name="💬 In chat", value=(
        "• **@mention Genius Bot** or **reply to one of its messages** to ask it something in the channel.\n"
        "• It also answers some clear questions in chat on its own, and may post a short correction "
        "when a claim contradicts the guides. It keeps cooldowns so it doesn't flood channels."
    ), inline=False)
    embed.add_field(name="🔐 Stay safe", value=(
        "• **Never post a seed phrase, secret numbers or private key** anywhere in Discord, not even "
        "in a DM. Genius deletes them on sight and alerts the mods.\n"
        "• No real admin or mod will ever DM you first asking for wallet info, or to \"validate\" or "
        "\"sync\" a wallet. That's a scam every time.\n"
        "• If you already posted a real seed, move your funds to a brand-new wallet right away."
    ), inline=False)
    embed.add_field(name="💡 Good to know", value=(
        "Guides are educational, not financial, legal or medical advice. They cite their sources and "
        "carry a review date. Missing a topic? Ask anyway: questions Genius can't answer help the mods "
        "decide what to write next."
    ), inline=False)
    if include_mod:
        embed.add_field(name="🛠️ Moderators", value=(
            "`/genius-check`: live health check (AI, images, security monitor).\n"
            "`/genius-gaps`: recent questions Genius couldn't answer.\n"
            "`/genius-reload`: reload the guides after an update (also clears cached AI answers).\n"
            "`/trivia-post`: post a trivia question now (reveals the last one).\n"
            "`/trivia-reset`: clear a member's answer on the open question so they can answer again.\n"
            "`/badge-give` / `/badge-take`: give or take back the Scam Hunter badge."
        ), inline=False)
    embed.set_footer(text="Tip: start with /academy if you just want to explore.")
    return embed


@bot.tree.command(name="genius-help", description="How to use Genius Bot: commands, buttons and safety tips")
async def genius_help(interaction: discord.Interaction):
    await interaction.response.send_message(
        embed=build_help_embed(include_mod=can_manage_genius(interaction)), ephemeral=True)


# ============================================================
# /genius-test PLACEMENT TESTS
# ============================================================

placement_tests: dict = {}


def load_placement_tests_safely() -> dict:
    """Load placement_tests.json. A missing or broken file only turns /genius-test off; nothing else changes."""
    global placement_tests
    try:
        live = [key for key, entry in genius_db.items() if "redirect_to" not in entry]
        placement_tests = placement_test.load_placement_tests(live_keys=live)
    except Exception as exc:  # keep the rest of the bot running on a bad file swap
        print(f"[PLACEMENT] Disabled: {type(exc).__name__}: {exc}")
        placement_tests = {}
    return placement_tests


def get_placement_track(track_id: str) -> Optional[dict]:
    if not placement_tests:
        load_placement_tests_safely()
    return (placement_tests.get("tracks") or {}).get(track_id)


def build_placement_question_embed(track_id: str, index: int) -> discord.Embed:
    track = get_placement_track(track_id) or {}
    questions = placement_test.ordered_questions(track)
    q = questions[index]
    level = next((lvl for lvl in track["levels"] if lvl["level"] == q["level"]), {})
    options = "\n".join(f"**{placement_test.LETTERS[i]}.** {opt}" for i, opt in enumerate(q["options"]))
    embed = discord.Embed(
        title=f"{track['name']} placement test: question {index + 1} of {len(questions)}"[:256],
        description=f"{q['prompt']}\n\n{options}"[:4000],
        color=discord.Color.blurple(),
    )
    embed.set_footer(text=f"{level.get('name', '')} • Pick the letter of your answer. Only you can see this test.")
    return embed


def build_placement_results_embed(track_id: str, result: dict) -> discord.Embed:
    track = get_placement_track(track_id) or {}
    if result["completed_all"]:
        headline = f"You passed every level. Keep sharp with **{result['recommended_name']}** and the guides below."
    elif result["placed_level"] == 0:
        headline = f"Start at **{result['recommended_name']}**. These guides build the base for everything after."
    else:
        passed = next(l["name"] for l in track["levels"] if l["level"] == result["placed_level"])
        headline = f"You passed through **{passed}**. Your next step is **{result['recommended_name']}**."
    embed = discord.Embed(
        title=f"Your {track.get('name', 'placement')} results: {result['correct']} of {result['total']}"[:256],
        description=headline,
        color=discord.Color.green() if result["placed_level"] else discord.Color.blurple(),
    )
    mark = int(round(placement_tests.get("pass_mark", 0.7) * 100))
    lines = []
    for lvl in track.get("levels", []):
        right, total = result["per_level"][lvl["level"]]
        ok = total and right / total >= placement_tests.get("pass_mark", 0.7)
        lines.append(f"{'✅' if ok else '⬜'} {lvl['name']}: {right}/{total}")
    embed.add_field(name=f"Score by level (pass is {mark}%)", value="\n".join(lines)[:1024], inline=False)
    guides = [f"• {genius_db[k].get('title', k)}" for k in result["recommended_topics"] if k in genius_db]
    if guides:
        embed.add_field(name="Start here", value="\n".join(guides)[:1024], inline=False)
    review = [f"• {q['explanation']}" for q in result["missed"][:5]]
    if review:
        more = len(result["missed"]) - len(review)
        embed.add_field(name="Worth reviewing", value=("\n".join(review) + (f"\n…and {more} more" if more > 0 else ""))[:1024], inline=False)
    embed.set_footer(text="Tap a guide below to open it, or retake the test any time with /genius-test.")
    return embed


class PlacementAnswerButton(discord.ui.Button):
    def __init__(self, choice: int):
        super().__init__(label=placement_test.LETTERS[choice], style=discord.ButtonStyle.primary, row=0)
        self.choice = choice

    async def callback(self, interaction: discord.Interaction):
        await self.view.answer(interaction, self.choice)


class PlacementQuestionView(discord.ui.View):
    """One question at a time; answers live only in this view (nothing is stored or sent anywhere)."""

    def __init__(self, track_id: str, user_id: int, index: int = 0, answers: Optional[list[int]] = None):
        super().__init__(timeout=READING_VIEW_TIMEOUT)
        self.track_id, self.user_id, self.index = track_id, user_id, index
        self.answers = list(answers or [])
        track = get_placement_track(track_id) or {}
        questions = placement_test.ordered_questions(track) if track else []
        if index < len(questions):
            for choice in range(len(questions[index]["options"])):
                self.add_item(PlacementAnswerButton(choice))

    async def answer(self, interaction: discord.Interaction, choice: int):
        if getattr(interaction.user, "id", None) != self.user_id:
            await interaction.response.send_message("This test belongs to someone else. Start your own with `/genius-test`.", ephemeral=True)
            return
        track = get_placement_track(self.track_id)
        if not track:
            await interaction.response.edit_message(content="The placement test is not available right now.", embed=None, view=None)
            return
        answers = self.answers + [choice]
        total = len(track["questions"])
        if len(answers) < total:
            await interaction.response.edit_message(
                embed=build_placement_question_embed(self.track_id, len(answers)),
                view=PlacementQuestionView(self.track_id, self.user_id, len(answers), answers),
            )
            return
        result = placement_test.score_attempt(track, answers, placement_tests.get("pass_mark", 0.7))
        await interaction.response.edit_message(
            embed=build_placement_results_embed(self.track_id, result),
            view=PlacementResultsView(self.track_id, self.user_id, result["recommended_topics"]),
        )

    @discord.ui.button(label="Stop test", style=discord.ButtonStyle.secondary, row=1)
    async def stop_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        await interaction.response.edit_message(content="Test stopped. Run `/genius-test` to start again.", embed=None, view=None)


class PlacementGuideButton(discord.ui.Button):
    def __init__(self, key: str):
        title = str(genius_db.get(key, {}).get("title", key))
        super().__init__(label=f"Open: {title}"[:80], style=discord.ButtonStyle.success, row=0)
        self.key = key

    async def callback(self, interaction: discord.Interaction):
        entry = get_topic(self.key)
        if not entry:
            await interaction.response.send_message("That guide is no longer available. Run `/academy` again.", ephemeral=True)
            return
        await interaction.response.edit_message(embed=topic_overview_embed(self.key, entry), view=AcademyActionView(self.key))


class PlacementResultsView(discord.ui.View):
    def __init__(self, track_id: str, user_id: int, topics: list[str]):
        super().__init__(timeout=READING_VIEW_TIMEOUT)
        self.track_id, self.user_id = track_id, user_id
        for key in [k for k in topics if k in genius_db][:3]:
            self.add_item(PlacementGuideButton(key))

    @discord.ui.button(label="Retake test", style=discord.ButtonStyle.secondary, row=1)
    async def retake_button(self, interaction: discord.Interaction, button: discord.ui.Button):
        if not get_placement_track(self.track_id):
            await interaction.response.edit_message(content="The placement test is not available right now.", embed=None, view=None)
            return
        await interaction.response.edit_message(
            embed=build_placement_question_embed(self.track_id, 0),
            view=PlacementQuestionView(self.track_id, getattr(interaction.user, "id", self.user_id)),
        )


@bot.tree.command(name="genius-test", description="Aptitude and placement test: find your level in Electronics or Survival")
@app_commands.describe(track="Which subject to test")
@app_commands.choices(track=[
    app_commands.Choice(name="Electronics (4 levels)", value="electronics"),
    app_commands.Choice(name="Outdoor and military survival (3 levels)", value="survival"),
])
async def genius_test(interaction: discord.Interaction, track: app_commands.Choice[str]):
    track_id = track.value if hasattr(track, "value") else str(track)
    data = get_placement_track(track_id)
    if not data:
        await interaction.response.send_message("That placement test isn't available right now. Try `/academy` to browse the guides.", ephemeral=True)
        return
    await interaction.response.send_message(
        content=f"**{data['name']} placement test**\n{data.get('intro', '')}",
        embed=build_placement_question_embed(track_id, 0),
        view=PlacementQuestionView(track_id, interaction.user.id),
        ephemeral=True,
    )


# ============================================================
# AUTOCOMPLETE
# ============================================================

@genius.autocomplete("question")
async def genius_autocomplete(
    interaction: discord.Interaction,
    current: str,
):
    if not current:
        return []

    current_clean = normalize_text(current)

    matches = []

    for key, entry in genius_db.items():
        if is_internal_topic(key, entry) and not can_manage_genius(interaction):
            continue
        title = entry.get("title", key)

        searchable = normalize_text(
            f"{key} {title}"
        )

        if current_clean in searchable:
            matches.append(
                app_commands.Choice(
                    name=title[:100],
                    value=title[:100],
                )
            )

        if len(matches) >= 25:
            break

    return matches


# ============================================================
# /genius-search
# ============================================================

@bot.tree.command(
    name="genius-search",
    description="Search Genius knowledge",
)
@app_commands.describe(
    query="Search query"
)
async def genius_search(
    interaction: discord.Interaction,
    query: str,
):
    await interaction.response.defer(ephemeral=True)
    note_research(interaction.user.id)

    semantic_results = search_genius(query, SEMANTIC_TOP_K)
    results = [
        item for item in semantic_results
        if item["score"] >= SEMANTIC_THRESHOLD
        and _has_topic_anchor(query, item["key"], item["entry"])
        and (can_manage_genius(interaction) or not is_internal_topic(item["key"], item["entry"]))
    ]
    method_label = "Semantic"
    if not results:
        lexical = _lexical_scores(query)
        ranked = sorted(lexical.items(), key=lambda item: item[1], reverse=True)[:SEMANTIC_TOP_K]
        results = [
            {"key": key, "entry": genius_db[key], "score": score}
            for key, score in ranked if score >= LEXICAL_THRESHOLD
            and (can_manage_genius(interaction) or not is_internal_topic(key, genius_db[key]))
        ]
        method_label = "Keyword"
    if not results:
        await interaction.followup.send("No confident results found. Try a more specific phrase or browse `/academy`.")
        return

    lines = []

    for index, result in enumerate(results, start=1):
        title = result["entry"].get(
            "title",
            result["key"],
        )

        lines.append(
            f"**{index}. {title}** — "
            f"{result['score']:.3f}"
        )

    embed = discord.Embed(
        title=f"Genius Bot — {method_label} Search",
        description="\n".join(lines) + "\n\nUse `/genius` with a result title to open its full answer.",
        color=discord.Color.blurple(),
    )

    await interaction.followup.send(
        embed=embed, ephemeral=True
    )


# Category browsing is consolidated into /academy.


# ============================================================
# /genius-reload
# ============================================================

@bot.tree.command(
    name="genius-reload",
    description="Reload Genius knowledge",
)
async def genius_reload(
    interaction: discord.Interaction,
):
    if not can_manage_genius(interaction):
        await interaction.response.send_message(
            "You do not have permission to reload Genius.",
            ephemeral=True,
        )
        return

    await interaction.response.defer(
        ephemeral=True
    )

    try:
        load_genius_data()
        load_curated_resources()
        load_academy_guides()
        load_placement_tests_safely()

        await asyncio.to_thread(build_semantic_index)
        ai_cache.clear()  # answers were written from the old chapters

        await interaction.followup.send(
            f"Genius reloaded successfully. "
            f"{len(genius_db)} topics and {len(curated_resources)} curated resources loaded.",
            ephemeral=True,
        )

    except Exception as exc:
        print(f"[RELOAD ERROR] {type(exc).__name__}: {exc}")
        await interaction.followup.send(
            "Reload failed. The bot owner can check the service logs for details.",
            ephemeral=True,
        )


# Topic browsing is consolidated into the paginated /academy interface.


# ============================================================
# UNANSWERED QUESTION REVIEW
# ============================================================

def record_unanswered_question(content: str, channel_id: int, guild_id: int):
    """Optionally record a short, no-user-ID question sample for moderator review."""
    if not QUESTION_GAP_LOGGING_ENABLED:
        return False
    # Never write a wallet secret to disk, even if the monitor couldn't delete the message.
    if security_monitor.scan_message(content).has_secret:
        return False
    clean = re.sub(r"<@!?\d+>", "@member", content).strip()[:600]
    if len(clean) < 8:
        return False
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "guild_id": int(guild_id),
        "channel_id": int(channel_id),
        "question": clean,
    }
    try:
        GAP_LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with GAP_LOG_FILE.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
        # Bound disk use. Retain only the newest entries.
        lines = GAP_LOG_FILE.read_text(encoding="utf-8").splitlines()
        if len(lines) > MAX_GAP_LOG_ENTRIES:
            GAP_LOG_FILE.write_text("\n".join(lines[-MAX_GAP_LOG_ENTRIES:]) + "\n", encoding="utf-8")
        return True
    except OSError as exc:
        print(f"[GAP LOG ERROR] {type(exc).__name__}: {exc}")
        return False

def load_unanswered_questions(limit: int = 10):
    if not GAP_LOG_FILE.exists():
        return []
    records = []
    for line in GAP_LOG_FILE.read_text(encoding="utf-8").splitlines()[-max(1, min(limit, 25)):]:
        try:
            item = json.loads(line)
            if isinstance(item, dict) and isinstance(item.get("question"), str):
                records.append(item)
        except json.JSONDecodeError:
            continue
    return records

@bot.tree.command(name="genius-gaps", description="Review recent questions Genius could not confidently answer")
@app_commands.describe(limit="How many recent unanswered questions to show (1–25)")
async def genius_gaps(interaction: discord.Interaction, limit: app_commands.Range[int, 1, 25] = 10):
    if not can_manage_genius(interaction):
        await interaction.response.send_message("You do not have permission to review Genius question gaps.", ephemeral=True)
        return
    if not QUESTION_GAP_LOGGING_ENABLED:
        await interaction.response.send_message("Question-gap logging is disabled. Set QUESTION_GAP_LOGGING_ENABLED=true in .env and restart the bot to enable it.", ephemeral=True)
        return
    records = load_unanswered_questions(limit)
    if not records:
        await interaction.response.send_message("No unanswered questions have been logged yet.", ephemeral=True)
        return
    lines = [f"• <#{item.get('channel_id', 0)}> — {item['question'][:350]}" for item in records]
    embed = discord.Embed(title="Genius Bot — Knowledge Gaps", description="\n".join(lines)[:4000], color=discord.Color.orange())
    embed.set_footer(text="Question text is stored locally without user IDs. Review before adding new knowledge.")
    await interaction.response.send_message(embed=embed, ephemeral=True)

BOT_STARTED_AT = datetime.now(timezone.utc)

SECURITY_SELF_TESTS = (
    ("abandon ability able about above absent absorb abstract absurd abuse access accident", "secret"),
    ("whats your passphrase", "flag"),
    ("is it safe to sell my old wallet?", "flag"),
    ("never share your seed phrase", "ignore"),
)


@bot.tree.command(name="genius-check", description="Mods: live health check of AI answers, images and the security monitor")
@app_commands.describe(test_ai="Also ask the AI one real question (uses 1 free request)",
                       show_images="Also show every image topic's first page here so you can eyeball them")
async def genius_check(interaction: discord.Interaction, test_ai: bool = False, show_images: bool = False):
    if not can_manage_genius(interaction):
        await interaction.response.send_message("Only moderators can run the Genius health check.", ephemeral=True)
        return
    await interaction.response.defer(ephemeral=True)
    import platform

    embed = discord.Embed(title="🩺 Genius Bot health check", color=discord.Color.green())
    uptime = datetime.now(timezone.utc) - BOT_STARTED_AT
    embed.description = (f"Host: `{platform.node()}` • Python {platform.python_version()} • "
                         f"up {uptime.days}d {uptime.seconds // 3600}h {(uptime.seconds % 3600) // 60}m • "
                         f"{len([k for k, e in genius_db.items() if 'redirect_to' not in e])} topics • "
                         f"semantic search: {'ready' if semantic_index_state else 'OFF (keyword search only)'}")

    # AI
    if ai_ready():
        lines = ai_engine.status_lines()
        lines.append(f"Used today: {ai_limiter.total}/{ai_limiter.total_daily} • passive AI: "
                     f"{'on' if AI_PASSIVE_REPLIES else 'off'} • general answers: {'on' if AI_GENERAL_ANSWERS else 'off'}")
        if test_ai:
            started = asyncio.get_running_loop().time()
            try:
                matches = await asyncio.to_thread(ai_context_matches, "How should I store my seed phrase backup?")
                result = await ai_answer.answer_question(ai_engine, "How should I store my seed phrase backup?",
                                                         matches, allow_general=False)
                took = asyncio.get_running_loop().time() - started
                lines.append(f"Live test: ✅ {result.model} answered in {took:.1f}s from {len(result.topics)} guide(s)")
            except ai_answer.AIUnavailable as exc:
                lines.append(f"Live test: ❌ {str(exc)[:300]}")
    else:
        lines = ["OFF: add GEMINI_API_KEY and/or GROQ_API_KEY to .env and restart" if AI_ENABLED else "OFF (AI_ENABLED=false)"]
    embed.add_field(name="AI answers", value="\n".join(lines)[:1024], inline=False)

    # Images
    report = await resolve_remote_images()
    local = [e for e in genius_db.values() if isinstance(e.get("images"), list) and e["images"]
             and isinstance(e["images"][0], dict) and e["images"][0].get("attachment")]
    local_ok = sum(1 for e in local if topic_image_files(e))
    image_lines = [f"Local images: {'✅' if local_ok == len(local) else '❌'} {local_ok}/{len(local)} files present"]
    for url, note in report.items():
        name = url.split("/")[-1].split("?")[0]
        image_lines.append(f"{'✅' if note.startswith('OK') else '⚠️'} {name}: {note}")
    embed.add_field(name="Topic images", value="\n".join(image_lines)[:1024], inline=False)

    # Security monitor
    sec = [f"Monitor: {'ON' if SECURITY_MONITOR_ENABLED else 'OFF'} • Message Content intent: "
           f"{'on' if bot.intents.message_content else 'OFF'}"]
    alert_channel = bot.get_channel(SECURITY_ALERT_CHANNEL_ID) if SECURITY_ALERT_CHANNEL_ID else None
    guild = interaction.guild
    me = guild.me if guild else None
    if alert_channel and me:
        can_post = alert_channel.permissions_for(me).send_messages
        sec.append(f"Alert channel #{alert_channel.name}: {'✅ can post' if can_post else '❌ bot cannot post there'}")
    else:
        sec.append("Alert channel: ❌ not set or not found (SECURITY_ALERT_CHANNEL_ID)")
    if guild and me:
        blind = [c for c in guild.text_channels
                 if c.permissions_for(me).view_channel and not c.permissions_for(me).manage_messages]
        sec.append("Manage Messages: ✅ in every channel the bot can see" if not blind else
                   "Manage Messages missing in: " + ", ".join(f"#{c.name}" for c in blind[:10]))
    for text, expected in SECURITY_SELF_TESTS:
        result = security_monitor.scan_message(text)
        got = "secret" if result.has_secret else ("flag" if result.findings else "ignore")
        sec.append(f"{'✅' if got == expected else '❌'} \"{text[:28]}…\" → {got}")
    sec.append("Deletion and DMs need a real member: run DISCORD_OPERATIONS.md 'Security monitor' from a non-mod account.")
    embed.add_field(name="Security monitor", value="\n".join(sec)[:1024], inline=False)
    if any(v.startswith(("❌", "Manage Messages missing", "Alert channel: ❌")) for v in sec) or \
            any(not n.startswith("OK") for n in report.values()):
        embed.color = discord.Color.orange()
    await interaction.followup.send(embed=embed, ephemeral=True)

    if show_images:
        for key, entry in genius_db.items():
            if "redirect_to" in entry or not entry.get("images"):
                continue
            await interaction.followup.send(embed=build_learning_page_embed(key, entry, 0),
                                            files=topic_image_files(entry), ephemeral=True)


# ============================================================
# FACT-CHECK REPLIES
# ============================================================

def fact_check_best_match(content: str) -> Optional[dict]:
    """A strong, member-facing guide match for a statement, or None."""
    semantic = confident_semantic_match(content, FACT_CHECK_THRESHOLD)
    if semantic:
        best = {"key": semantic[0], "entry": semantic[1], "score": semantic[2], "method": "semantic"}
    else:
        lexical = _lexical_scores(content)
        if not lexical:
            return None
        key, score = max(lexical.items(), key=lambda item: item[1])
        if score < max(LEXICAL_THRESHOLD, PASSIVE_SEMANTIC_THRESHOLD):
            return None
        best = {"key": key, "entry": genius_db[key], "score": score, "method": "lexical"}
    if is_internal_topic(best["key"], best["entry"]) or not passive_topic_allowed(best["entry"]):
        return None
    return best


def build_fact_check_embed(result) -> discord.Embed:
    embed = discord.Embed(title="🔎 Quick fact check", description=result.text[:4000], color=discord.Color.gold())
    lines = [f"[{i}] **{title_}** — `/genius {title_}`" for i, (_, title_, _cat) in enumerate(result.topics[:3], 1)]
    if lines:
        embed.add_field(name="From the Genius field guides", value="\n".join(lines)[:1000], inline=False)
    embed.set_footer(text="Genius checks statements against its field guides and only speaks up when a guide clearly "
                          f"disagrees. Think it's wrong? Ask with /genius. • {result.model.split('/', 1)[-1]}")
    if result.topics:
        apply_disclaimer(embed, result.topics[0][2])
    return embed


async def maybe_fact_check(message: discord.Message, content: str) -> bool:
    """Reply with a correction when a field guide clearly contradicts the statement. True if it replied."""
    if not (AI_FACT_CHECK and ai_ready()):
        return False
    now = discord.utils.utcnow().timestamp()
    channel_key = (message.guild.id, message.channel.id)
    if now - last_fact_check_reply.get(channel_key, 0) < FACT_CHECK_CHANNEL_COOLDOWN:
        return False
    if now - last_fact_check_attempt.get(channel_key, 0) < FACT_CHECK_CHANNEL_CHECK_INTERVAL:
        return False
    if fact_check_limiter.check(message.author.id):
        return False
    if security_monitor.scan_message(content).has_secret:
        return False
    best = await asyncio.to_thread(fact_check_best_match, content)
    if not best:
        return False
    matches = await asyncio.to_thread(ai_context_matches, content, best, False, True)
    last_fact_check_attempt[channel_key] = now
    fact_check_limiter.record(message.author.id)
    try:
        result = await ai_answer.fact_check(ai_engine, content, matches)
    except ai_answer.AIUnavailable as exc:
        print(f"[FACT CHECK] skipped, AI unavailable: {exc}")
        return False
    if not result:
        return False
    embed = build_fact_check_embed(result)
    view = TopicCardView(result.topics[0][0]) if result.topics else None
    kwargs = {"embed": embed}
    if view is not None:
        kwargs["view"] = view
    try:
        sent = await message.reply(mention_author=False, **kwargs)
    except discord.HTTPException as exc:
        print(f"[FACT CHECK ERROR] {type(exc).__name__}: {exc}")
        return False
    if view is not None:
        view.message = sent
    last_fact_check_reply[channel_key] = now
    print(f"[FACT CHECK] corrected a statement in #{getattr(message.channel, 'name', '?')} using {result.topics[0][0] if result.topics else '?'}")
    return True


# ============================================================
# PASSIVE AUTO-REPLY
# ============================================================

def looks_like_question(content: str):
    """Recognize clear help-seeking questions, not ordinary conversational remarks."""
    text = content.lower().strip()
    if len(text) < 8 or len(text) > 1200:
        return False
    if '?' in text:
        return True
    starters = ('what ', "what's ", 'whats ', 'why ', 'how ', 'when ', 'where ', 'which ', 'who ', 'can ', 'could ', 'would ', 'should ', 'is ', 'are ', 'do ', 'does ', 'did ', 'will ', 'any ', 'help ', 'tell me ', 'explain ', 'show me ', 'recommend ', 'compare ')
    request_phrases = ('i need help', 'i need to know', 'i want to know', "i'm trying to", 'im trying to', 'how can i', 'how do i', 'what should i', 'which one should i', 'what kind of', 'what type of', 'is there a way', 'any advice', 'any recommendations')
    learning_intent_phrases = (
        'can someone explain', 'someone explain', 'trying to understand',
        'help me understand', 'i want to learn', 'i would like to learn',
        'how does this work', 'how this works', 'looking for a tutorial',
        'any good tutorials', 'where can i learn', 'teach me about',
        'anyone know about', 'anyone familiar with', 'what are your thoughts on',
        'what do you think about', 'has anyone used', 'is anyone using',
        'can anyone recommend', 'looking into', 'trying to figure out',
    )
    return (
        text.startswith(starters)
        or any(phrase in text for phrase in request_phrases)
        or any(phrase in text for phrase in learning_intent_phrases)
    )


def is_directly_addressed_to_bot(message: discord.Message) -> bool:
    """True for an explicit bot mention or a reply to one of the bot's messages."""
    bot_id = bot.user.id if bot.user else None
    if bot_id and any(user.id == bot_id for user in message.mentions):
        return True
    reference = message.reference
    resolved = getattr(reference, "resolved", None) if reference else None
    return bool(bot_id and resolved and getattr(getattr(resolved, "author", None), "id", None) == bot_id)


def passive_channel_allowed(channel_id: int) -> bool:
    if channel_id in AUTO_REPLY_CHANNEL_DENYLIST:
        return False
    return not AUTO_REPLY_CHANNEL_ALLOWLIST or channel_id in AUTO_REPLY_CHANNEL_ALLOWLIST


last_security_warning: dict[tuple, float] = {}


def _log_security_event(record: dict) -> None:
    """Append a security event without message secrets (best effort)."""
    if not SECURITY_EVENT_LOG:
        return
    try:
        path = Path(SECURITY_EVENT_LOG)
        if not path.is_absolute():
            path = BASE_DIR / path
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    except OSError as exc:
        print(f"[SECURITY] could not write event log: {exc}")


def _member_days(member) -> Optional[float]:
    joined = getattr(member, "joined_at", None)
    if joined is None:
        return None
    if joined.tzinfo is None:
        joined = joined.replace(tzinfo=timezone.utc)
    return max(0.0, (datetime.now(timezone.utc) - joined).total_seconds() / 86400)


def security_ban_decision(result, member, is_mod: bool) -> tuple[bool, str]:
    """Whether to ban the author of a flagged message, and why (shown to moderators)."""
    banned_cats = [f.category for f in result.findings
                   if f.category in SECURITY_BAN_CATEGORIES and f.severity in {"critical", "high"}]
    if not SECURITY_BAN_SCAMMERS or not banned_cats:
        return False, ""
    if is_mod:
        return False, "not banned: moderator"
    if SECURITY_BAN_MAX_MEMBER_DAYS == 0:
        return True, "banned"
    days = _member_days(member)
    if days is None:
        return False, "not banned: join date unknown, ban by hand if needed"
    if days > SECURITY_BAN_MAX_MEMBER_DAYS:
        return False, f"not banned: member for {int(days)} days (auto-ban is for members under {SECURITY_BAN_MAX_MEMBER_DAYS} days), ban by hand if needed"
    return True, "banned"


async def run_security_monitor(message: discord.Message, *, edited: bool = False) -> bool:
    """Scan a guild message. Returns True when the message was removed (stop further handling)."""
    if not SECURITY_MONITOR_ENABLED or not message.guild or message.author.bot:
        return False
    result = security_monitor.scan_message(message.content or "")
    if not result.findings:
        return False
    is_mod = member_can_manage_genius(message.author)
    if not result.has_secret and is_mod and SECURITY_EXEMPT_MODERATORS:
        # Moderators posting warnings/education about these topics are not flagged.
        print(f"[SECURITY] skipped {result.categories} from moderator {message.author} (SECURITY_EXEMPT_MODERATORS=true)")
        return False

    labels = [security_monitor.CATEGORY_LABELS.get(c, c) for c in result.categories]
    deleted = False
    actions: list[str] = []
    if result.has_secret and SECURITY_DELETE_SECRETS:
        try:
            await message.delete()
            deleted = True
            actions.append("message deleted")
        except discord.Forbidden:
            actions.append("could NOT delete (bot lacks Manage Messages)")
        except discord.NotFound:
            deleted = True
            actions.append("already deleted")
        except discord.HTTPException as exc:
            actions.append(f"delete failed ({exc.status})")
        secret_label = next((security_monitor.CATEGORY_LABELS[f.category] for f in result.findings
                             if f.kind == "secret"), "wallet secret")
        try:
            await message.author.send(security_monitor.SECRET_DM.format(guild=message.guild.name, label=secret_label.lower()))
            actions.append("author warned by DM")
        except (discord.Forbidden, discord.HTTPException):
            actions.append("DM to author failed (DMs closed)")
            if deleted:
                try:
                    await message.channel.send(
                        f"🚨 {message.author.mention} a message of yours was removed because it looked like a wallet "
                        "secret. Treat that wallet as compromised: make a new wallet and move your funds now. "
                        "Never post a seed phrase or private key anywhere.", delete_after=120)
                except discord.HTTPException:
                    pass
    elif result.has_solicitation:
        if SECURITY_DELETE_SOLICITATIONS and result.top_severity in {"critical", "high"}:
            try:
                await message.delete()
                deleted = True
                actions.append("message deleted")
            except discord.Forbidden:
                actions.append("could NOT delete (bot lacks Manage Messages)")
            except discord.NotFound:
                deleted = True
                actions.append("already deleted")
            except discord.HTTPException as exc:
                actions.append(f"delete failed ({exc.status})")
        will_ban, ban_note = security_ban_decision(result, message.author, is_mod)
        if SECURITY_DM_AUTHORS:
            # The warning goes out before any ban: after a ban the bot can no longer DM them.
            try:
                await message.author.send(security_monitor.solicitation_dm(result.categories, message.guild.name, deleted,
                                                                           banned=will_ban))
                actions.append("author warned by DM")
            except (discord.Forbidden, discord.HTTPException):
                actions.append("DM to author failed (DMs closed)")
        if will_ban:
            ban = getattr(message.guild, "ban", None)
            try:
                if ban is None:
                    raise AttributeError("guild has no ban()")
                await ban(message.author, reason=("Genius Bot: " + ", ".join(labels))[:500],
                          delete_message_seconds=SECURITY_BAN_DELETE_MESSAGE_HOURS * 3600)
                deleted = deleted or SECURITY_BAN_DELETE_MESSAGE_HOURS > 0
                actions.append("member banned" + (f" (their last {SECURITY_BAN_DELETE_MESSAGE_HOURS}h of messages removed)"
                                                  if SECURITY_BAN_DELETE_MESSAGE_HOURS else ""))
            except discord.Forbidden:
                actions.append("could NOT ban (bot lacks Ban Members, or their role is above the bot's)")
            except (discord.HTTPException, AttributeError) as exc:
                actions.append(f"ban failed ({getattr(exc, 'status', type(exc).__name__)})")
        elif ban_note:
            actions.append(ban_note)
        if SECURITY_PUBLIC_WARNINGS:
            now = discord.utils.utcnow().timestamp()
            warn_key = (message.guild.id, message.channel.id, tuple(result.categories))
            if now - last_security_warning.get(warn_key, 0) >= SECURITY_WARNING_COOLDOWN:
                try:
                    if deleted:
                        await message.channel.send(security_monitor.public_warning(result.categories, deleted=True),
                                                   allowed_mentions=discord.AllowedMentions.none())
                    else:
                        await message.reply(security_monitor.public_warning(result.categories, deleted=False),
                                            mention_author=False)
                    last_security_warning[warn_key] = now
                    actions.append("public safety note posted")
                except discord.HTTPException:
                    actions.append("safety note failed")
            else:
                actions.append("safety note skipped (cooldown)")

    excerpt = "[withheld — possible secret]" if result.has_secret else security_monitor.redact(message.content or "")
    record = {
        "time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "guild_id": message.guild.id, "channel_id": message.channel.id, "message_id": message.id,
        "author_id": message.author.id, "author": str(message.author), "edited": edited,
        "severity": result.top_severity, "categories": result.categories, "actions": actions,
        "excerpt": excerpt,
    }
    _log_security_event(record)
    print(f"[SECURITY] {result.top_severity.upper()} {result.categories} by {message.author} in #{getattr(message.channel, 'name', '?')}: {', '.join(actions) or 'logged'}")

    channel = bot.get_channel(SECURITY_ALERT_CHANNEL_ID) if SECURITY_ALERT_CHANNEL_ID else None
    if channel is not None:
        color = discord.Color.red() if result.top_severity in {"critical", "high"} else discord.Color.orange()
        embed = discord.Embed(title=f"🛡️ Security flag — {result.top_severity.upper()}",
                              description="\n".join(f"• {label}" for label in labels)[:1000], color=color)
        embed.add_field(name="Member", value=f"{message.author.mention} (`{message.author.id}`)", inline=True)
        embed.add_field(name="Channel", value=getattr(message.channel, "mention", "?"), inline=True)
        member_days = _member_days(message.author)
        if member_days is not None:
            embed.add_field(name="In server", value=("under 1 day" if member_days < 1 else f"{int(member_days)} days"),
                            inline=True)
        if not deleted:
            embed.add_field(name="Message", value=f"[Jump to message]({message.jump_url})", inline=True)
        embed.add_field(name="Excerpt (redacted)", value=excerpt[:1000] or "—", inline=False)
        embed.add_field(name="Bot action", value=(", ".join(actions) or "logged only")[:1000], inline=False)
        if any(f.detail == "question" for f in result.findings):
            embed.set_footer(text="Phrased as a question — may be a member asking whether this is safe.")
        try:
            await channel.send(embed=embed, allowed_mentions=discord.AllowedMentions.none())
        except discord.HTTPException as exc:
            print(f"[SECURITY] could not post alert: {exc}")
    return deleted


@bot.event
async def on_message_edit(before: discord.Message, after: discord.Message):
    if after.content != before.content:
        await run_security_monitor(after, edited=True)


@bot.event
async def on_message(message: discord.Message):
    if message.author.bot:
        return

    if await run_security_monitor(message):
        return

    if not AUTO_REPLY_ENABLED or AUTO_REPLY_MODE == "off" or not message.guild:
        await bot.process_commands(message)
        return

    content = message.content.strip()
    if not content:
        await bot.process_commands(message)
        return

    direct = is_directly_addressed_to_bot(message)
    passive_enabled = AUTO_REPLY_MODE in {"questions", "hybrid"}
    direct_enabled = AUTO_REPLY_MODE in {"mentions", "hybrid"}
    # Do not interrupt a question clearly directed at another member.
    addressed_to_someone_else = any(
        user.id != (bot.user.id if bot.user else None) for user in message.mentions
    )
    passive = (
        passive_enabled and not direct and not addressed_to_someone_else
        and looks_like_question(content) and passive_channel_allowed(message.channel.id)
    )
    # The security monitor (which ran first, above) already answered anything it flagged:
    # don't stack a passive reply or fact check on top of its warning.
    flagged = bool(security_monitor.scan_message(content).findings)
    if flagged and not direct:
        passive = False
    if (passive_enabled and not direct and not addressed_to_someone_else and not flagged
            and not looks_like_question(content) and ai_answer.looks_like_claim(content)
            and passive_channel_allowed(message.channel.id)):
        await maybe_fact_check(message, content)
        await bot.process_commands(message)
        return
    if not ((direct and direct_enabled) or passive):
        await bot.process_commands(message)
        return

    # Remove the bot mention before retrieval so it does not pollute matching.
    query = re.sub(r"<@!?\d+>", "", content).strip() if direct else content
    if len(query) < 3:
        await bot.process_commands(message)
        return

    now = discord.utils.utcnow().timestamp()
    user_key = (message.guild.id, message.channel.id, message.author.id)
    user_cooldown = DIRECT_REPLY_COOLDOWN if direct else AUTO_REPLY_COOLDOWN
    if now - last_auto_reply.get(user_key, 0) < user_cooldown:
        await bot.process_commands(message)
        return
    if passive and now - last_passive_channel_reply.get((message.guild.id, message.channel.id), 0) < PASSIVE_CHANNEL_COOLDOWN:
        await bot.process_commands(message)
        return

    best = None
    semantic_match = await asyncio.to_thread(
        confident_semantic_match,
        query, PASSIVE_SEMANTIC_THRESHOLD if passive else SEMANTIC_THRESHOLD,
    )
    if semantic_match:
        best = {"key": semantic_match[0], "entry": semantic_match[1],
                "score": semantic_match[2], "method": "semantic"}
    else:
        lexical = _lexical_scores(query)
        if lexical:
            key, score = max(lexical.items(), key=lambda item: item[1])
            required = max(LEXICAL_THRESHOLD, PASSIVE_SEMANTIC_THRESHOLD) if passive else LEXICAL_THRESHOLD
            if score >= required and not (passive and is_internal_topic(key, genius_db[key])):
                best = {"key": key, "entry": genius_db[key], "score": score, "method": "lexical"}

    if best and is_internal_topic(best["key"], best["entry"]) and not member_can_manage_genius(message.author):
        best = None
    if best and passive and not passive_topic_allowed(best["entry"]):
        best = None

    if not best and (direct or passive):
        record_unanswered_question(query, message.channel.id, message.guild.id)

    # Direct questions can get a general AI answer; passive replies only speak when a guide matches.
    if best or (direct and direct_enabled):
        is_mod = member_can_manage_genius(message.author)
        try:
            async with message.channel.typing():
                answer = await get_ai_answer(query, message.author.id, best=best, allow_internal=is_mod,
                                             passive=passive and not direct, exempt=is_mod)
        except discord.HTTPException:
            answer = None
        if answer:
            try:
                await send_ai_answer(message, query, answer, reply=True)
                last_auto_reply[user_key] = now
                if passive:
                    last_passive_channel_reply[(message.guild.id, message.channel.id)] = now
                await bot.process_commands(message)
                return
            except discord.HTTPException as exc:
                print(f"[AI REPLY ERROR] {type(exc).__name__}: {exc}")

    if best:
        if SEMANTIC_DEBUG:
            print(f"[PASSIVE] query={query!r} best={best['key']!r} score={best['score']:.3f} method={best['method']}")
        try:
            await send_embed_pages(
                message, best["key"], best["entry"], best["method"], best["score"], reply=True,
            )
            last_auto_reply[user_key] = now
            if passive:
                last_passive_channel_reply[(message.guild.id, message.channel.id)] = now
            # Bound in-memory cooldown state during long-running sessions.
            if len(last_auto_reply) > 5000:
                cutoff = now - max(AUTO_REPLY_COOLDOWN * 4, 300)
                for old_key, old_time in list(last_auto_reply.items()):
                    if old_time < cutoff:
                        last_auto_reply.pop(old_key, None)
            if len(last_passive_channel_reply) > 2000:
                cutoff = now - max(PASSIVE_CHANNEL_COOLDOWN * 4, 300)
                for old_key, old_time in list(last_passive_channel_reply.items()):
                    if old_time < cutoff:
                        last_passive_channel_reply.pop(old_key, None)
        except discord.HTTPException as exc:
            print(f"[PASSIVE REPLY ERROR] {type(exc).__name__}: {exc}")

    await bot.process_commands(message)


# Natural-language questions are handled by the single /genius command.


# ============================================================
# DAILY TRIVIA: XRP + GENERAL (see trivia.py)
# ============================================================

trivia_questions: list[dict] = []          # XRP bank (trivia_questions.json)
general_trivia_questions: list[dict] = []  # general bank (general_trivia_questions.json)
trivia_store: Optional[trivia.TriviaStore] = None
TRIVIA_BUTTON_PREFIX = "genius_trivia:answer:"
_trivia_post_lock = asyncio.Lock()
TRIVIA_GAMES = ("xrp", "general")
GAME_LABELS = {"xrp": "XRP Trivia", "general": "General Trivia"}
GAME_EMOJI = {"xrp": "🧠", "general": "🌎"}
GAME_CHOICES = [app_commands.Choice(name="XRP trivia", value="xrp"),
                app_commands.Choice(name="General trivia", value="general")]


def game_enabled(track: str) -> bool:
    return TRIVIA_ENABLED if track == "xrp" else GENERAL_TRIVIA_ENABLED


def game_bank(track: str) -> list[dict]:
    return trivia_questions if track == "xrp" else general_trivia_questions


def game_times_text(track: str) -> str:
    if track == "xrp":
        return f"daily at {TRIVIA_POST_TIME.strftime('%H:%M')}"
    times = GENERAL_TRIVIA_POST_TIMES
    return f"{len(times)} a day ({', '.join(t.strftime('%H:%M') for t in times)})"


_question_index: dict[str, dict] = {}


def _rebuild_question_index():
    _question_index.clear()
    for q in trivia_questions + general_trivia_questions:
        _question_index[q["id"]] = q


def load_general_bank() -> list[dict]:
    """The hand-checked general questions plus the downloaded Open Trivia DB set (if there is one)."""
    bank = trivia.load_bank(GENERAL_TRIVIA_QUESTIONS_FILE)
    if GENERAL_TRIVIA_OPENTDB:
        extra, _ = opentdb.load(GENERAL_TRIVIA_OPENTDB_FILE)
        if extra:
            try:
                trivia.validate_bank({"questions": extra})
            except trivia.TriviaBankError as exc:
                print(f"[TRIVIA] Ignoring {GENERAL_TRIVIA_OPENTDB_FILE.name}: {exc}"[:400])
                extra = []
        seen = {q["id"] for q in bank}
        bank = bank + [q for q in extra if q["id"] not in seen]
    return bank


def load_trivia_safely() -> bool:
    """Load both question banks and open the score database. Any problem only turns that game off."""
    global trivia_questions, general_trivia_questions, trivia_store
    if not (TRIVIA_ENABLED or GENERAL_TRIVIA_ENABLED):
        print("[TRIVIA] Off (TRIVIA_ENABLED=false and GENERAL_TRIVIA_ENABLED=false).")
        return False
    try:
        if trivia_store is None:
            trivia_store = trivia.TriviaStore(TRIVIA_DB_FILE, points_correct=TRIVIA_POINTS_CORRECT,
                                              first_bonus=TRIVIA_FIRST_BONUS)
    except Exception as exc:
        print(f"[TRIVIA] Off: {type(exc).__name__}: {exc}")
        return False
    for track in TRIVIA_GAMES:
        if not game_enabled(track):
            print(f"[TRIVIA] {GAME_LABELS[track]}: off.")
            continue
        try:
            bank = trivia.load_bank(TRIVIA_QUESTIONS_FILE) if track == "xrp" else load_general_bank()
        except Exception as exc:
            bank = []
            print(f"[TRIVIA] {GAME_LABELS[track]} off: {type(exc).__name__}: {exc}")
        if track == "xrp":
            trivia_questions = bank
        else:
            general_trivia_questions = bank
        if bank:
            per_day = 1 if track == "xrp" else len(GENERAL_TRIVIA_POST_TIMES)
            print(f"[TRIVIA] {GAME_LABELS[track]}: {len(bank)} questions loaded (about {len(bank) // per_day} days "
                  f"before a repeat); posts {game_times_text(track)} {TRIVIA_TZ_LABEL}.")
    _rebuild_question_index()
    return any(trivia_ready(t) for t in TRIVIA_GAMES)


def trivia_ready(track: str = "xrp") -> bool:
    return game_enabled(track) and trivia_store is not None and bool(game_bank(track))


def trivia_question(question_id: str, post=None) -> Optional[dict]:
    if len(_question_index) != len(trivia_questions) + len(general_trivia_questions) or (
            _question_index and question_id not in _question_index
            and any(q["id"] == question_id for q in trivia_questions + general_trivia_questions)):
        _rebuild_question_index()
    q = _question_index.get(question_id)
    if q is None and post is not None:
        try:
            q = json.loads(post["question_json"]) if post["question_json"] else None
        except (IndexError, KeyError, ValueError):
            q = None
    return q


def find_trivia_channel(track: str = "xrp"):
    channel_id = TRIVIA_CHANNEL_ID if track == "xrp" else GENERAL_TRIVIA_CHANNEL_ID
    channel_name = TRIVIA_CHANNEL_NAME if track == "xrp" else GENERAL_TRIVIA_CHANNEL_NAME
    if channel_id:
        return bot.get_channel(channel_id)
    guild = bot.get_guild(GUILD_ID)
    if guild is None or not channel_name:
        return None
    return next((c for c in guild.text_channels if c.name.casefold() == channel_name.casefold()), None)


class TriviaAnswerView(discord.ui.View):
    """Persistent A-D buttons. One view serves every trivia post in both games; the post is looked up
    by message ID, so the buttons keep working after a restart."""

    def __init__(self, choice_count: int = 4, *, closed: bool = False):
        super().__init__(timeout=None)
        for index in range(choice_count):
            button = discord.ui.Button(label=trivia.LETTERS[index], style=discord.ButtonStyle.primary,
                                       custom_id=f"{TRIVIA_BUTTON_PREFIX}{index}", disabled=closed)
            button.callback = self._make_callback(index)
            self.add_item(button)

    @staticmethod
    def _make_callback(index: int):
        async def callback(interaction: discord.Interaction):
            await handle_trivia_answer(interaction, index)
        return callback


async def handle_trivia_answer(interaction: discord.Interaction, choice: int):
    if trivia_store is None:
        await interaction.response.send_message("Trivia is switched off right now.", ephemeral=True)
        return
    message_id = getattr(interaction.message, "id", None)
    result = trivia_store.record_answer(message_id, interaction.user.id, choice)
    if result.status == "unknown":
        text = "I can't find that question any more. Watch for the next daily question!"
    elif result.status == "closed":
        text = "⏳ That question is closed. The answer is on the post, and a new one comes daily."
    elif result.status == "already":
        picked = trivia.LETTERS[result.previous_choice] if result.previous_choice is not None else "?"
        text = f"You already answered **{picked}** on this one. One answer per person. The answer shows with the next question."
    elif result.correct:
        post = trivia_store.post_by_message(message_id)
        q = trivia_question(post["question_id"], post) if post else None
        bonus = f" (includes +{TRIVIA_FIRST_BONUS} for being first!)" if result.first else ""
        text = f"✅ Correct! **+{result.points} points**{bonus}"
        if q:
            text += f"\n\n{q['explanation']}"
        text += "\n\nKeep it to yourself until the answer is revealed 😉"
    else:
        text = "❌ Not this time. The right answer shows with the next question. Come back tomorrow!"
    if result.status == "recorded":
        text += new_badges_note(refresh_badges(interaction.user.id))
    await interaction.response.send_message(text, ephemeral=True)


def _post_track(post) -> str:
    try:
        return post["track"] or "xrp"
    except (IndexError, KeyError):
        return "xrp"


def build_trivia_embed(post, question: dict, *, previous_line: str = "", titles_line: str = "") -> discord.Embed:
    choices = json.loads(post["choices_json"])
    track = _post_track(post)
    number = trivia_store.post_number(post) if trivia_store else post["id"]
    embed = discord.Embed(title=f"{GAME_EMOJI[track]} Daily {GAME_LABELS[track]} #{number}",
                          description=question["question"],
                          color=discord.Color.gold() if track == "xrp" else discord.Color.blue())
    embed.add_field(name="Choices", value="\n".join(f"**{trivia.LETTERS[i]}.** {c}" for i, c in enumerate(choices)),
                    inline=False)
    if previous_line:
        embed.add_field(name="Last question", value=previous_line[:1024], inline=False)
    if titles_line:
        embed.add_field(name="Titles", value=titles_line[:1024], inline=False)
    bonus = f", first correct +{TRIVIA_FIRST_BONUS}" if TRIVIA_FIRST_BONUS else ""
    board = "/trivia-leaderboard" if track == "xrp" else "/trivia-leaderboard game:General"
    embed.set_footer(text=f"Tap a letter. One answer each. Correct = {TRIVIA_POINTS_CORRECT} pts{bonus}. "
                          f"Answer revealed with the next question. {board}")
    return embed


def build_trivia_reveal_embed(post, question: Optional[dict]) -> discord.Embed:
    choices = json.loads(post["choices_json"])
    track = _post_track(post)
    answered, correct = trivia_store.post_stats(post["id"]) if trivia_store else (0, 0)
    letter = trivia.LETTERS[post["answer_index"]]
    number = trivia_store.post_number(post) if trivia_store else post["id"]
    embed = discord.Embed(title=f"{GAME_EMOJI[track]} Daily {GAME_LABELS[track]} #{number} (closed)",
                          description=question["question"] if question else "This question was retired.",
                          color=discord.Color.dark_gold() if track == "xrp" else discord.Color.dark_blue())
    embed.add_field(name="Choices", value="\n".join(f"**{trivia.LETTERS[i]}.** {c}" for i, c in enumerate(choices)),
                    inline=False)
    embed.add_field(name="Answer", value=f"**{letter}. {choices[post['answer_index']]}**", inline=False)
    if question:
        embed.add_field(name="Why", value=question["explanation"][:1024], inline=False)
        embed.set_footer(text=f"{correct} of {answered} got it right • Source: {question['source']}"[:2048])
    return embed


def reveal_line(post, question: Optional[dict]) -> str:
    choices = json.loads(post["choices_json"])
    answered, correct = trivia_store.post_stats(post["id"])
    letter = trivia.LETTERS[post["answer_index"]]
    return (f"#{trivia_store.post_number(post)}: **{letter}. {choices[post['answer_index']]}** "
            f"({correct} of {answered} got it right)")


async def close_open_trivia_posts(track: str = "xrp") -> str:
    """Close earlier questions of this game, edit their posts to show the answer, and return a line for the new post."""
    line = ""
    for post in trivia_store.open_posts(track):
        trivia_store.close_post(post["id"])
        question = trivia_question(post["question_id"], post)
        line = reveal_line(post, question)
        channel = bot.get_channel(post["channel_id"]) if post["channel_id"] else None
        if channel is None or not post["message_id"]:
            continue
        try:
            message = await channel.fetch_message(post["message_id"])
            await message.edit(embed=build_trivia_reveal_embed(post, question),
                               view=TriviaAnswerView(len(json.loads(post["choices_json"])), closed=True))
        except (discord.NotFound, discord.Forbidden, discord.HTTPException) as exc:
            print(f"[TRIVIA] Couldn't update post #{post['id']}: {type(exc).__name__}")
    return line


async def post_trivia_question(channel, *, now: Optional[datetime] = None, track: str = "xrp") -> Optional[int]:
    """Reveal the previous question of this game and post a new one. Returns the post's ID."""
    if not trivia_ready(track):
        return None
    async with _trivia_post_lock:
        now = now or datetime.now(timezone.utc)
        await maybe_post_year_end(channel, track, now)
        previous = await close_open_trivia_posts(track)
        titles_line = ""
        if track == "xrp":
            award_trivia_champions(now)
        else:
            titles_line = await update_general_titles(now=now)
        question = trivia_store.pick_question(game_bank(track), track=track)
        choices, answer_index = trivia_store.shuffled_choices(question)
        day = trivia.local_day(now, TRIVIA_TZ).isoformat()
        post_id = trivia_store.create_post(question["id"], choices, answer_index, day, channel.id, now=now, track=track,
                                           question=question)
        post = trivia_store.get_post(post_id)
        try:
            message = await channel.send(embed=build_trivia_embed(post, question, previous_line=previous,
                                                                  titles_line=titles_line),
                                         view=TriviaAnswerView(len(choices)))
        except (discord.Forbidden, discord.HTTPException) as exc:
            trivia_store.delete_post(post_id)
            print(f"[TRIVIA] Couldn't post in #{getattr(channel, 'name', channel)}: {type(exc).__name__}. "
                  "The bot needs View Channel, Send Messages and Embed Links there.")
            return None
        trivia_store.set_message(post_id, message.id, channel.id)
        print(f"[TRIVIA] Posted {GAME_LABELS[track]} #{trivia_store.post_number(post)} ({question['id']}) "
              f"in #{getattr(channel, 'name', channel)}.")
        return post_id


_trivia_warned: set = set()
_trivia_retry_after: dict = {}


@tasks.loop(minutes=1)
async def trivia_scheduler():
    now = datetime.now(timezone.utc)
    for track in TRIVIA_GAMES:
        if not trivia_ready(track):
            continue
        if track == "xrp":
            due = trivia.is_post_due(now, TRIVIA_TZ, TRIVIA_POST_TIME, trivia_store.last_post_day(track))
        else:
            due = trivia.is_slot_due(now, TRIVIA_TZ, GENERAL_TRIVIA_POST_TIMES, trivia_store.last_posted_at(track))
        if not due:
            continue
        channel = find_trivia_channel(track)
        if channel is None:
            if track not in _trivia_warned:
                _trivia_warned.add(track)
                name = TRIVIA_CHANNEL_NAME if track == "xrp" else GENERAL_TRIVIA_CHANNEL_NAME
                env = "TRIVIA_CHANNEL_ID" if track == "xrp" else "GENERAL_TRIVIA_CHANNEL_ID"
                print(f"[TRIVIA] No channel for {GAME_LABELS[track]}. Create #{name} or set {env} in .env.")
            continue
        _trivia_warned.discard(track)
        if now.timestamp() < _trivia_retry_after.get(track, 0):
            continue
        if await post_trivia_question(channel, now=now, track=track) is None:
            _trivia_retry_after[track] = now.timestamp() + 30 * 60  # don't retry a failing post every minute


@trivia_scheduler.before_loop
async def _trivia_wait_until_ready():
    await bot.wait_until_ready()


def build_leaderboard_embed(rows: list[dict], title: str, viewer_id: Optional[int] = None,
                            viewer_stats: Optional[dict] = None, track: str = "xrp") -> discord.Embed:
    embed = discord.Embed(title=title, color=discord.Color.gold() if track == "xrp" else discord.Color.blue())
    if not rows:
        embed.description = "No points yet. Answer the daily question to get on the board!"
    else:
        medals = {1: "🥇", 2: "🥈", 3: "🥉"}
        earned = badge_store.earned_many(r["user_id"] for r in rows) if badge_store else {}
        held = badge_store.titles() if (badge_store and track == "general") else {}
        lines = []
        for i, r in enumerate(rows, start=1):
            icons = badges.badge_icons(earned.get(r["user_id"], set()) | ({held[r["user_id"]]} if r["user_id"] in held else set()))
            lines.append(f"{medals.get(i, f'`{i:>2}.`')} <@{r['user_id']}> **{r['points']} pts** "
                         f"({r['correct']} right of {r['answered']})" + (f" {icons}" if icons else ""))
        embed.description = "\n".join(lines)
    if track == "general":
        embed.add_field(name="Titles", value="🧠 Genius = 1st • 🎓 Savant = 2nd • 💡 Smart = 3rd • "
                                             "🏅 Participation Trophy = everyone else who plays", inline=False)
    if viewer_stats is not None:
        rank = f"#{viewer_stats['rank']} of {viewer_stats['players']}" if viewer_stats.get("rank") else "not ranked yet"
        label = viewer_stats.get("label")
        pts = (f"{viewer_stats.get('period_points', 0)} pts {label}" if label and label != "all time"
               else f"{viewer_stats['points']} pts all-time")
        embed.set_footer(text=f"You: {rank} • {pts} • streak {viewer_stats['streak']}")
    return embed


PERIOD_CHOICES = [app_commands.Choice(name="This week", value="week"),
                  app_commands.Choice(name="This month", value="month"),
                  app_commands.Choice(name="All time", value="all")]


def period_winner_line(track: str, kind: str, back: int, now: Optional[datetime] = None) -> str:
    since, until, label = trivia.period_range(kind, back, now or datetime.now(timezone.utc), TRIVIA_TZ)
    rows = trivia_store.leaderboard(limit=1, since=since, until=until, track=track)
    if not rows:
        return f"{label[:1].upper()}{label[1:]}: no winner"
    r = rows[0]
    return f"{label[:1].upper()}{label[1:]}: <@{r['user_id']}> ({r['points']} pts)"


def champions_field(track: str, now: Optional[datetime] = None) -> str:
    """Last week's and last month's winners, shown under every leaderboard."""
    return "🏆 " + period_winner_line(track, "week", 1, now) + "\n👑 " + period_winner_line(track, "month", 1, now)


@bot.tree.command(name="trivia-leaderboard", description="Daily trivia: weekly, monthly or all-time leaderboard")
@app_commands.describe(period="This week, this month (default) or all time",
                       game="XRP trivia (default) or general trivia",
                       back="See an earlier board: 1 = last week/month, 2 = the one before, and so on")
@app_commands.choices(period=PERIOD_CHOICES, game=GAME_CHOICES)
async def trivia_leaderboard(interaction: discord.Interaction, period: Optional[app_commands.Choice[str]] = None,
                             game: Optional[app_commands.Choice[str]] = None,
                             back: app_commands.Range[int, 0, 104] = 0):
    if trivia_store is None:
        await interaction.response.send_message("Trivia is switched off right now.", ephemeral=True)
        return
    track = game.value if game is not None else "xrp"
    kind = period.value if period is not None else "month"
    now = datetime.now(timezone.utc)
    since, until, label = trivia.period_range(kind, back if kind != "all" else 0, now, TRIVIA_TZ)
    rows = trivia_store.leaderboard(limit=10, since=since, until=until, track=track)
    title = f"🏆 {GAME_LABELS[track]} Leaderboard ({label})"
    stats = trivia_store.user_stats(interaction.user.id, since=since, until=until, track=track)
    stats["label"] = label
    embed = build_leaderboard_embed(rows, title, interaction.user.id, stats, track=track)
    embed.add_field(name="Past winners", value=champions_field(track, now)[:1024], inline=False)
    await interaction.response.send_message(embed=embed)


def build_year_end_embed(track: str, year: int, now: Optional[datetime] = None) -> discord.Embed:
    awards = trivia_store.year_awards(track, year, TRIVIA_TZ, now)
    embed = discord.Embed(title=f"🎆 {GAME_LABELS[track]}: {year} Champions",
                          color=discord.Color.gold() if track == "xrp" else discord.Color.blue())

    def who(ids):
        return " and ".join(f"<@{u}>" for u in ids) if ids else "nobody yet"
    embed.add_field(name="👑 Most months won",
                    value=f"{who(awards['most_months'])}" + (f" ({awards['most_months_count']} of "
                    f"{len(awards['months'])})" if awards["most_months"] else ""), inline=False)
    embed.add_field(name="🏆 Most weeks won",
                    value=f"{who(awards['most_weeks'])}" + (f" ({awards['most_weeks_count']} of "
                    f"{len(awards['weeks'])})" if awards["most_weeks"] else ""), inline=False)
    month_lines = [f"{start.strftime('%b')}: <@{uid}>" for start, uid in awards["months"] if uid]
    if month_lines:
        embed.add_field(name="Monthly winners", value=" • ".join(month_lines)[:1024], inline=False)
    embed.set_footer(text="Ties for most wins go to whoever scored more points that year; still tied = shared title.")
    return embed


async def maybe_post_year_end(channel, track: str, now: datetime) -> bool:
    """On the first question of a new year, post last year's champions in the game's channel first."""
    last = trivia_store.last_posted_at(track)
    if not last:
        return False
    last_year = datetime.fromisoformat(last).astimezone(TRIVIA_TZ).year
    this_year = now.astimezone(TRIVIA_TZ).year
    if last_year >= this_year:
        return False
    try:
        await channel.send(embed=build_year_end_embed(track, this_year - 1, now))
        return True
    except (discord.Forbidden, discord.HTTPException) as exc:
        print(f"[TRIVIA] Couldn't post the year-end champions: {type(exc).__name__}")
        return False


@bot.tree.command(name="trivia-champions", description="Daily trivia: winners of past weeks and months, and yearly champions")
@app_commands.describe(game="XRP trivia (default) or general trivia",
                       year="Show a year's champions (most months and most weeks won), e.g. 2026")
@app_commands.choices(game=GAME_CHOICES)
async def trivia_champions(interaction: discord.Interaction, game: Optional[app_commands.Choice[str]] = None,
                           year: Optional[app_commands.Range[int, 2026, 2100]] = None):
    if trivia_store is None:
        await interaction.response.send_message("Trivia is switched off right now.", ephemeral=True)
        return
    track = game.value if game is not None else "xrp"
    now = datetime.now(timezone.utc)
    if year is not None:
        await interaction.response.send_message(embed=build_year_end_embed(track, year, now))
        return
    weeks = [period_winner_line(track, "week", b, now) for b in range(1, 9)]
    months = [period_winner_line(track, "month", b, now) for b in range(1, 7)]
    embed = discord.Embed(title=f"🏆 {GAME_LABELS[track]} Hall of Champions",
                          color=discord.Color.gold() if track == "xrp" else discord.Color.blue())
    embed.add_field(name="Weekly winners (last 8 weeks)", value="\n".join(weeks)[:1024], inline=False)
    embed.add_field(name="Monthly winners (last 6 months)", value="\n".join(months)[:1024], inline=False)
    embed.set_footer(text="Older boards: /trivia-leaderboard period:This week back:3 (or This month back:2)")
    await interaction.response.send_message(embed=embed)


@bot.tree.command(name="trivia-stats", description="Daily trivia: your points, rank and streak")
@app_commands.describe(game="XRP trivia (default) or general trivia")
@app_commands.choices(game=GAME_CHOICES)
async def trivia_stats(interaction: discord.Interaction, game: Optional[app_commands.Choice[str]] = None):
    if trivia_store is None:
        await interaction.response.send_message("Trivia is switched off right now.", ephemeral=True)
        return
    track = game.value if game is not None else "xrp"
    s = trivia_store.user_stats(interaction.user.id, track=track)
    rank = f"#{s['rank']} of {s['players']}" if s["rank"] else "not ranked yet"
    text = (f"{GAME_EMOJI[track]} **Your {GAME_LABELS[track]} stats**\nPoints: **{s['points']}** • Rank: **{rank}**\n"
            f"Right answers: **{s['correct']}** of {s['answered']} • Current streak: **{s['streak']}**")
    if track == "general" and badge_store is not None:
        held = badge_store.title_of(interaction.user.id)
        if held:
            t = badges.TITLE_BY_ID[held]
            text += f"\nTitle: {t.emoji} **{t.name}**"
    await interaction.response.send_message(text, ephemeral=True)


@bot.tree.command(name="trivia-reset", description="Mods: clear a member's answer on the open question so they can answer again")
@app_commands.describe(member="Whose answer to clear (leave empty for your own)", game="XRP trivia (default) or general trivia")
@app_commands.choices(game=GAME_CHOICES)
async def trivia_reset(interaction: discord.Interaction, member: Optional[discord.Member] = None,
                       game: Optional[app_commands.Choice[str]] = None):
    if not can_manage_genius(interaction):
        await interaction.response.send_message("Only moderators can reset trivia answers.", ephemeral=True)
        return
    if trivia_store is None:
        await interaction.response.send_message("Trivia is switched off right now.", ephemeral=True)
        return
    track = game.value if game is not None else "xrp"
    target = member or interaction.user
    self_reset = target.id == interaction.user.id
    who = "your" if self_reset else f"{target.mention}'s"
    result = trivia_store.reset_answer(target.id, track)
    if result is None:
        text = f"There's no open {GAME_LABELS[track]} question right now."
    elif result["choice"] is None:
        text = (f"Nothing to clear: {'you have' if self_reset else target.mention + ' has'} no answer on "
                f"{GAME_LABELS[track]} #{trivia_store.post_number(result['post'])} yet.")
    else:
        letter = trivia.LETTERS[result["choice"]]
        lost = f" and took back {result['points']} points" if result["points"] else ""
        text = (f"Cleared {who} answer (**{letter}**) on {GAME_LABELS[track]} #{trivia_store.post_number(result['post'])}{lost}. "
                "They can tap a letter again.")
    print(f"[TRIVIA] {interaction.user} reset {target}'s answer on {GAME_LABELS[track]}.")
    await interaction.response.send_message(text, ephemeral=True)


@bot.tree.command(name="trivia-post", description="Mods: post a trivia question now (reveals the last one)")
@app_commands.describe(game="XRP trivia (default) or general trivia")
@app_commands.choices(game=GAME_CHOICES)
async def trivia_post(interaction: discord.Interaction, game: Optional[app_commands.Choice[str]] = None):
    if not can_manage_genius(interaction):
        await interaction.response.send_message("Only moderators can post trivia.", ephemeral=True)
        return
    track = game.value if game is not None else "xrp"
    if not trivia_ready(track):
        await interaction.response.send_message("That trivia game is off or its question file didn't load. "
                                                "Check the bot's console.", ephemeral=True)
        return
    channel = find_trivia_channel(track) or interaction.channel
    await interaction.response.defer(ephemeral=True)
    post_id = await post_trivia_question(channel, track=track)
    if post_id:
        await interaction.followup.send(f"Posted {GAME_LABELS[track]} #{trivia_store.post_number(trivia_store.get_post(post_id))} "
                                        f"in {channel.mention}.", ephemeral=True)
    else:
        await interaction.followup.send("Couldn't post. The bot needs Send Messages and Embed Links in that channel.",
                                        ephemeral=True)


# ---------------------------------------------------------------- Open Trivia DB download

_opentdb_task = None


def opentdb_needs_download(now: Optional[datetime] = None) -> bool:
    if not (GENERAL_TRIVIA_ENABLED and GENERAL_TRIVIA_OPENTDB):
        return False
    questions, when = opentdb.load(GENERAL_TRIVIA_OPENTDB_FILE)
    if not questions or when is None:
        return True
    now = now or datetime.now(timezone.utc)
    return (now - when).days >= GENERAL_TRIVIA_REFRESH_DAYS


async def download_opentdb_questions(fetch=None) -> int:
    """Download (or refresh) the Open Trivia DB set in the background, then reload the general bank.
    Keeps the old file if anything goes wrong. Returns how many questions the general game now has."""
    global general_trivia_questions
    print("[TRIVIA] Downloading Open Trivia DB questions for general trivia (about 7 minutes, runs in the background).")
    try:
        questions = await opentdb.download_all(fetch or opentdb.aiohttp_fetch, GENERAL_TRIVIA_CATEGORIES)
        if len(questions) < 100:
            raise RuntimeError(f"only {len(questions)} questions came back")
        old, _ = opentdb.load(GENERAL_TRIVIA_OPENTDB_FILE)
        merged = {q["id"]: q for q in old}
        merged.update({q["id"]: q for q in questions})
        opentdb.save(GENERAL_TRIVIA_OPENTDB_FILE, list(merged.values()))
    except Exception as exc:
        print(f"[TRIVIA] Open Trivia DB download failed ({type(exc).__name__}: {exc}). General trivia keeps "
              "using the questions it already has; the bot tries again at the next start.")
        return len(general_trivia_questions)
    try:
        general_trivia_questions = load_general_bank()
    except Exception as exc:
        print(f"[TRIVIA] Couldn't reload general trivia: {type(exc).__name__}: {exc}")
    _rebuild_question_index()
    days = len(general_trivia_questions) // max(1, len(GENERAL_TRIVIA_POST_TIMES))
    print(f"[TRIVIA] General Trivia: {len(general_trivia_questions)} questions now (about {days} days before a repeat).")
    return len(general_trivia_questions)


def start_opentdb_download_if_needed():
    global _opentdb_task
    if _opentdb_task is not None and not _opentdb_task.done():
        return
    if opentdb_needs_download():
        _opentdb_task = asyncio.get_running_loop().create_task(download_opentdb_questions())


# ---------------------------------------------------------------- moving general trivia titles

def title_period_start(now: Optional[datetime] = None) -> Optional[datetime]:
    """Start of the board the titles follow: this month (default), this week, or None for all time."""
    since, _, _ = trivia.period_range(GENERAL_TRIVIA_TITLES_PERIOD, 0, now or datetime.now(timezone.utc), TRIVIA_TZ)
    return since


async def update_general_titles(*, now: Optional[datetime] = None, announce: bool = True) -> str:
    """Give Genius/Savant/Smart to the general trivia top 3 and Participation Trophy to everyone else who
    plays, moving titles (and roles) from whoever lost a spot. Returns a line for the next question post."""
    if trivia_store is None or badge_store is None:
        return ""
    current = badge_store.titles()
    holders = {uid: badges.PODIUM_TITLES.index(t) + 1 for uid, t in current.items() if t in badges.PODIUM_TITLES}
    podium = trivia_store.podium("general", since=title_period_start(now), holders=holders)
    assignment = badges.assign_titles(podium, trivia_store.players("general"))
    gained, lost = badge_store.set_titles(assignment, now=now)
    for uid, title in lost:
        await remove_badge_role(uid, title)
    for uid, title in gained:
        await grant_badge_roles(uid, [title])
    if not announce or not podium:
        return ""
    new_ids = {uid for uid, _ in gained}
    parts = []
    for i, uid in enumerate(podium):
        t = badges.TITLE_BY_ID[badges.PODIUM_TITLES[i]]
        parts.append(f"{t.emoji} {t.name}: <@{uid}>" + (" (new!)" if uid in new_ids else ""))
    return "\n".join(parts)


# ============================================================
# ACHIEVEMENT BADGES (see badges.py)
# ============================================================

badge_store: Optional[badges.BadgeStore] = None


def load_badges_safely() -> bool:
    global badge_store
    if not BADGES_ENABLED:
        print("[BADGES] Off (BADGES_ENABLED=false).")
        return False
    try:
        if badge_store is None:
            badge_store = badges.BadgeStore(BADGES_DB_FILE)
    except Exception as exc:
        badge_store = None
        print(f"[BADGES] Off: {type(exc).__name__}: {exc}")
        return False
    print(f"[BADGES] On: {', '.join(b.name for b in badges.BADGES)}.")
    return True


def note_research(user_id: int) -> None:
    """Count a /genius, /genius-search or /academy use toward XRP Rookie and Crypto Researcher. Never fails a command."""
    if badge_store is None:
        return
    try:
        badge_store.bump(user_id, "research")
        refresh_badges(user_id)
    except Exception as exc:
        print(f"[BADGES] Couldn't count research: {type(exc).__name__}: {exc}")


def refresh_badges(user_id: int) -> list:
    if badge_store is None:
        return []
    try:
        new = badge_store.refresh(user_id, trivia_store)
    except Exception as exc:
        print(f"[BADGES] Couldn't update badges: {type(exc).__name__}: {exc}")
        return []
    if new:
        queue_badge_roles(user_id, [b.id for b in new])
    return new


def award_trivia_champions(now: Optional[datetime] = None) -> list[int]:
    if badge_store is None or trivia_store is None:
        return []
    try:
        winners = trivia_store.monthly_winners(now or datetime.now(timezone.utc), TRIVIA_TZ)
        awarded = badge_store.award_champions(winners)
        for uid in awarded:
            queue_badge_roles(uid, ["trivia-champion"])
        return awarded
    except Exception as exc:
        print(f"[BADGES] Couldn't award Trivia Champion: {type(exc).__name__}: {exc}")
        return []


def new_badges_note(new: list) -> str:
    if not new:
        return ""
    return "\n\n" + "\n".join(f"🏅 New badge: {b.emoji} **{b.name}**! See yours with `/badges`." for b in new)


def build_badges_embed(user) -> discord.Embed:
    earned = badge_store.earned(user.id)
    progress = badge_store.progress(user.id, trivia_store)
    name = getattr(user, "display_name", None) or getattr(user, "name", "Member")
    embed = discord.Embed(title=f"🏅 Badges: {name}", color=discord.Color.teal(),
                          description=f"**{len(earned)} of {len(badges.BADGES)}** earned.")
    for badge in badges.BADGES:
        if badge.id in earned:
            when = earned[badge.id][:10]
            value = f"✅ Earned {when}"
        else:
            value = badge.how
            if badge.goal > 1 and badge.id in progress:
                value += f"\nProgress: **{progress[badge.id]}/{badge.goal}**"
        embed.add_field(name=f"{badge.emoji} {badge.name}", value=value[:1024], inline=False)
    held = badge_store.title_of(user.id)
    if held:
        t = badges.TITLE_BY_ID[held]
        embed.add_field(name="General trivia title", value=f"{t.emoji} **{t.name}** (held now). {t.how}", inline=False)
    else:
        embed.add_field(name="General trivia titles", value="🧠 Genius, 🎓 Savant and 💡 Smart go to the top 3 on the "
                        "general trivia leaderboard and move when someone passes them. 🏅 Participation Trophy goes "
                        "to everyone else who plays.", inline=False)
    return embed


@bot.tree.command(name="badges", description="Your achievement badges and how to earn the rest")
@app_commands.describe(member="Someone else's badges (leave empty for your own)")
async def badges_command(interaction: discord.Interaction, member: Optional[discord.Member] = None):
    if badge_store is None:
        await interaction.response.send_message("Badges are switched off right now.", ephemeral=True)
        return
    target = member or interaction.user
    if not getattr(target, "bot", False):
        refresh_badges(target.id)
    await interaction.response.send_message(embed=build_badges_embed(target),
                                            ephemeral=True)


# ---------------------------------------------------------------- badge roles

_badge_role_warnings: set[str] = set()
_badge_role_tasks: set = set()


def badge_role_name(badge_id: str) -> str:
    """Role name for a badge: BADGE_ROLE_<ID> in .env (e.g. BADGE_ROLE_TRIVIA_CHAMPION), else the badge name."""
    env = "BADGE_ROLE_" + badge_id.upper().replace("-", "_")
    return (os.getenv(env) or "").strip() or badges.ALL_BY_ID[badge_id].name


def _warn_roles_once(key: str, text: str) -> None:
    if key not in _badge_role_warnings:
        _badge_role_warnings.add(key)
        print(f"[BADGES] Roles: {text}")


def _role_below_bot(guild, role) -> bool:
    me = getattr(guild, "me", None)
    top = getattr(me, "top_role", None)
    if top is None:
        return False
    return getattr(role, "position", 0) < getattr(top, "position", 0)


def _can_manage_roles(guild) -> bool:
    me = getattr(guild, "me", None)
    perms = getattr(me, "guild_permissions", None)
    if not (perms and (getattr(perms, "manage_roles", False) or getattr(perms, "administrator", False))):
        _warn_roles_once("perm", "Genius Bot needs the Manage Roles permission to give badge roles. "
                                 "Server Settings > Roles > Genius Bot > turn on Manage Roles.")
        return False
    return True


_badge_role_cache: dict[tuple, object] = {}
_badge_role_lock: Optional[asyncio.Lock] = None


async def get_badge_role(guild, badge_id: str):
    """Find the badge's role by name (any case), or create it if allowed. None if it can't be used."""
    global _badge_role_lock
    if _badge_role_lock is None or getattr(_badge_role_lock, "_loop", None) not in (None, asyncio.get_running_loop()):
        _badge_role_lock = asyncio.Lock()
    async with _badge_role_lock:  # two badges earned at once must not create the same role twice
        return await _get_badge_role_locked(guild, badge_id)


async def _get_badge_role_locked(guild, badge_id: str):
    name = badge_role_name(badge_id)
    key = (getattr(guild, "id", 0), name.casefold())
    role = next((r for r in getattr(guild, "roles", []) if r.name.casefold() == name.casefold()), None)
    if role is None and key in _badge_role_cache:
        cached = _badge_role_cache[key]
        role = guild.get_role(cached.id) if hasattr(guild, "get_role") else cached
        role = role or cached
    if role is None:
        if not BADGE_ROLES_CREATE:
            _warn_roles_once(f"missing:{name}", f"no role named '{name}'. Create it, or set BADGE_ROLES_CREATE=true.")
            return None
        try:
            role = await guild.create_role(
                name=name, colour=discord.Colour(badges.ROLE_COLORS.get(badge_id, 0)), hoist=BADGE_ROLES_HOIST,
                mentionable=False, reason="Genius Bot badge role")
            _badge_role_cache[key] = role
            print(f"[BADGES] Roles: created '{name}'.")
        except (discord.Forbidden, discord.HTTPException) as exc:
            _warn_roles_once(f"create:{name}", f"couldn't create '{name}' ({type(exc).__name__}). "
                                               "Check Manage Roles, or create the role yourself.")
            return None
    if getattr(role, "managed", False) or not _role_below_bot(guild, role):
        _warn_roles_once(f"order:{name}", f"'{name}' sits above Genius Bot's role. In Server Settings > Roles, "
                                          "drag Genius Bot's role above the badge roles.")
        return None
    return role


async def _get_member(guild, user_id: int):
    member = guild.get_member(user_id) if hasattr(guild, "get_member") else None
    if member is None:
        try:
            member = await guild.fetch_member(user_id)
        except (discord.NotFound, discord.Forbidden, discord.HTTPException):
            return None  # left the server
    return member


async def grant_badge_roles(user_id: int, badge_ids: list, guild=None) -> list:
    """Give the member the roles for these badges. Returns the role names added. Never raises."""
    if not BADGE_ROLES_ENABLED or not badge_ids:
        return []
    guild = guild or bot.get_guild(GUILD_ID)
    if guild is None or not _can_manage_roles(guild):
        return []
    try:
        member = await _get_member(guild, user_id)
        if member is None or getattr(member, "bot", False):
            return []
        roles = [r for r in [await get_badge_role(guild, b) for b in badge_ids] if r is not None]
        have = {getattr(r, "id", None) for r in getattr(member, "roles", [])}
        missing = [r for r in roles if r.id not in have]
        if missing:
            await member.add_roles(*missing, reason="Genius Bot badge earned")
        return [r.name for r in missing]
    except (discord.Forbidden, discord.HTTPException) as exc:
        _warn_roles_once("add", f"couldn't give a badge role ({type(exc).__name__}). Check Manage Roles and role order.")
    except Exception as exc:
        print(f"[BADGES] Roles: unexpected {type(exc).__name__}: {exc}")
    return []


async def remove_badge_role(user_id: int, badge_id: str, guild=None) -> bool:
    if not BADGE_ROLES_ENABLED:
        return False
    guild = guild or bot.get_guild(GUILD_ID)
    if guild is None or not _can_manage_roles(guild):
        return False
    name = badge_role_name(badge_id).casefold()
    try:
        member = await _get_member(guild, user_id)
        role = next((r for r in getattr(member, "roles", []) if r.name.casefold() == name), None) if member else None
        if role is None or not _role_below_bot(guild, role):
            return False
        await member.remove_roles(role, reason="Genius Bot badge taken back")
        return True
    except (discord.Forbidden, discord.HTTPException) as exc:
        _warn_roles_once("remove", f"couldn't remove a badge role ({type(exc).__name__}).")
    return False


def queue_badge_roles(user_id: int, badge_ids: list) -> None:
    """Hand role changes to the event loop from sync code (badge checks). Skipped when no loop is running."""
    if not BADGE_ROLES_ENABLED or not badge_ids:
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    task = loop.create_task(grant_badge_roles(user_id, list(badge_ids)))
    _badge_role_tasks.add(task)
    task.add_done_callback(_badge_role_tasks.discard)


async def backfill_badge_roles(guild=None) -> int:
    """On startup, give roles for badges earned before roles were on (or while the bot couldn't). Returns roles added."""
    if not BADGE_ROLES_ENABLED or badge_store is None:
        return 0
    guild = guild or bot.get_guild(GUILD_ID)
    if guild is None or not _can_manage_roles(guild):
        return 0
    if trivia_store is not None:
        await update_general_titles(announce=False)  # titles may have moved while the bot was off
    by_user: dict[int, list] = {}
    for uid, badge_id in badge_store.all_earned():
        by_user.setdefault(uid, []).append(badge_id)
    for uid, title in badge_store.titles().items():
        by_user.setdefault(uid, []).append(title)
    added = 0
    for uid, ids in by_user.items():
        added += len(await grant_badge_roles(uid, ids, guild=guild))
    print(f"[BADGES] Roles: on, {added} role(s) given at startup for {len(by_user)} member(s) with badges.")
    return added


MANUAL_BADGE_CHOICES = [app_commands.Choice(name=b.name, value=b.id) for b in badges.MANUAL_BADGES]


@bot.tree.command(name="badge-give", description="Mods: give a member a badge (Scam Hunter)")
@app_commands.describe(member="Who gets it", badge="Which badge")
@app_commands.choices(badge=MANUAL_BADGE_CHOICES)
async def badge_give(interaction: discord.Interaction, member: discord.Member, badge: app_commands.Choice[str]):
    if not can_manage_genius(interaction):
        await interaction.response.send_message("Only moderators can give badges.", ephemeral=True)
        return
    if badge_store is None:
        await interaction.response.send_message("Badges are switched off right now.", ephemeral=True)
        return
    info = badges.BY_ID[badge.value]
    if badge_store.award(member.id, badge.value, by=interaction.user.id):
        await grant_badge_roles(member.id, [badge.value])
        await interaction.response.send_message(
            f"{info.emoji} {member.mention} earned **{info.name}**! Thanks for keeping the server safe.")
    else:
        await interaction.response.send_message(f"{member.mention} already has **{info.name}**.", ephemeral=True)


@bot.tree.command(name="badge-take", description="Mods: take back a badge a mod gave (Scam Hunter)")
@app_commands.describe(member="Whose badge", badge="Which badge")
@app_commands.choices(badge=MANUAL_BADGE_CHOICES)
async def badge_take(interaction: discord.Interaction, member: discord.Member, badge: app_commands.Choice[str]):
    if not can_manage_genius(interaction):
        await interaction.response.send_message("Only moderators can take badges back.", ephemeral=True)
        return
    if badge_store is None:
        await interaction.response.send_message("Badges are switched off right now.", ephemeral=True)
        return
    info = badges.BY_ID[badge.value]
    removed = badge_store.revoke(member.id, badge.value)
    if removed:
        await remove_badge_role(member.id, badge.value)
    await interaction.response.send_message(
        f"Took **{info.name}** from {member.mention}." if removed else f"{member.mention} doesn't have **{info.name}**.",
        ephemeral=True)


# ============================================================
# WELCOME MESSAGE
# ============================================================

recently_welcomed: dict[int, float] = {}
WELCOME_REPEAT_SECONDS = 6 * 3600


def find_welcome_channel(guild):
    if WELCOME_CHANNEL_ID:
        channel = guild.get_channel(WELCOME_CHANNEL_ID) if hasattr(guild, "get_channel") else None
        return channel or bot.get_channel(WELCOME_CHANNEL_ID)
    if WELCOME_CHANNEL_NAME:
        named = next((c for c in getattr(guild, "text_channels", [])
                      if c.name.casefold() == WELCOME_CHANNEL_NAME.casefold()), None)
        if named:
            return named
    return getattr(guild, "system_channel", None)


async def send_welcome(member) -> bool:
    if not WELCOME_ENABLED or getattr(member, "bot", False):
        return False
    guild = member.guild
    if GUILD_ID and getattr(guild, "id", GUILD_ID) != GUILD_ID:
        return False
    now = asyncio.get_running_loop().time()
    if now - recently_welcomed.get(member.id, -WELCOME_REPEAT_SECONDS - 1) < WELCOME_REPEAT_SECONDS:
        return False
    channel = find_welcome_channel(guild)
    if channel is None:
        print(f"[WELCOME] No channel. Create #{WELCOME_CHANNEL_NAME}, set WELCOME_CHANNEL_ID, "
              "or pick a System Messages channel in Server Settings > Overview.")
        return False
    text = welcome.build_welcome_text(
        member.mention, guild.name, channels=welcome.resolve_channels(guild, WELCOME_CHANNELS),
        products=WELCOME_PRODUCTS, shop_link=WELCOME_SHOP_LINK, trivia_on=any(trivia_ready(t) for t in TRIVIA_GAMES),
        extra_line=WELCOME_EXTRA_LINE)
    try:
        # The one message that pings: only the new member, never @everyone or roles.
        await channel.send(text, allowed_mentions=discord.AllowedMentions(everyone=False, roles=False, users=[member]))
    except (discord.Forbidden, discord.HTTPException) as exc:
        print(f"[WELCOME] Couldn't post in #{getattr(channel, 'name', channel)}: {type(exc).__name__}")
        return False
    recently_welcomed[member.id] = now
    return True


@bot.event
async def on_member_join(member: discord.Member):
    # With Discord's Rules Screening on, new members are "pending" until they accept the rules.
    # Welcome them once they do (on_member_update) so the tag lands when they can actually chat.
    if getattr(member, "pending", False):
        return
    await send_welcome(member)


@bot.event
async def on_member_update(before: discord.Member, after: discord.Member):
    if getattr(before, "pending", False) and not getattr(after, "pending", False):
        await send_welcome(after)


# ============================================================
# COMMAND ERROR HANDLER
# ============================================================

@bot.tree.error
async def on_app_command_error(
    interaction: discord.Interaction,
    error: app_commands.AppCommandError,
):
    print(f"[COMMAND ERROR] {type(error).__name__}: {error}")
    if interaction.response.is_done():
        await interaction.followup.send(
            f"Something went wrong while running that command. Please try again; the error was logged for the bot owner.",
            ephemeral=True,
        )
    else:
        await interaction.response.send_message(
            f"Something went wrong while running that command. Please try again; the error was logged for the bot owner.",
            ephemeral=True,
        )


# ============================================================
# STARTUP
# ============================================================

def load_startup_data():
    """Everything main() loads before connecting. Trivia and badges only turn themselves off on a problem."""
    load_genius_data()
    load_curated_resources()
    load_academy_guides()
    load_placement_tests_safely()
    load_trivia_safely()
    load_badges_safely()


def main():
    if not TOKEN:
        raise RuntimeError(
            "DISCORD_BOT_TOKEN is missing from .env"
        )

    if GUILD_ID == 0:
        raise RuntimeError(
            "DISCORD_GUILD_ID is missing or invalid in .env"
        )

    load_startup_data()

    build_semantic_index()  # Optional: lexical search remains available if this fails.
    print(f"[WELCOME] {'ON' if WELCOME_ENABLED else 'OFF'}"
          + ("" if WELCOME_ENABLED else " (set WELCOME_ENABLED=true after turning on Server Members Intent)"))
    try:
        bot.run(TOKEN)
    except discord.PrivilegedIntentsRequired:
        raise SystemExit(
            "Discord refused the login: a privileged intent is off for this bot. In the Developer Portal open your "
            "app > Bot > Privileged Gateway Intents and turn on Server Members Intent"
            + (" and Message Content Intent" if intents.message_content else "")
            + ", then save and start the bot again. (Or set WELCOME_ENABLED=false in .env.)")


if __name__ == "__main__":
    main()