"""10-a-day general trivia, the Open Trivia DB download, weekly/monthly boards and champions."""
import asyncio
import base64
import os
from datetime import datetime, time, timedelta, timezone
from types import SimpleNamespace

import pytest

os.environ.setdefault("DISCORD_BOT_TOKEN", "test-token-not-used")

import opentdb  # noqa: E402
import trivia  # noqa: E402

ET = timezone(timedelta(hours=-5))
TIMES = trivia.parse_post_times("9:00,10:30,12:00,13:30,15:00,16:30,18:00,19:30,21:00,22:30")


def run(coro):
    return asyncio.run(coro)


def utc(y, m, d, h=0, mi=0):
    return datetime(y, m, d, h, mi, tzinfo=ET).astimezone(timezone.utc)


# --------------------------------------------------------------------------- schedule
def test_ten_slots_and_one_catch_up_not_a_burst():
    assert len(TIMES) == 10
    assert not trivia.is_slot_due(utc(2026, 12, 23, 8, 59), ET, TIMES, None)     # nothing before 9 AM
    assert trivia.is_slot_due(utc(2026, 12, 23, 9, 0), ET, TIMES, None)
    posted = utc(2026, 12, 23, 9, 0).isoformat()
    assert not trivia.is_slot_due(utc(2026, 12, 23, 10, 29), ET, TIMES, posted)
    assert trivia.is_slot_due(utc(2026, 12, 23, 10, 30), ET, TIMES, posted)
    # Bot off from 9:00 until 2 PM: one catch-up post for the 13:30 slot, then wait for 15:00.
    assert trivia.is_slot_due(utc(2026, 12, 23, 14, 0), ET, TIMES, posted)
    caught_up = utc(2026, 12, 23, 14, 0).isoformat()
    assert not trivia.is_slot_due(utc(2026, 12, 23, 14, 59), ET, TIMES, caught_up)
    # The 22:30 question stays open overnight; nothing posts at 3 AM.
    late = utc(2026, 12, 23, 22, 30).isoformat()
    assert not trivia.is_slot_due(utc(2026, 12, 24, 3, 0), ET, TIMES, late)
    with pytest.raises(ValueError):
        trivia.parse_post_times("9:00, noon")


# --------------------------------------------------------------------------- Open Trivia DB
def b64(text):
    return base64.b64encode(text.encode()).decode()


def item(q, correct, wrong, kind="multiple", category="General Knowledge"):
    return {"type": b64(kind), "difficulty": b64("easy"), "category": b64(category), "question": b64(q),
            "correct_answer": b64(correct), "incorrect_answers": [b64(w) for w in wrong]}


def test_clean_item_keeps_good_and_drops_dated_or_broken():
    good = opentdb.clean_item(item("What is the capital of France?", "Paris", ["Rome", "Madrid", "Berlin"]))
    assert good["choices"][good["answer"]] == "Paris" and good["id"].startswith("otdb-")
    assert good["source"] == opentdb.SOURCE
    tf = opentdb.clean_item(item("The sun is a star.", "True", ["False"], kind="boolean"))
    assert tf["choices"] == ["True", "False"] and tf["answer"] == 0
    tf2 = opentdb.clean_item(item("Sharks are mammals.", "False", ["True"], kind="boolean"))
    assert tf2["answer"] == 1
    assert opentdb.clean_item(item("Who is currently the CEO of Apple?", "Tim Cook", ["A", "B", "C"])) is None
    assert opentdb.clean_item(item("Q?", "x" * 81, ["a", "b", "c"])) is None
    assert opentdb.clean_item(item("Q?", "Same", ["same", "b", "c"])) is None
    assert opentdb.clean_item({"question": "!!!"}) is None
    trivia.validate_bank({"questions": [good, tf, tf2]})


def test_download_walks_categories_with_one_token_and_shrinks_requests(tmp_path):
    calls = []
    pool = {9: [item(f"Q9-{i}?", "a", ["b", "c", "d"]) for i in range(60)],
            22: [item(f"Q22-{i}?", "a", ["b", "c", "d"]) for i in range(7)]}

    async def fetch(url, params):
        calls.append(params)
        if url == opentdb.TOKEN_API:
            return {"response_code": 0, "token": "tok"}
        assert params["token"] == "tok" and params["encode"] == "base64"
        left = pool.get(params["category"], [])
        if not left:
            return {"response_code": 4, "results": []}
        if len(left) < params["amount"]:
            return {"response_code": 1, "results": []}
        out, pool[params["category"]] = left[:params["amount"]], left[params["amount"]:]
        return {"response_code": 0, "results": out}

    async def no_sleep(_):
        return None
    got = run(opentdb.download_all(fetch, [9, 22], sleep=no_sleep, log=lambda *_: None))
    assert len(got) == 67 and len({q["id"] for q in got}) == 67
    path = tmp_path / "otdb.json"
    opentdb.save(path, got)
    loaded, when = opentdb.load(path)
    assert len(loaded) == 67 and when is not None
    assert opentdb.load(tmp_path / "missing.json") == ([], None)


