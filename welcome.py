"""Welcome message for new members: tags them and points to the Server Shop and main channels.

Pure text building so it can be tested without Discord. bot.py decides when to send it
(on join, or once a member accepts the rules when Discord's Rules Screening is on).
"""
from __future__ import annotations

DEFAULT_PRODUCTS = (
    "Wyoming Crypto LLC + Trust Pack",
    "ATE Indicator (market + volume)",
    "Crypto Tax Cost Basis Kit",
    "Self-Custody Course",
)

DEFAULT_CHANNELS = ("rules", "xrp-market-report", "xrp-trivia", "scam-wall", "general")


def parse_list(value: str | None, default: tuple[str, ...]) -> list[str]:
    """Comma- or |-separated list from .env; empty means the default; 'none' means no items."""
    if value is None or not value.strip():
        return list(default)
    if value.strip().casefold() == "none":
        return []
    sep = "|" if "|" in value else ","
    return [item.strip() for item in value.split(sep) if item.strip()]


def resolve_channels(guild, wanted: list[str]) -> list:
    """Match names (with or without #) or numeric IDs to the guild's text channels. Missing ones are skipped."""
    channels = list(getattr(guild, "text_channels", None) or getattr(guild, "channels", None) or [])
    by_id = {getattr(c, "id", None): c for c in channels}
    by_name = {}
    for c in channels:
        by_name.setdefault(str(getattr(c, "name", "")).casefold(), c)
    found, seen = [], set()
    for item in wanted:
        key = item.lstrip("#").strip()
        channel = by_id.get(int(key)) if key.isdigit() else by_name.get(key.casefold())
        if channel is not None and getattr(channel, "id", None) not in seen:
            seen.add(channel.id)
            found.append(channel)
    return found


def build_welcome_text(member_mention: str, guild_name: str, *, channels: list | None = None,
                       products: list[str] | None = None, shop_link: str = "",
                       trivia_on: bool = False, extra_line: str = "") -> str:
    """The welcome message. Stays well under Discord's 2,000-character limit."""
    lines = [f"👋 Welcome to **{guild_name}**, {member_mention}! Glad you're here."]
    if channels:
        lines.append("")
        lines.append("**Start here:** " + " • ".join(c.mention for c in channels))
    products = list(DEFAULT_PRODUCTS if products is None else products)
    if products:
        lines.append("")
        where = f"[Server Shop]({shop_link})" if shop_link else "**Server Shop** (top of the channel list)"
        lines.append(f"🛒 **Tools and guides in the {where}:**")
        lines.extend(f"• {p}" for p in products[:8])
    lines.append("")
    tips = "📚 Ask me anything with `/genius` or browse lessons with `/academy`."
    if trivia_on:
        tips += " Daily XRP trivia earns points: check `/trivia-leaderboard`."
    lines.append(tips)
    lines.append("🔒 Nobody here will ever DM you for your seed phrase or secret. If someone does, it's a scam: tell a mod.")
    if extra_line:
        lines.append(extra_line.strip())
    text = "\n".join(lines)
    return text[:1990]
