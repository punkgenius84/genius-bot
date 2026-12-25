"""General trivia: its own question bank, channel and leaderboard, and moving titles for the top 3."""
import asyncio
import os
import sqlite3
from datetime import datetime, time, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ.setdefault("DISCORD_BOT_TOKEN", "test-token-not-used")

import discord  # noqa: E402

import badges  # noqa: E402
import trivia  # noqa: E402

ROOT = Path(__file__).resolve().parent


def run(coro):
    return asyncio.run(coro)


def test_general_bank_valid_and_ids_unique_across_games():
    general = trivia.load_bank(ROOT / "general_trivia_questions.json")
    xrp = trivia.load_bank(ROOT / "trivia_questions.json")
    assert len(general) >= 100
    assert all(q["id"].startswith("gen-") for q in general)
    assert not {q["id"] for q in general} & {q["id"] for q in xrp}
    assert all(len(q["choices"]) == 4 for q in general)


def test_old_database_is_upgraded_and_kept_as_xrp(tmp_path):
    path = tmp_path / "trivia.db"
    db = sqlite3.connect(path)
    db.executescript("""
        CREATE TABLE posts (id INTEGER PRIMARY KEY AUTOINCREMENT, question_id TEXT NOT NULL, choices_json TEXT NOT NULL,
            answer_index INTEGER NOT NULL, channel_id INTEGER NOT NULL DEFAULT 0, message_id INTEGER,
            local_day TEXT NOT NULL, posted_at TEXT NOT NULL, closed INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE answers (post_id INTEGER NOT NULL, user_id INTEGER NOT NULL, choice INTEGER NOT NULL,
            correct INTEGER NOT NULL, points INTEGER NOT NULL, answered_at TEXT NOT NULL, PRIMARY KEY (post_id, user_id));
        INSERT INTO posts (question_id, choices_json, answer_index, message_id, local_day, posted_at)
            VALUES ('xrp-drops', '["a","b"]', 0, 77, '2026-12-22', '2026-12-22T17:00:00+00:00');
        INSERT INTO answers VALUES (1, 5, 0, 1, 15, '2026-12-22T17:01:00+00:00');
    """)
    db.commit()
    db.close()
    store = trivia.TriviaStore(path)
    assert store.leaderboard()[0]["user_id"] == 5
    assert store.leaderboard(track="general") == []
    assert store.last_post_day("xrp") == "2026-12-22" and store.last_post_day("general") is None
    store.close()


def test_games_keep_separate_numbers_days_and_scores(tmp_path):
    s = trivia.TriviaStore(tmp_path / "t.db")
    x1 = s.create_post("x1", ["a", "b"], 0, "d1", track="xrp")
    g1 = s.create_post("g1", ["a", "b"], 0, "d1", track="general")
    x2 = s.create_post("x2", ["a", "b"], 0, "d2", track="xrp")
    assert [s.post_number(s.get_post(p)) for p in (x1, g1, x2)] == [1, 1, 2]
    s.set_message(g1, 500, 1)
    s.record_answer(500, 9, 0)
    assert s.leaderboard(track="general")[0]["user_id"] == 9 and s.leaderboard(track="xrp") == []
    assert s.players("general") == [9] and s.answered_any(9) == 1
    assert s.last_post_day("general") == "d1" and s.last_post_day("xrp") == "d2"
    s.close()


def test_podium_moves_only_when_someone_passes(tmp_path):
    s = trivia.TriviaStore(tmp_path / "t.db", points_correct=10, first_bonus=0)
    pid = s.create_post("g1", ["a", "b"], 0, "d1", track="general")
    s.set_message(pid, 1, 1)
    for uid in (1, 2, 3, 4):
        s.record_answer(1, uid, 0)  # everyone ties on 10
    assert s.podium("general", holders={4: 1, 3: 2, 2: 3}) == [4, 3, 2]  # ties keep holders in place
    pid = s.create_post("g2", ["a", "b"], 0, "d2", track="general")
    s.set_message(pid, 2, 1)
    s.record_answer(2, 1, 0)  # user 1 now has 20 and passes everyone
    assert s.podium("general", holders={4: 1, 3: 2, 2: 3}) == [1, 4, 3]
    s.close()