def test_default_categories_cover_a_year():
    counts = {9: 469, 10: 120, 11: 301, 12: 495, 13: 36, 14: 196, 16: 78, 17: 299, 18: 192, 19: 80, 20: 71,
              21: 176, 22: 383, 23: 411, 25: 59, 27: 99, 28: 87, 30: 40}  # verified counts, 2026-12-23
    assert set(opentdb.DEFAULT_CATEGORIES) == set(counts)
    assert sum(counts.values()) + 106 >= 3650  # 10 a day for a year, before dated questions are dropped


# --------------------------------------------------------------------------- boards and champions
@pytest.fixture
def store(tmp_path):
    s = trivia.TriviaStore(tmp_path / "t.db", points_correct=10, first_bonus=0)
    yield s
    s.close()


def _play(store, when, winners, track="general", n=[0]):
    """One question on `when`; every user in winners answers right."""
    n[0] += 1
    pid = store.create_post(f"q{n[0]}", ["a", "b"], 0, when.date().isoformat(), track=track, now=when)
    store.set_message(pid, 10_000 + n[0], 1)
    for uid in winners:
        store.record_answer(10_000 + n[0], uid, 0, now=when + timedelta(minutes=1))


def test_week_month_and_back_ranges(store):
    now = utc(2026, 12, 23, 12)
    _play(store, utc(2026, 12, 22, 12), [1])          # this week (Mon Dec 21)
    _play(store, utc(2026, 12, 15, 12), [2, 3])       # last week
    _play(store, utc(2026, 11, 10, 12), [3])          # last month
    s, u, label = trivia.period_range("week", 0, now, ET)
    assert [r["user_id"] for r in store.leaderboard(since=s, until=u, track="general")] == [1]
    s, u, label = trivia.period_range("week", 1, now, ET)
    assert label.startswith("last week") and len(store.leaderboard(since=s, until=u, track="general")) == 2
    s, u, label = trivia.period_range("month", 1, now, ET)
    assert label == "November 2026"
    assert [r["user_id"] for r in store.leaderboard(since=s, until=u, track="general")] == [3]


def test_year_awards_most_months_and_weeks_with_tie_rule(store):
    # User 1 wins Jan and Feb, user 2 wins Mar and Apr (tied on months), user 2 scores more in the year.
    _play(store, utc(2027, 1, 5, 12), [1])
    _play(store, utc(2027, 2, 9, 12), [1])
    _play(store, utc(2027, 3, 9, 12), [2])
    _play(store, utc(2027, 4, 13, 12), [2])
    _play(store, utc(2027, 4, 14, 12), [2])
    a = store.year_awards("general", 2027, ET, now_utc=utc(2028, 1, 1, 12))
    assert len(a["months"]) == 12
    assert a["most_months"] == [2] and a["most_months_count"] == 2      # tie on 2 months, 2 has more points
    assert a["most_weeks"] == [2] and a["most_weeks_count"] == 2  # 1 and 2 won 2 weeks each: points decide
    # Not finished yet: only past months count.
    partial = store.year_awards("general", 2027, ET, now_utc=utc(2027, 3, 15, 12))
    assert len(partial["months"]) == 2 and partial["most_months"] == [1]


def test_year_awards_shared_when_points_tie_too(store):
    _play(store, utc(2027, 1, 5, 12), [1])
    _play(store, utc(2027, 2, 9, 12), [2])
    a = store.year_awards("general", 2027, ET, now_utc=utc(2028, 1, 2))
    assert a["most_months"] == [1, 2]


# --------------------------------------------------------------------------- through bot.py
class FakeChannel:
    def __init__(self, cid=800, name="general-trivia"):
        self.id, self.name, self.mention, self.sent, self.messages = cid, name, f"<#{cid}>", [], {}

    async def send(self, content=None, **kw):
        msg = SimpleNamespace(id=9000 + len(self.sent), edits=[])

        async def edit(**k):
            msg.edits.append(k)
        msg.edit = edit
        self.messages[msg.id] = msg
        self.sent.append(kw)
        return msg

    async def fetch_message(self, mid):
        return self.messages[mid]


