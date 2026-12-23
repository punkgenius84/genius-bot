"""Member achievement badges: earned by taking part, shown with /badges and on the trivia leaderboard.

Pure Python + SQLite (badges.db, git-ignored). Stores only member IDs, counts and earn dates, never message text.
Once earned, a badge stays (except Scam Hunter, which a mod gives and can take back).
"""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional


@dataclass(frozen=True)
class Badge:
    id: str
    name: str
    emoji: str
    how: str
    manual: bool = False
    goal: int = 1


RESEARCH_GOAL = 10
WATCH_STREAK_GOAL = 7

BADGES = (
    Badge("xrp-rookie", "XRP Rookie", "🌱", "Take part once: answer a trivia question or use /genius, /genius-search or /academy."),
    Badge("crypto-researcher", "Crypto Researcher", "🔬",
          f"Look things up {RESEARCH_GOAL} times with /genius, /genius-search or /academy.", goal=RESEARCH_GOAL),
    Badge("market-watcher", "Market Watcher", "📈",
          f"Answer {WATCH_STREAK_GOAL} daily trivia questions in a row (right or wrong).", goal=WATCH_STREAK_GOAL),
    Badge("scam-hunter", "Scam Hunter", "🛡️", "Given by a mod for reporting a scam or scammer.", manual=True),
    Badge("trivia-champion", "Trivia Champion", "🏆", "Finish a month at #1 on the trivia leaderboard."),
)
BY_ID = {b.id: b for b in BADGES}

# Moving titles for the general trivia leaderboard. Unlike badges they aren't kept: each one belongs to
# whoever holds that spot right now, and moves when someone passes them.
TITLES = (
    Badge("genius", "Genius", "🧠", "Hold 1st place on the general trivia leaderboard."),
    Badge("savant", "Savant", "🎓", "Hold 2nd place on the general trivia leaderboard."),
    Badge("smart", "Smart", "💡", "Hold 3rd place on the general trivia leaderboard."),
    Badge("participation-trophy", "Participation Trophy", "🏅",
          "Play general trivia (everyone outside the top 3)."),
)
TITLE_BY_ID = {t.id: t for t in TITLES}
PODIUM_TITLES = ("genius", "savant", "smart")
ALL_BY_ID = {**BY_ID, **TITLE_BY_ID}
# Default Discord role colors (hex) for the badge roles.
ROLE_COLORS = {
    "xrp-rookie": 0x57F287,         # green
    "crypto-researcher": 0x3498DB,  # blue
    "market-watcher": 0xE67E22,     # orange
    "scam-hunter": 0xED4245,        # red
    "trivia-champion": 0xF1C40F,    # gold
    "genius": 0x9B59B6,             # purple
    "savant": 0x1ABC9C,             # teal
    "smart": 0x95A5A6,              # silver
    "participation-trophy": 0xC27C0E,  # bronze
}
MANUAL_BADGES = tuple(b for b in BADGES if b.manual)

SCHEMA = """
CREATE TABLE IF NOT EXISTS activity (
    user_id INTEGER NOT NULL,
    kind TEXT NOT NULL,
    count INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (user_id, kind)
);
CREATE TABLE IF NOT EXISTS titles (
    user_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    since TEXT NOT NULL,
    PRIMARY KEY (user_id, title)
);
CREATE TABLE IF NOT EXISTS earned (
    user_id INTEGER NOT NULL,
    badge TEXT NOT NULL,
    earned_at TEXT NOT NULL,
    awarded_by INTEGER,
    PRIMARY KEY (user_id, badge)
);
"""


