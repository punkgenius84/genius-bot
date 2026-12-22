"""Achievement badges: rules, storage and the Discord commands."""
import asyncio
import os
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

os.environ.setdefault("DISCORD_BOT_TOKEN", "test-token-not-used")

import badges  # noqa: E402
import trivia  # noqa: E402

ET = timezone(timedelta(hours=-5))


def run(coro):
    return asyncio.run(coro)


@pytest.fixture
def stores(tmp_path):
    t = trivia.TriviaStore(tmp_path / "trivia.db")
    b = badges.BadgeStore(tmp_path / "badges.db")
    yield t, b
    t.close()
    b.close()


def _day(t, n, answers, answer_index=0, closed=True, when=None):
    """Post question n; answers = {user_id: choice}."""
    pid = t.create_post(f"q{n}", ["a", "b", "c", "d"], answer_index, f"d{n}")
    t.set_message(pid, 1000 + n, 7)
    for uid, choice in answers.items():
        t.record_answer(1000 + n, uid, choice, now=when)
    if closed:
        t.close_post(pid)
    return pid


def test_badge_list_matches_waynes_five():
    assert [b.name for b in badges.BADGES] == ["XRP Rookie", "Crypto Researcher", "Market Watcher",
                                                "Scam Hunter", "Trivia Champion"]
    assert [b.id for b in badges.MANUAL_BADGES] == ["scam-hunter"]


def test_rookie_and_researcher_from_research_use(stores):
    t, b = stores
    assert b.refresh(5, t) == []
    b.bump(5)
    assert [x.id for x in b.refresh(5, t)] == ["xrp-rookie"]
    for _ in range(8):
        b.bump(5)
    assert b.refresh(5, t) == [] and b.progress(5, t)["crypto-researcher"] == 9
    b.bump(5)
    assert [x.id for x in b.refresh(5, t)] == ["crypto-researcher"]
    assert b.refresh(5, t) == []  # only announced once


def test_market_watcher_needs_seven_in_a_row(stores):
    t, b = stores
    for n in range(6):
        _day(t, n, {9: n % 4})  # right or wrong both count
    assert t.participation_streak(9) == 6
    assert "market-watcher" not in {x.id for x in b.refresh(9, t)}
    _day(t, 6, {}, closed=False)  # today's question still open: streak holds
    assert t.participation_streak(9) == 6
    t.record_answer(1006, 9, 3)
    assert "market-watcher" in {x.id for x in b.refresh(9, t)}
    _day(t, 7, {})  # missed one: streak resets but the badge stays
    assert t.participation_streak(9) == 0
    assert "market-watcher" in b.earned(9)


def test_trivia_champion_for_finished_months_only(stores):
    t, b = stores
    nov = datetime(2026, 11, 10, 17, tzinfo=timezone.utc)
    dec = datetime(2026, 12, 10, 17, tzinfo=timezone.utc)
    _day(t, 1, {1: 0, 2: 0}, when=nov)  # user 1 first: 15 pts, user 2: 10
    _day(t, 2, {2: 0}, when=dec)
    winners = t.monthly_winners(datetime(2026, 12, 22, tzinfo=timezone.utc), ET)
    assert winners == [("2026-11", 1)]  # December isn't over yet
    assert b.award_champions(winners) == [1]
    assert b.award_champions(winners) == []
    assert "trivia-champion" in b.earned(1)
    jan = t.monthly_winners(datetime(2027, 1, 2, tzinfo=timezone.utc), ET)
    assert jan == [("2026-11", 1), ("2026-12", 2)]


def test_month_boundary_uses_local_time(stores):
    t, b = stores
    # 03:00 UTC on Dec 1 is still Nov 30 in New York.
    _day(t, 1, {3: 0}, when=datetime(2026, 12, 1, 3, tzinfo=timezone.utc))
    assert t.monthly_winners(datetime(2026, 12, 5, tzinfo=timezone.utc), ET) == [("2026-11", 3)]


