"""Daily XRP trivia: question bank, scoring store and schedule helpers.

Pure Python + SQLite so it can be tested without Discord. bot.py does the posting and buttons.

- Questions live in trivia_questions.json (id, question, choices, answer index, explanation, source).
  A missing or broken file only turns trivia off; the rest of the bot keeps working.
- Scores live in trivia.db next to bot.py (git-ignored). One answer per member per question.
- A correct answer is worth POINTS_CORRECT; the first correct answer on each question earns FIRST_BONUS more.
"""
from __future__ import annotations

import json
import random
import sqlite3
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta, timezone, tzinfo
from pathlib import Path
from typing import Optional

LETTERS = "ABCD"


class TriviaBankError(ValueError):
    pass


# ============================================================
# QUESTION BANK
# ============================================================

def validate_bank(data) -> list[dict]:
    """Return the question list or raise TriviaBankError with every problem found."""
    questions = data.get("questions") if isinstance(data, dict) else None
    if not isinstance(questions, list) or not questions:
        raise TriviaBankError("trivia file must be an object with a non-empty 'questions' list")
    problems = []
    seen = set()
    for i, q in enumerate(questions):
        where = f"question #{i + 1} ({q.get('id') if isinstance(q, dict) else '?'})"
        if not isinstance(q, dict):
            problems.append(f"{where}: not an object")
            continue
        qid = q.get("id")
        if not isinstance(qid, str) or not qid.strip():
            problems.append(f"{where}: missing id")
        elif qid in seen:
            problems.append(f"{where}: duplicate id")
        else:
            seen.add(qid)
        for field in ("question", "explanation", "source"):
            if not isinstance(q.get(field), str) or not q[field].strip():
                problems.append(f"{where}: missing {field}")
        choices = q.get("choices")
        if not isinstance(choices, list) or not 2 <= len(choices) <= len(LETTERS):
            problems.append(f"{where}: needs 2-{len(LETTERS)} choices")
        else:
            if any(not isinstance(c, str) or not c.strip() for c in choices):
                problems.append(f"{where}: empty choice")
            if len({c.strip().casefold() for c in choices if isinstance(c, str)}) != len(choices):
                problems.append(f"{where}: duplicate choices")
            for c in choices:
                if isinstance(c, str) and len(c) > 80:
                    problems.append(f"{where}: choice longer than 80 characters (Discord button limit)")
            answer = q.get("answer")
            if not isinstance(answer, int) or isinstance(answer, bool) or not 0 <= answer < len(choices):
                problems.append(f"{where}: answer must be a choice index")
        if isinstance(q.get("question"), str) and len(q["question"]) > 1000:
            problems.append(f"{where}: question longer than 1000 characters")
        if isinstance(q.get("explanation"), str) and len(q["explanation"]) > 900:
            problems.append(f"{where}: explanation longer than 900 characters")
    if problems:
        raise TriviaBankError("; ".join(problems))
    return questions


def load_bank(path: Path) -> list[dict]:
    with open(path, "r", encoding="utf-8") as fh:
        return validate_bank(json.load(fh))


# ============================================================
# SCHEDULE
# ============================================================

def resolve_timezone(name: str, fallback_offset_hours: float = -5.0) -> tuple[tzinfo, str]:
    """ZoneInfo when available (Windows needs the tzdata package); else a fixed UTC offset."""
    try:
        from zoneinfo import ZoneInfo
        return ZoneInfo(name), name
    except Exception:
        offset = timezone(timedelta(hours=fallback_offset_hours))
        return offset, f"UTC{fallback_offset_hours:+g} (fixed; install tzdata for {name} with daylight saving)"


def parse_post_time(value: str) -> time:
    """'12:00', '7:30', '19:05' -> time. Raises ValueError on anything else."""
    text = (value or "").strip()
    hour_s, _, minute_s = text.partition(":")
    hour, minute = int(hour_s), int(minute_s or "0")
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f"bad trivia post time: {value!r}")
    return time(hour, minute)