def test_titles_assignment_and_moves(tmp_path):
    assert badges.assign_titles([7, 8, 9], [7, 8, 9, 10, 11]) == {
        7: "genius", 8: "savant", 9: "smart", 10: "participation-trophy", 11: "participation-trophy"}
    assert badges.assign_titles([7], [7, 8]) == {7: "genius", 8: "participation-trophy"}
    b = badges.BadgeStore(tmp_path / "b.db")
    gained, lost = b.set_titles({1: "genius", 2: "savant"})
    assert sorted(gained) == [(1, "genius"), (2, "savant")] and lost == []
    gained, lost = b.set_titles({2: "genius", 1: "savant", 3: "participation-trophy"})
    assert sorted(gained) == [(1, "savant"), (2, "genius"), (3, "participation-trophy")]
    assert sorted(lost) == [(1, "genius"), (2, "savant")]
    assert b.title_of(2) == "genius" and b.title_of(9) is None
    b.close()


# --------------------------------------------------------------------------- through bot.py
class FakeRole:
    def __init__(self, rid, name, position):
        self.id, self.name, self.position, self.managed = rid, name, position, False


class FakeMember:
    def __init__(self, uid):
        self.id, self.bot, self.roles = uid, False, []

    async def add_roles(self, *roles, reason=None):
        self.roles.extend(roles)

    async def remove_roles(self, *roles, reason=None):
        self.roles = [r for r in self.roles if r not in roles]


class FakeGuild:
    def __init__(self):
        self.id, self.roles, self.members = 99, [], {}
        self.me = SimpleNamespace(top_role=SimpleNamespace(position=10),
                                  guild_permissions=SimpleNamespace(manage_roles=True, administrator=False))

    def get_member(self, uid):
        return self.members.setdefault(uid, FakeMember(uid))

    def get_role(self, rid):
        return next((r for r in self.roles if r.id == rid), None)

    async def create_role(self, *, name, colour, hoist, mentionable, reason):
        role = FakeRole(600 + len(self.roles), name, 1)
        self.roles.append(role)
        return role


class FakeMessage:
    def __init__(self, mid):
        self.id, self.edits = mid, []

    async def edit(self, **kw):
        self.edits.append(kw)


class FakeChannel:
    def __init__(self, cid, name):
        self.id, self.name, self.mention, self.sent, self.messages = cid, name, f"<#{cid}>", [], {}

    async def send(self, content=None, **kw):
        msg = FakeMessage(8000 + len(self.sent) + self.id)
        self.messages[msg.id] = msg
        self.sent.append(kw)
        return msg

    async def fetch_message(self, mid):
        return self.messages[mid]


@pytest.fixture
def gbot(tmp_path, monkeypatch):
    import bot as bot_module
    t = trivia.TriviaStore(tmp_path / "trivia.db", points_correct=10, first_bonus=5)
    b = badges.BadgeStore(tmp_path / "badges.db")
    guild = FakeGuild()
    general = FakeChannel(800, "general-trivia")
    xrp = FakeChannel(700, "xrp-trivia")
    monkeypatch.setattr(bot_module, "trivia_store", t)
    monkeypatch.setattr(bot_module, "badge_store", b)
    monkeypatch.setattr(bot_module, "TRIVIA_ENABLED", True)
    monkeypatch.setattr(bot_module, "GENERAL_TRIVIA_ENABLED", True)
    monkeypatch.setattr(bot_module, "trivia_questions", trivia.load_bank(bot_module.TRIVIA_QUESTIONS_FILE))
    monkeypatch.setattr(bot_module, "general_trivia_questions",
                        trivia.load_bank(bot_module.GENERAL_TRIVIA_QUESTIONS_FILE))
    monkeypatch.setattr(bot_module, "_trivia_post_lock", asyncio.Lock())
    monkeypatch.setattr(bot_module, "BADGE_ROLES_ENABLED", True)
    monkeypatch.setattr(bot_module, "_badge_role_warnings", set())
    monkeypatch.setattr(bot_module, "_badge_role_cache", {})
    monkeypatch.setattr(bot_module, "_badge_role_lock", None)
    monkeypatch.setattr(bot_module.bot, "get_guild", lambda gid: guild)
    monkeypatch.setattr(bot_module.bot, "get_channel", lambda cid: {800: general, 700: xrp}.get(cid))
    bot_module._test = SimpleNamespace(guild=guild, general=general, xrp=xrp)
    yield bot_module
    t.close()
    b.close()


def _answer(gbot, post_id, user_id, right=True):
    post = gbot.trivia_store.get_post(post_id)
    choice = post["answer_index"] if right else (post["answer_index"] + 1) % 4
    sent = []

    async def send_message(content=None, **kw):
        sent.append(content)
    inter = SimpleNamespace(response=SimpleNamespace(send_message=send_message),
                            user=SimpleNamespace(id=user_id), message=SimpleNamespace(id=post["message_id"]))
    run(gbot.handle_trivia_answer(inter, choice))
    return sent[0]