class BadgeStore:
    def __init__(self, path):
        self.db = sqlite3.connect(str(path))
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        self.db.commit()

    def close(self):
        self.db.close()

    # ---------------------------------------------------------------- activity
    def bump(self, user_id: int, kind: str = "research", amount: int = 1) -> int:
        self.db.execute("INSERT INTO activity (user_id, kind, count) VALUES (?, ?, ?)"
                        " ON CONFLICT(user_id, kind) DO UPDATE SET count = count + excluded.count",
                        (user_id, kind, amount))
        self.db.commit()
        return self.activity(user_id, kind)

    def activity(self, user_id: int, kind: str = "research") -> int:
        row = self.db.execute("SELECT count FROM activity WHERE user_id = ? AND kind = ?", (user_id, kind)).fetchone()
        return int(row[0]) if row else 0

    # ---------------------------------------------------------------- earned
    def earned(self, user_id: int) -> dict[str, str]:
        return {r["badge"]: r["earned_at"] for r in
                self.db.execute("SELECT badge, earned_at FROM earned WHERE user_id = ?", (user_id,))}

    def earned_many(self, user_ids) -> dict[int, set[str]]:
        ids = list(user_ids)
        if not ids:
            return {}
        marks = ",".join("?" * len(ids))
        out: dict[int, set[str]] = {i: set() for i in ids}
        for r in self.db.execute(f"SELECT user_id, badge FROM earned WHERE user_id IN ({marks})", ids):
            out[r["user_id"]].add(r["badge"])
        return out

    def award(self, user_id: int, badge_id: str, *, by: Optional[int] = None,
              now: Optional[datetime] = None) -> bool:
        """True if newly earned."""
        if badge_id not in BY_ID:
            raise KeyError(badge_id)
        now = now or datetime.now(timezone.utc)
        cur = self.db.execute("INSERT OR IGNORE INTO earned VALUES (?, ?, ?, ?)",
                              (user_id, badge_id, now.isoformat(), by))
        self.db.commit()
        return cur.rowcount == 1

    def all_earned(self) -> list[tuple[int, str]]:
        return [(r["user_id"], r["badge"]) for r in self.db.execute("SELECT user_id, badge FROM earned ORDER BY user_id")]

    def revoke(self, user_id: int, badge_id: str) -> bool:
        cur = self.db.execute("DELETE FROM earned WHERE user_id = ? AND badge = ?", (user_id, badge_id))
        self.db.commit()
        return cur.rowcount == 1

    # ---------------------------------------------------------------- moving titles
    def titles(self) -> dict[int, str]:
        """user_id -> title held now."""
        return {r["user_id"]: r["title"] for r in self.db.execute("SELECT user_id, title FROM titles")}

    def title_of(self, user_id: int) -> Optional[str]:
        row = self.db.execute("SELECT title FROM titles WHERE user_id = ?", (user_id,)).fetchone()
        return row[0] if row else None

    def set_titles(self, assignment: dict[int, str], now: Optional[datetime] = None):
        """Make the titles table match assignment. Returns (gained, lost), each a list of (user_id, title)."""
        now = now or datetime.now(timezone.utc)
        current = self.titles()
        gained = [(u, t) for u, t in assignment.items() if current.get(u) != t]
        lost = [(u, t) for u, t in current.items() if assignment.get(u) != t]
        for u, t in lost:
            self.db.execute("DELETE FROM titles WHERE user_id = ? AND title = ?", (u, t))
        for u, t in gained:
            self.db.execute("INSERT OR REPLACE INTO titles VALUES (?, ?, ?)", (u, t, now.isoformat()))
        self.db.commit()
        return gained, lost

    # ---------------------------------------------------------------- rules
    def progress(self, user_id: int, trivia_store=None) -> dict[str, int]:
        """Current progress toward each automatic badge."""
        answered = trivia_store.answered_any(user_id) if trivia_store else 0
        research = self.activity(user_id, "research")
        return {
            "xrp-rookie": 1 if (answered or research) else 0,
            "crypto-researcher": min(research, RESEARCH_GOAL),
            "market-watcher": min(trivia_store.participation_streak(user_id), WATCH_STREAK_GOAL) if trivia_store else 0,
        }

    def refresh(self, user_id: int, trivia_store=None, *, monthly_winners=None,
                now: Optional[datetime] = None) -> list[Badge]:
        """Award every automatic badge the member now qualifies for. Returns the newly earned ones."""
        new = []
        prog = self.progress(user_id, trivia_store)
        for badge_id, value in prog.items():
            if value >= BY_ID[badge_id].goal and self.award(user_id, badge_id, now=now):
                new.append(BY_ID[badge_id])
        if monthly_winners is not None and user_id in {uid for _, uid in monthly_winners}:
            if self.award(user_id, "trivia-champion", now=now):
                new.append(BY_ID["trivia-champion"])
        return new

    def award_champions(self, monthly_winners, now: Optional[datetime] = None) -> list[int]:
        """Give Trivia Champion to every finished month's #1. Returns members newly awarded."""
        return [uid for _, uid in monthly_winners if self.award(uid, "trivia-champion", now=now)]


def badge_icons(earned_ids) -> str:
    ids = set(earned_ids)
    return "".join(b.emoji for b in BADGES + TITLES if b.id in ids)


def assign_titles(podium: list[int], players) -> dict[int, str]:
    """1st/2nd/3rd get Genius/Savant/Smart; every other player gets Participation Trophy."""
    out = {uid: PODIUM_TITLES[i] for i, uid in enumerate(podium[:len(PODIUM_TITLES)])}
    for uid in players:
        out.setdefault(uid, "participation-trophy")
    return out