def test_manual_badge_give_and_take(stores):
    _, b = stores
    assert b.award(4, "scam-hunter", by=1)
    assert not b.award(4, "scam-hunter", by=1)
    assert badges.badge_icons(b.earned(4)) == "🛡️"
    assert b.revoke(4, "scam-hunter") and not b.revoke(4, "scam-hunter")
    with pytest.raises(KeyError):
        b.award(4, "made-up")


# --------------------------------------------------------------------------- through bot.py
class FakeResponse:
    def __init__(self):
        self.sent = []
        self._done = False

    def is_done(self):
        return self._done

    async def send_message(self, content=None, **kw):
        self._done = True
        self.sent.append((content, kw))

    async def defer(self, **kw):
        self._done = True


def _interaction(user_id, mod=False, message_id=None):
    return SimpleNamespace(
        response=FakeResponse(),
        user=SimpleNamespace(id=user_id, name=f"user{user_id}", display_name=f"User {user_id}", bot=False,
                             guild_permissions=SimpleNamespace(manage_guild=mod), roles=[]),
        message=SimpleNamespace(id=message_id))


@pytest.fixture
def gbot(tmp_path, monkeypatch):
    import bot as bot_module
    t = trivia.TriviaStore(tmp_path / "trivia.db")
    b = badges.BadgeStore(tmp_path / "badges.db")
    monkeypatch.setattr(bot_module, "trivia_store", t)
    monkeypatch.setattr(bot_module, "badge_store", b)
    monkeypatch.setattr(bot_module, "trivia_questions", trivia.load_bank(bot_module.TRIVIA_QUESTIONS_FILE))
    yield bot_module
    t.close()
    b.close()


def test_first_trivia_answer_announces_rookie(gbot):
    pid = gbot.trivia_store.create_post("xrp-drops", ["a", "b", "c", "d"], 0, "d1", 7)
    gbot.trivia_store.set_message(pid, 77, 7)
    inter = _interaction(31, message_id=77)
    run(gbot.handle_trivia_answer(inter, 2))
    text = inter.response.sent[0][0]
    assert "New badge" in text and "XRP Rookie" in text


def test_badges_command_shows_earned_and_progress(gbot):
    for _ in range(3):
        gbot.note_research(41)
    inter = _interaction(41)
    run(gbot.badges_command.callback(inter))
    content, kw = inter.response.sent[0]
    embed = kw["embed"]
    assert kw["ephemeral"] and "1 of 5" in embed.description
    fields = {f.name: f.value for f in embed.fields}
    assert fields["🌱 XRP Rookie"].startswith("✅ Earned")
    assert "3/10" in fields["🔬 Crypto Researcher"]
    assert len(embed) <= 6000


def test_badge_give_is_mod_only_and_shows_on_leaderboard(gbot):
    target = SimpleNamespace(id=51, mention="<@51>", bot=False)
    choice = SimpleNamespace(value="scam-hunter", name="Scam Hunter")
    member = _interaction(52)
    run(gbot.badge_give.callback(member, target, choice))
    assert "Only moderators" in member.response.sent[0][0]
    assert "scam-hunter" not in gbot.badge_store.earned(51)
    mod = _interaction(1, mod=True)
    run(gbot.badge_give.callback(mod, target, choice))
    assert "Scam Hunter" in mod.response.sent[0][0]
    rows = [{"user_id": 51, "points": 10, "correct": 1, "answered": 1}]
    embed = gbot.build_leaderboard_embed(rows, "Board")
    assert "🛡️" in embed.description
    take = _interaction(1, mod=True)
    run(gbot.badge_take.callback(take, target, choice))
    assert "Took" in take.response.sent[0][0]


def test_badges_never_break_commands_when_off(gbot, monkeypatch):
    monkeypatch.setattr(gbot, "badge_store", None)
    gbot.note_research(1)  # no error
    assert gbot.refresh_badges(1) == []
    inter = _interaction(1)
    run(gbot.badges_command.callback(inter))
    assert "switched off" in inter.response.sent[0][0]