def _role_names(gbot, uid):
    """Title roles only (answering also earns badges like XRP Rookie, which have roles of their own)."""
    titles = {t.name for t in badges.TITLES}
    return sorted(r.name for r in gbot._test.guild.get_member(uid).roles if r.name in titles)


def test_general_post_titles_and_roles_move(gbot):
    ch = gbot._test.general
    p1 = run(gbot.post_trivia_question(ch, track="general"))
    embed = ch.sent[0]["embed"]
    assert embed.title == "🌎 Daily General Trivia #1"
    assert gbot.trivia_question(gbot.trivia_store.get_post(p1)["question_id"])["id"].startswith("gen-")
    _answer(gbot, p1, 1)          # 15 (first)
    _answer(gbot, p1, 2)          # 10
    _answer(gbot, p1, 3)          # 10
    _answer(gbot, p1, 4, False)   # 0, but plays
    _answer(gbot, p1, 5)          # 10
    p2 = run(gbot.post_trivia_question(ch, track="general"))
    titles = {f.name: f.value for f in ch.sent[1]["embed"].fields}["Titles"]
    assert "🧠 Genius: <@1> (new!)" in titles and "🎓 Savant: <@2>" in titles and "💡 Smart: <@3>" in titles
    assert _role_names(gbot, 1) == ["Genius"]
    assert _role_names(gbot, 4) == ["Participation Trophy"] and _role_names(gbot, 5) == ["Participation Trophy"]

    # User 5 answers first tomorrow (15) and user 1 misses: 5 has 25, 1 has 15. 5 takes Genius.
    _answer(gbot, p2, 5)
    run(gbot.post_trivia_question(ch, track="general"))
    titles = {f.name: f.value for f in ch.sent[2]["embed"].fields}["Titles"]
    assert titles.splitlines()[0] == "🧠 Genius: <@5> (new!)"
    assert _role_names(gbot, 5) == ["Genius"]
    assert _role_names(gbot, 1) == ["Savant"]
    assert _role_names(gbot, 3) == ["Participation Trophy"]  # tied with 2 on 10, but 2 held the higher spot
    assert gbot.badge_store.title_of(2) == "smart"


def test_xrp_game_unchanged_and_separate(gbot):
    p = run(gbot.post_trivia_question(gbot._test.xrp))
    assert gbot._test.xrp.sent[0]["embed"].title == "🧠 Daily XRP Trivia #1"
    _answer(gbot, p, 1)
    assert gbot.trivia_store.leaderboard(track="general") == []
    assert gbot.badge_store.titles() == {}
    assert not any(f.name == "Titles" for f in gbot._test.xrp.sent[0]["embed"].fields)


def test_leaderboard_and_stats_pick_the_game(gbot):
    p = run(gbot.post_trivia_question(gbot._test.general, track="general"))
    _answer(gbot, p, 21)
    run(gbot.update_general_titles(announce=False))
    sent = []

    async def send_message(content=None, **kw):
        sent.append((content, kw))
    inter = SimpleNamespace(response=SimpleNamespace(send_message=send_message), user=SimpleNamespace(id=21))
    general = SimpleNamespace(value="general", name="General trivia")
    run(gbot.trivia_leaderboard.callback(inter, None, general))
    embed = sent[0][1]["embed"]
    assert "General Trivia Leaderboard" in embed.title and "<@21>" in embed.description and "🧠" in embed.description
    run(gbot.trivia_stats.callback(inter, general))
    assert "Genius" in sent[1][0] and "General Trivia" in sent[1][0]
    run(gbot.trivia_leaderboard.callback(inter))  # default stays XRP
    assert "XRP Trivia Leaderboard" in sent[2][1]["embed"].title


def test_scheduler_posts_each_game_once_at_its_time(gbot, monkeypatch):
    monkeypatch.setattr(gbot, "TRIVIA_POST_TIME", time(0, 0))
    monkeypatch.setattr(gbot, "GENERAL_TRIVIA_POST_TIMES", [time(0, 0)])
    monkeypatch.setattr(gbot, "find_trivia_channel",
                        lambda track="xrp": gbot._test.xrp if track == "xrp" else gbot._test.general)
    run(gbot.trivia_scheduler.coro())
    run(gbot.trivia_scheduler.coro())
    assert len(gbot._test.xrp.sent) == 1 and len(gbot._test.general.sent) == 1


def test_badges_embed_shows_title(gbot):
    gbot.badge_store.set_titles({61: "savant"})
    embed = gbot.build_badges_embed(SimpleNamespace(id=61, display_name="Sixty One"))
    field = {f.name: f.value for f in embed.fields}["General trivia title"]
    assert "Savant" in field


def test_every_command_still_registered():
    import bot as bot_module
    assert len(bot_module.bot.tree.get_commands()) == 16