def parse_post_times(value: str) -> list[time]:
    """'9:00, 10:30,12:00' -> sorted, de-duplicated times. Raises ValueError if any entry is bad or none given."""
    times = sorted({parse_post_time(part) for part in (value or "").split(",") if part.strip()})
    if not times:
        raise ValueError("no post times given")
    return times


def latest_slot_today(now_utc: datetime, tz: tzinfo, times: list[time]) -> Optional[datetime]:
    """The most recent post time today that has already passed (in UTC), or None before the first one."""
    local = now_utc.astimezone(tz)
    passed = [t for t in times if local.time().replace(second=0, microsecond=0) >= t]
    if not passed:
        return None
    slot = local.replace(hour=passed[-1].hour, minute=passed[-1].minute, second=0, microsecond=0)
    return slot.astimezone(timezone.utc)


def is_slot_due(now_utc: datetime, tz: tzinfo, times: list[time], last_posted_at: Optional[str]) -> bool:
    """Several posts a day: due when today's latest passed slot has no post yet. A slot missed while the bot was
    off gets one catch-up post (not a burst), and nothing posts overnight before the first slot."""
    slot = latest_slot_today(now_utc, tz, times)
    if slot is None:
        return False
    if not last_posted_at:
        return True
    return datetime.fromisoformat(last_posted_at) < slot


def local_day(now_utc: datetime, tz: tzinfo) -> date:
    return now_utc.astimezone(tz).date()


def is_post_due(now_utc: datetime, tz: tzinfo, post_time: time, last_post_day: Optional[str]) -> bool:
    """Due once a local day, at or after post_time. Catches up after a restart or a missed time."""
    local = now_utc.astimezone(tz)
    if local.time().replace(second=0, microsecond=0) < post_time:
        return False
    return last_post_day != local.date().isoformat()


# ============================================================
# STORE
# ============================================================

@dataclass
class AnswerResult:
    status: str  # "recorded" | "already" | "closed" | "unknown"
    correct: bool = False
    points: int = 0
    first: bool = False
    previous_choice: Optional[int] = None


SCHEMA = """
CREATE TABLE IF NOT EXISTS posts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    question_id TEXT NOT NULL,
    choices_json TEXT NOT NULL,
    answer_index INTEGER NOT NULL,
    channel_id INTEGER NOT NULL DEFAULT 0,
    message_id INTEGER,
    local_day TEXT NOT NULL,
    posted_at TEXT NOT NULL,
    closed INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS posts_message ON posts(message_id);
CREATE TABLE IF NOT EXISTS answers (
    post_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    choice INTEGER NOT NULL,
    correct INTEGER NOT NULL,
    points INTEGER NOT NULL,
    answered_at TEXT NOT NULL,
    PRIMARY KEY (post_id, user_id)
);
"""


