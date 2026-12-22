"""Daily XRP trivia and welcome message: question bank, scoring, schedule and message text."""
import json
import random
from datetime import datetime, time, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest

import trivia
import welcome

ROOT = Path(__file__).resolve().parent
ET = timezone(timedelta(hours=-5))


# --------------------------------------------------------------------------- question bank
def test_question_bank_is_valid_and_big_enough():
    questions = trivia.load_bank(ROOT / "trivia_questions.json")
    assert len(questions) >= 60
    for q in questions:
        assert len(q["choices"]) == 4, q["id"]
        assert q["source"].strip(), q["id"]


def test_question_bank_rejects_bad_entries():
    good = {"id": "a", "question": "Q?", "choices": ["x", "y"], "answer": 1, "explanation": "e", "source": "s"}
    trivia.validate_bank({"questions": [good]})
    bad_cases = [
        {"questions": []},
        {"questions": [dict(good, answer=2)]},
        {"questions": [dict(good, answer=True)]},
        {"questions": [dict(good, choices=["x", "X"])]},
        {"questions": [dict(good, source="")]},
        {"questions": [good, dict(good)]},  # duplicate id
        {"questions": [dict(good, choices=["x" * 81, "y"])]},
    ]
    for case in bad_cases:
        with pytest.raises(trivia.TriviaBankError):
            trivia.validate_bank(case)


def test_dated_facts_match_current_values():
    """Reserves changed in Dec 2024 by validator vote. Keep the bank in line with xrpl.org."""
    by_id = {q["id"]: q for q in trivia.load_bank(ROOT / "trivia_questions.json")}
    assert by_id["xrpl-base-reserve"]["choices"][by_id["xrpl-base-reserve"]["answer"]] == "1 XRP"
    assert by_id["xrpl-owner-reserve"]["choices"][by_id["xrpl-owner-reserve"]["answer"]] == "0.2 XRP"
    assert "checked" in by_id["xrpl-base-reserve"]["source"]


# --------------------------------------------------------------------------- schedule
def test_post_time_parsing():
    assert trivia.parse_post_time("12:00") == time(12, 0)
    assert trivia.parse_post_time("7:05") == time(7, 5)
    assert trivia.parse_post_time("19") == time(19, 0)
    for bad in ("25:00", "noon", "", "12:60"):
        with pytest.raises(ValueError):
            trivia.parse_post_time(bad)


def test_post_due_once_per_local_day_with_catch_up():
    noon = time(12, 0)
    before = datetime(2026, 12, 22, 16, 59, tzinfo=timezone.utc)  # 11:59 ET
    at = datetime(2026, 12, 22, 17, 0, tzinfo=timezone.utc)       # 12:00 ET
    late = datetime(2026, 12, 23, 3, 0, tzinfo=timezone.utc)      # 22:00 ET same day
    assert not trivia.is_post_due(before, ET, noon, None)
    assert trivia.is_post_due(at, ET, noon, None)
    assert trivia.is_post_due(late, ET, noon, "2026-12-21")       # bot was offline at noon: catch up
    assert not trivia.is_post_due(late, ET, noon, "2026-12-22")   # already posted today
    next_day = datetime(2026, 12, 23, 17, 1, tzinfo=timezone.utc)
    assert trivia.is_post_due(next_day, ET, noon, "2026-12-22")


def test_timezone_resolves_or_falls_back():
    tz, label = trivia.resolve_timezone("America/New_York")
    assert tz.utcoffset(datetime(2026, 12, 22)) == timedelta(hours=-5)
    tz, label = trivia.resolve_timezone("Not/AZone")
    assert "fixed" in label and tz.utcoffset(None) == timedelta(hours=-5)


# --------------------------------------------------------------------------- store
@pytest.fixture
def store(tmp_path):
    s = trivia.TriviaStore(tmp_path / "trivia.db", points_correct=10, first_bonus=5)
    yield s
    s.close()


def _post(store, message_id, answer_index=1, day="2026-12-22", qid="q1"):
    post_id = store.create_post(qid, ["a", "b", "c", "d"], answer_index, day, channel_id=7)
    store.set_message(post_id, message_id, 7)
    return post_id


def test_scoring_first_bonus_and_one_answer_each(store):
    _post(store, 100, answer_index=2)
    first = store.record_answer(100, 1, 2)
    assert first.status == "recorded" and first.correct and first.first and first.points == 15
    second = store.record_answer(100, 2, 2)
    assert second.correct and not second.first and second.points == 10
    wrong = store.record_answer(100, 3, 0)
    assert wrong.status == "recorded" and not wrong.correct and wrong.points == 0
    again = store.record_answer(100, 1, 0)
    assert again.status == "already" and again.previous_choice == 2
    assert store.record_answer(999, 1, 0).status == "unknown"
    assert store.post_stats(1) == (3, 2)