@pytest.fixture
def gbot(tmp_path, monkeypatch):
    import bot as bot_module
    t = trivia.TriviaStore(tmp_path / "trivia.db")
    monkeypatch.setattr(bot_module, "trivia_store", t)
    monkeypatch.setattr(bot_module, "badge_store", None)
    monkeypatch.setattr(bot_module, "GENERAL_TRIVIA_ENABLED", True)
    monkeypatch.setattr(bot_module, "general_trivia_questions",
                        trivia.load_bank(bot_module.GENERAL_TRIVIA_QUESTIONS_FILE))
    monkeypatch.setattr(bot_module, "_trivia_post_lock", asyncio.Lock())
    monkeypatch.setattr(bot_module, "TRIVIA_TZ", ET)
    yield bot_module
    t.close()


def test_general_posts_ten_times_across_the_day(gbot, monkeypatch):
    ch = FakeChannel()
    monkeypatch.setattr(gbot, "TRIVIA_ENABLED", False)
    monkeypatch.setattr(gbot, "find_trivia_channel", lambda track="xrp": ch)
    clock = {"now": utc(2026, 12, 23, 8, 0)}

    class FakeDT(datetime):
        @classmethod
        def now(cls, tz=None):
            return clock["now"]
    monkeypatch.setattr(gbot, "datetime", FakeDT)
    while clock["now"] < utc(2026, 12, 24, 8, 0):
        run(gbot.trivia_scheduler.coro())
        clock["now"] += timedelta(minutes=15)
    assert len(ch.sent) == 10
    titles = [kw["embed"].title for kw in ch.sent]
    assert titles[0].endswith("#1") and titles[-1].endswith("#10")


def test_reveal_uses_the_stored_question_if_the_bank_changes(gbot, monkeypatch):
    ch = FakeChannel()
    q = {"id": "otdb-abc", "question": "Gone?", "choices": ["Yes", "No"], "answer": 0,
         "explanation": "Category: Test.", "source": opentdb.SOURCE}
    monkeypatch.setattr(gbot, "general_trivia_questions", [q])
    monkeypatch.setattr(gbot.bot, "get_channel", lambda cid: ch)
    run(gbot.post_trivia_question(ch, track="general"))
    monkeypatch.setattr(gbot, "general_trivia_questions", gbot.trivia.load_bank(gbot.GENERAL_TRIVIA_QUESTIONS_FILE))
    run(gbot.post_trivia_question(ch, track="general"))
    reveal = ch.messages[9000].edits[-1]["embed"]
    assert reveal.description == "Gone?" and "Open Trivia DB" in reveal.footer.text


def test_leaderboard_defaults_to_month_and_shows_past_winners(gbot):
    ch = FakeChannel()
    run(gbot.post_trivia_question(ch, track="general"))
    post = gbot.trivia_store.last_post("general")
    gbot.trivia_store.record_answer(post["message_id"], 5, post["answer_index"])
    sent = []

    async def send_message(content=None, **kw):
        sent.append(kw)
    inter = SimpleNamespace(response=SimpleNamespace(send_message=send_message), user=SimpleNamespace(id=5))
    run(gbot.trivia_leaderboard.callback(inter, None, SimpleNamespace(value="general")))
    embed = sent[0]["embed"]
    assert "(this month)" in embed.title and "<@5>" in embed.description
    assert any(f.name == "Past winners" for f in embed.fields) and "pts this month" in embed.footer.text
    run(gbot.trivia_leaderboard.callback(inter, SimpleNamespace(value="week"), SimpleNamespace(value="general"), 1))
    assert "last week" in sent[1]["embed"].title
    run(gbot.trivia_champions.callback(inter, SimpleNamespace(value="general")))
    names = [f.name for f in sent[2]["embed"].fields]
    assert names == ["Weekly winners (last 8 weeks)", "Monthly winners (last 6 months)"]
    run(gbot.trivia_champions.callback(inter, SimpleNamespace(value="general"), 2026))
    assert "2026 Champions" in sent[3]["embed"].title


def test_year_end_post_on_first_question_of_new_year(gbot):
    ch = FakeChannel()
    run(gbot.post_trivia_question(ch, now=utc(2026, 12, 31, 22, 30), track="general"))
    run(gbot.post_trivia_question(ch, now=utc(2027, 1, 1, 9, 0), track="general"))
    titles = [kw["embed"].title for kw in ch.sent]
    assert "2026 Champions" in titles[1] and "Trivia #2" in titles[2]
    run(gbot.post_trivia_question(ch, now=utc(2027, 1, 1, 10, 30), track="general"))
    assert len(ch.sent) == 4  # only once