class TriviaStore:
    """Scores for every trivia game. Each post belongs to a game ("xrp" or "general"); scores, streaks and
    leaderboards are per game. Databases from before games existed are upgraded in place (all XRP)."""

    def __init__(self, path, *, points_correct: int = 10, first_bonus: int = 5):
        self.path = str(path)
        self.points_correct = points_correct
        self.first_bonus = first_bonus
        self.db = sqlite3.connect(self.path)
        self.db.row_factory = sqlite3.Row
        self.db.executescript(SCHEMA)
        columns = {r["name"] for r in self.db.execute("PRAGMA table_info(posts)")}
        if "track" not in columns:
            self.db.execute("ALTER TABLE posts ADD COLUMN track TEXT NOT NULL DEFAULT 'xrp'")
        if "question_json" not in columns:  # the question as posted, so a reveal works even if the bank changes
            self.db.execute("ALTER TABLE posts ADD COLUMN question_json TEXT")
        self.db.execute("CREATE INDEX IF NOT EXISTS posts_track ON posts(track, id)")
        self.db.commit()

    def close(self):
        self.db.close()

    # ---------------------------------------------------------------- questions
    def used_question_ids(self, track: str = "xrp") -> list[str]:
        return [r["question_id"] for r in
                self.db.execute("SELECT question_id FROM posts WHERE track = ? ORDER BY id", (track,))]

    def pick_question(self, questions: list[dict], rng: Optional[random.Random] = None, track: str = "xrp") -> dict:
        """Random question not asked in the current cycle; a new cycle starts once all have been asked."""
        rng = rng or random.Random()
        ids = {q["id"] for q in questions}
        used = [qid for qid in self.used_question_ids(track) if qid in ids]
        cycle_used = set(used[-(len(used) % len(ids)):]) if used and len(used) % len(ids) else set()
        fresh = [q for q in questions if q["id"] not in cycle_used]
        if not fresh:
            fresh = list(questions)
        # Don't repeat yesterday's question right after a new cycle starts.
        if used and len(fresh) > 1:
            fresh = [q for q in fresh if q["id"] != used[-1]] or fresh
        return rng.choice(fresh)

    @staticmethod
    def shuffled_choices(question: dict, rng: Optional[random.Random] = None) -> tuple[list[str], int]:
        rng = rng or random.Random()
        order = list(range(len(question["choices"])))
        rng.shuffle(order)
        choices = [question["choices"][i] for i in order]
        return choices, order.index(question["answer"])

    # ---------------------------------------------------------------- posts
    def create_post(self, question_id: str, choices: list[str], answer_index: int, day: str,
                    channel_id: int = 0, now: Optional[datetime] = None, track: str = "xrp",
                    question: Optional[dict] = None) -> int:
        now = now or datetime.now(timezone.utc)
        cur = self.db.execute(
            "INSERT INTO posts (question_id, choices_json, answer_index, channel_id, local_day, posted_at, track,"
            " question_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (question_id, json.dumps(choices), answer_index, channel_id, day, now.isoformat(), track,
             json.dumps(question, ensure_ascii=False) if question else None))
        self.db.commit()
        return int(cur.lastrowid)

    def set_message(self, post_id: int, message_id: int, channel_id: int):
        self.db.execute("UPDATE posts SET message_id = ?, channel_id = ? WHERE id = ?", (message_id, channel_id, post_id))
        self.db.commit()

    def delete_post(self, post_id: int):
        """Remove a post whose Discord message never went out."""
        self.db.execute("DELETE FROM answers WHERE post_id = ?", (post_id,))
        self.db.execute("DELETE FROM posts WHERE id = ?", (post_id,))
        self.db.commit()

    def post_by_message(self, message_id: int):
        return self.db.execute("SELECT * FROM posts WHERE message_id = ?", (message_id,)).fetchone()

    def get_post(self, post_id: int):
        return self.db.execute("SELECT * FROM posts WHERE id = ?", (post_id,)).fetchone()

    def post_number(self, post) -> int:
        """1, 2, 3... within the post's own game (what members see as "#N")."""
        return int(self.db.execute("SELECT COUNT(*) FROM posts WHERE track = ? AND id <= ?",
                                   (post["track"], post["id"])).fetchone()[0])

    def open_posts(self, track: str = "xrp"):
        return self.db.execute("SELECT * FROM posts WHERE closed = 0 AND track = ? ORDER BY id", (track,)).fetchall()

    def last_post(self, track: str = "xrp"):
        return self.db.execute("SELECT * FROM posts WHERE track = ? ORDER BY id DESC LIMIT 1", (track,)).fetchone()

    def last_post_day(self, track: str = "xrp") -> Optional[str]:
        row = self.last_post(track)
        return row["local_day"] if row else None

    def last_posted_at(self, track: str = "xrp") -> Optional[str]:
        row = self.last_post(track)
        return row["posted_at"] if row else None

    def close_post(self, post_id: int):
        self.db.execute("UPDATE posts SET closed = 1 WHERE id = ?", (post_id,))
        self.db.commit()

    def post_count(self, track: Optional[str] = None) -> int:
        if track is None:
            return int(self.db.execute("SELECT COUNT(*) FROM posts").fetchone()[0])
        return int(self.db.execute("SELECT COUNT(*) FROM posts WHERE track = ?", (track,)).fetchone()[0])

    # ---------------------------------------------------------------- answers
    def record_answer(self, message_id: int, user_id: int, choice: int,
                      now: Optional[datetime] = None) -> AnswerResult:
        post = self.post_by_message(message_id)
        if post is None:
            return AnswerResult("unknown")
        if post["closed"]:
            return AnswerResult("closed")
        existing = self.db.execute("SELECT choice, correct, points FROM answers WHERE post_id = ? AND user_id = ?",
                                   (post["id"], user_id)).fetchone()
        if existing:
            return AnswerResult("already", correct=bool(existing["correct"]), points=existing["points"],
                                previous_choice=existing["choice"])
        correct = choice == post["answer_index"]
        first = False
        points = 0
        if correct:
            points = self.points_correct
            already_right = self.db.execute("SELECT COUNT(*) FROM answers WHERE post_id = ? AND correct = 1",
                                            (post["id"],)).fetchone()[0]
            if not already_right and self.first_bonus:
                first = True
                points += self.first_bonus
        now = now or datetime.now(timezone.utc)
        try:
            self.db.execute("INSERT INTO answers VALUES (?, ?, ?, ?, ?, ?)",
                            (post["id"], user_id, choice, int(correct), points, now.isoformat()))
            self.db.commit()
        except sqlite3.IntegrityError:  # double click racing itself
            return AnswerResult("already")
        return AnswerResult("recorded", correct=correct, points=points, first=first)

    def reset_answer(self, user_id: int, track: str = "xrp") -> Optional[dict]:
        """Delete a member's answer on the game's open question so they can answer again.
        Returns {"post": row, "choice": int, "points": int} for what was removed, or None if there was nothing."""
        post = self.db.execute("SELECT * FROM posts WHERE closed = 0 AND track = ? ORDER BY id DESC LIMIT 1",
                               (track,)).fetchone()
        if post is None:
            return None
        row = self.db.execute("SELECT choice, points FROM answers WHERE post_id = ? AND user_id = ?",
                              (post["id"], user_id)).fetchone()
        if row is None:
            return {"post": post, "choice": None, "points": 0}
        self.db.execute("DELETE FROM answers WHERE post_id = ? AND user_id = ?", (post["id"], user_id))
        self.db.commit()
        return {"post": post, "choice": int(row["choice"]), "points": int(row["points"])}

    def post_stats(self, post_id: int) -> tuple[int, int]:
        row = self.db.execute("SELECT COUNT(*), COALESCE(SUM(correct), 0) FROM answers WHERE post_id = ?",
                              (post_id,)).fetchone()
        return int(row[0]), int(row[1])

    # ---------------------------------------------------------------- scores
    def leaderboard(self, limit: int = 10, since: Optional[datetime] = None, track: str = "xrp",
                    until: Optional[datetime] = None) -> list[dict]:
        """Top players by points for answers in [since, until). Any past week or month can be rebuilt
        from the stored answers, so old boards are never lost."""
        sql = ("SELECT a.user_id AS user_id, SUM(a.points) AS points, SUM(a.correct) AS correct,"
               " COUNT(*) AS answered, MIN(a.answered_at) AS first_at"
               " FROM answers a JOIN posts p ON p.id = a.post_id WHERE p.track = ?")
        args: list = [track]
        if since is not None:
            sql += " AND a.answered_at >= ?"
            args.append(since.astimezone(timezone.utc).isoformat())
        if until is not None:
            sql += " AND a.answered_at < ?"
            args.append(until.astimezone(timezone.utc).isoformat())
        sql += " GROUP BY a.user_id HAVING SUM(a.points) > 0 ORDER BY points DESC, correct DESC, first_at ASC"
        if limit:
            sql += f" LIMIT {int(limit)}"
        return [dict(r) for r in self.db.execute(sql, args)]

    def user_stats(self, user_id: int, since: Optional[datetime] = None, track: str = "xrp",
                   until: Optional[datetime] = None) -> dict:
        board = self.leaderboard(limit=0, since=since, track=track, until=until)
        rank = next((i + 1 for i, row in enumerate(board) if row["user_id"] == user_id), None)
        mine = next((row for row in board if row["user_id"] == user_id), None)
        row = self.db.execute(
            "SELECT COALESCE(SUM(a.points),0), COALESCE(SUM(a.correct),0), COUNT(*) FROM answers a"
            " JOIN posts p ON p.id = a.post_id WHERE a.user_id = ? AND p.track = ?", (user_id, track)).fetchone()
        return {"points": int(row[0]), "correct": int(row[1]), "answered": int(row[2]),
                "rank": rank, "players": len(board), "streak": self.streak(user_id, track),
                "period_points": int(mine["points"]) if mine else 0}

    def players(self, track: str) -> list[int]:
        """Everyone who has answered at least one question in this game."""
        return [r[0] for r in self.db.execute(
            "SELECT DISTINCT a.user_id FROM answers a JOIN posts p ON p.id = a.post_id WHERE p.track = ?", (track,))]

    def answered_any(self, user_id: int) -> int:
        """Answers in every game (for XRP Rookie)."""
        return int(self.db.execute("SELECT COUNT(*) FROM answers WHERE user_id = ?", (user_id,)).fetchone()[0])

    def _recent(self, user_id: int, track: str):
        return self.db.execute(
            "SELECT p.id, p.closed, a.correct, a.choice FROM posts p LEFT JOIN answers a"
            " ON a.post_id = p.id AND a.user_id = ? WHERE p.track = ? ORDER BY p.id DESC", (user_id, track)).fetchall()

    def streak(self, user_id: int, track: str = "xrp") -> int:
        """Correct answers in a row on the most recent questions. Today's still-open question
        doesn't break the streak until it closes."""
        count = 0
        for i, r in enumerate(self._recent(user_id, track)):
            if r["correct"] is None and not r["closed"] and i == 0:
                continue
            if r["correct"]:
                count += 1
            else:
                break
        return count

    def participation_streak(self, user_id: int, track: str = "xrp") -> int:
        """Questions answered in a row (right or wrong) on the most recent posts. Today's open
        question doesn't break the streak until it closes."""
        count = 0
        for i, r in enumerate(self._recent(user_id, track)):
            if r["choice"] is None and not r["closed"] and i == 0:
                continue
            if r["choice"] is None:
                break
            count += 1
        return count

    def monthly_winners(self, now_utc: datetime, tz: tzinfo, track: str = "xrp") -> list[tuple[str, int]]:
        """(YYYY-MM, user_id) for the #1 player of every month that has finished, in the local timezone.
        Ties go to more right answers, then whoever answered first."""
        current = now_utc.astimezone(tz).strftime("%Y-%m")
        months: dict[str, dict[int, list]] = {}
        for r in self.db.execute("SELECT a.user_id, a.points, a.correct, a.answered_at FROM answers a"
                                 " JOIN posts p ON p.id = a.post_id WHERE p.track = ?", (track,)):
            month = datetime.fromisoformat(r["answered_at"]).astimezone(tz).strftime("%Y-%m")
            if month >= current:
                continue
            stat = months.setdefault(month, {}).setdefault(r["user_id"], [0, 0, r["answered_at"]])
            stat[0] += r["points"]
            stat[1] += r["correct"]
            stat[2] = min(stat[2], r["answered_at"])
        winners = []
        for month in sorted(months):
            ranked = sorted(months[month].items(), key=lambda kv: (-kv[1][0], -kv[1][1], kv[1][2]))
            if ranked and ranked[0][1][0] > 0:
                winners.append((month, ranked[0][0]))
        return winners

    # ---------------------------------------------------------------- champions
    def period_winner(self, track: str, since: datetime, until: datetime) -> Optional[dict]:
        rows = self.leaderboard(limit=1, since=since, until=until, track=track)
        return rows[0] if rows else None

    def year_awards(self, track: str, year: int, tz: tzinfo, now_utc: Optional[datetime] = None) -> dict:
        """Winners of every finished week and month in a year, and who won the most of each.

        A week belongs to the year its Monday falls in. Each period's winner is its leaderboard #1 (ties there go
        to more right answers, then whoever answered first). For most wins, a tie goes to whoever scored more
        points across the whole year; if that's tied too, they share the title."""
        now_utc = now_utc or datetime.now(timezone.utc)
        months, weeks = [], []
        for m in range(1, 13):
            start = _local_midnight(datetime(year, m, 1), tz)
            end = _local_midnight(datetime(year + (m == 12), m % 12 + 1, 1), tz)
            if end > now_utc:
                break
            w = self.period_winner(track, start, end)
            months.append((start, w["user_id"] if w else None))
        day = datetime(year, 1, 1)
        day += timedelta(days=(7 - day.weekday()) % 7)  # first Monday of the year
        while day.year == year:
            start = _local_midnight(day, tz)
            end = _local_midnight(day + timedelta(days=7), tz)
            if end > now_utc:
                break
            w = self.period_winner(track, start, end)
            weeks.append((start, w["user_id"] if w else None))
            day += timedelta(days=7)
        year_start = _local_midnight(datetime(year, 1, 1), tz)
        year_end = _local_midnight(datetime(year + 1, 1, 1), tz)
        year_points = {r["user_id"]: r["points"] for r in
                       self.leaderboard(limit=0, since=year_start, until=year_end, track=track)}

        def most(wins):
            counts: dict[int, int] = {}
            for _, uid in wins:
                if uid is not None:
                    counts[uid] = counts.get(uid, 0) + 1
            if not counts:
                return [], 0
            top = max(counts.values())
            tied = [u for u, c in counts.items() if c == top]
            best_pts = max(year_points.get(u, 0) for u in tied)
            return sorted(u for u in tied if year_points.get(u, 0) == best_pts), top

        month_champs, month_count = most(months)
        week_champs, week_count = most(weeks)
        return {"months": months, "weeks": weeks, "most_months": month_champs, "most_months_count": month_count,
                "most_weeks": week_champs, "most_weeks_count": week_count}

    # ---------------------------------------------------------------- moving titles (top 3)
    def podium(self, track: str, since: Optional[datetime] = None, holders: Optional[dict] = None,
               places: int = 3) -> list[int]:
        """User IDs in 1st, 2nd, 3rd... right now. On a tie in points, whoever already holds the higher
        place keeps it (holders maps user_id -> place held, 1-based), so a title only moves when someone
        actually passes the holder."""
        holders = holders or {}
        board = self.leaderboard(limit=0, since=since, track=track)
        board.sort(key=lambda r: (-r["points"], holders.get(r["user_id"], places + 1), -r["correct"], r["first_at"]))
        return [r["user_id"] for r in board[:places]]