def test_closed_question_takes_no_answers(store):
    post_id = _post(store, 100)
    store.close_post(post_id)
    assert store.record_answer(100, 1, 1).status == "closed"


def test_leaderboard_order_month_filter_and_stats(store):
    _post(store, 100, answer_index=0, qid="q1")
    store.record_answer(100, 1, 0, now=datetime(2026, 11, 30, tzinfo=timezone.utc))  # 15, last month
    store.record_answer(100, 2, 0, now=datetime(2026, 11, 30, 1, tzinfo=timezone.utc))  # 10
    store.close_post(1)
    _post(store, 200, answer_index=0, qid="q2", day="2026-12-01")
    store.record_answer(200, 2, 0, now=datetime(2026, 12, 1, 18, tzinfo=timezone.utc))  # 15
    store.record_answer(200, 1, 3, now=datetime(2026, 12, 1, 19, tzinfo=timezone.utc))  # 0
    board = store.leaderboard()
    assert [r["user_id"] for r in board] == [2, 1]
    assert board[0]["points"] == 25
    month = store.leaderboard(since=trivia.month_start(datetime(2026, 12, 22, 17, tzinfo=timezone.utc), ET))
    assert [r["user_id"] for r in month] == [2]
    stats = store.user_stats(1)
    assert stats["rank"] == 2 and stats["points"] == 15 and stats["answered"] == 2 and stats["streak"] == 0
    assert store.user_stats(2)["streak"] == 2


def test_streak_ignores_todays_open_question(store):
    _post(store, 100, answer_index=0, qid="q1")
    store.record_answer(100, 5, 0)
    store.close_post(1)
    _post(store, 200, answer_index=0, qid="q2", day="2026-12-23")
    assert store.streak(5) == 1  # hasn't answered today's yet: streak still counts
    store.close_post(2)
    assert store.streak(5) == 0  # missed it


def test_question_rotation_covers_bank_before_repeating(store):
    questions = [{"id": f"q{i}", "choices": ["a", "b", "c", "d"], "answer": 0} for i in range(5)]
    rng = random.Random(1)
    seen = []
    for day in range(10):
        q = store.pick_question(questions, rng)
        seen.append(q["id"])
        store.create_post(q["id"], q["choices"], 0, f"d{day}")
    assert sorted(seen[:5]) == sorted(q["id"] for q in questions)
    assert sorted(seen[5:]) == sorted(q["id"] for q in questions)
    assert all(a != b for a, b in zip(seen, seen[1:]))


def test_shuffled_choices_keep_the_right_answer():
    q = {"choices": ["right", "w1", "w2", "w3"], "answer": 0}
    for seed in range(20):
        choices, idx = trivia.TriviaStore.shuffled_choices(q, random.Random(seed))
        assert choices[idx] == "right" and sorted(choices) == sorted(q["choices"])


def test_failed_post_can_be_removed(store):
    post_id = store.create_post("q1", ["a", "b"], 0, "2026-12-22")
    store.delete_post(post_id)
    assert store.last_post_day() is None


# --------------------------------------------------------------------------- welcome
def _channel(cid, name):
    return SimpleNamespace(id=cid, name=name, mention=f"<#{cid}>")


def test_welcome_text_tags_member_and_lists_shop_and_channels():
    guild = SimpleNamespace(text_channels=[_channel(1, "rules"), _channel(2, "xrp-market-report"), _channel(3, "general")])
    channels = welcome.resolve_channels(guild, ["#rules", "missing-channel", "2", "general"])
    assert [c.id for c in channels] == [1, 2, 3]
    text = welcome.build_welcome_text("<@42>", "Wayne's World After Dark", channels=channels, trivia_on=True)
    assert "<@42>" in text and "Wayne's World After Dark" in text
    for product in welcome.DEFAULT_PRODUCTS:
        assert product in text
    assert "Server Shop" in text and "<#1>" in text and "/trivia-leaderboard" in text
    assert "seed phrase" in text
    assert len(text) < 2000


def test_welcome_shop_link_and_lists_from_env():
    assert welcome.parse_list("", ("a",)) == ["a"]
    assert welcome.parse_list("none", ("a",)) == []
    assert welcome.parse_list("One, Two", ()) == ["One", "Two"]
    assert welcome.parse_list("LLC, Trust Pack|Kit", ()) == ["LLC, Trust Pack", "Kit"]
    text = welcome.build_welcome_text("<@1>", "S", products=["Kit"], shop_link="https://example.com/shop")
    assert "[Server Shop](https://example.com/shop)" in text
    assert "/trivia" not in text
    assert "🛒" not in welcome.build_welcome_text("<@1>", "S", products=[])