def week_start(now_utc: datetime, tz: tzinfo) -> datetime:
    """Monday 00:00 of this week, local time."""
    local = now_utc.astimezone(tz)
    monday = local - timedelta(days=local.weekday())
    return monday.replace(hour=0, minute=0, second=0, microsecond=0)


def period_range(kind: str, back: int, now_utc: datetime, tz: tzinfo):
    """(since, until, label) for "week", "month" or "all". back=0 is the current one, 1 the one before, and so on."""
    back = max(0, int(back))
    if kind == "all":
        return None, None, "all time"
    if kind == "week":
        start = week_start(now_utc, tz) - timedelta(weeks=back)
        start = start.replace(tzinfo=None).replace(tzinfo=start.tzinfo)
        end = start + timedelta(weeks=1)
        # Re-anchor to local midnight in case the jump crossed a daylight-saving change.
        start = _local_midnight(start, tz)
        end = _local_midnight(end, tz)
        label = "this week" if back == 0 else ("last week" if back == 1 else f"week of {start.strftime('%b %d, %Y')}")
        if back:
            label += f" ({start.strftime('%b %d')} to {(end - timedelta(days=1)).strftime('%b %d')})"
        return start, end, label
    local = now_utc.astimezone(tz)
    year, month = local.year, local.month - back
    while month <= 0:
        month += 12
        year -= 1
    start = _local_midnight(datetime(year, month, 1), tz)
    end = _local_midnight(datetime(year + (month == 12), month % 12 + 1, 1), tz)
    label = "this month" if back == 0 else start.strftime("%B %Y")
    return start, end, label


def _local_midnight(moment: datetime, tz: tzinfo) -> datetime:
    naive = moment.replace(tzinfo=None) if moment.tzinfo else moment
    return naive.replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=tz)


def month_start(now_utc: datetime, tz: tzinfo) -> datetime:
    local = now_utc.astimezone(tz)
    return local.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
