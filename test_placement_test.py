"""/genius-test placement tests: data validation, scoring and the full Discord flow with fakes (no network)."""
import asyncio
import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

os.environ.setdefault("DISCORD_BOT_TOKEN", "test-token-not-used")

import discord  # noqa: E402

import placement_test  # noqa: E402

ROOT = Path(__file__).parent
DOC = json.loads((ROOT / "placement_tests.json").read_text(encoding="utf-8"))
RAW = json.loads((ROOT / "genius_data.json").read_text(encoding="utf-8"))
LIVE = {k for k, v in RAW.items() if "redirect_to" not in v}


def run(coro):
    return asyncio.run(coro)


class Rec:
    def __init__(self):
        self.calls = []


class FakeResponse:
    def __init__(self, rec):
        self.rec = rec

    async def send_message(self, content=None, **kw):
        self.rec.calls.append(("send_message", dict(kw, content=content)))

    async def edit_message(self, **kw):
        self.rec.calls.append(("edit_message", kw))


class FakeInteraction:
    def __init__(self, user_id=1):
        self.rec = Rec()
        self.response = FakeResponse(self.rec)
        self.user = SimpleNamespace(id=user_id, name="tester", guild_permissions=SimpleNamespace(manage_guild=False), roles=[])


@pytest.fixture(scope="module")
def bot():
    import bot as bot_module
    bot_module.load_genius_data()
    bot_module.load_academy_guides()
    bot_module.load_placement_tests_safely()
    assert bot_module.placement_tests
    return bot_module


def test_placement_file_validates_against_live_topics():
    placement_test.validate_placement_tests(DOC, LIVE)
    assert set(DOC["tracks"]) == {"electronics", "survival"}
    assert len(DOC["tracks"]["electronics"]["levels"]) == 4
    assert len(DOC["tracks"]["survival"]["levels"]) == 3


def test_every_level_has_enough_questions_and_answers_vary():
    for track in DOC["tracks"].values():
        for lvl in track["levels"]:
            assert sum(q["level"] == lvl["level"] for q in track["questions"]) >= 4, lvl["name"]
        for q in track["questions"]:
            assert len(q["options"]) == 4 and q["explanation"]
            assert q["topic"] in {k for lvl in track["levels"] for k in lvl["topics"]} or q["topic"] in LIVE
        assert len({q["answer"] for q in track["questions"]}) >= 3  # not always the same letter


def test_validator_rejects_bad_data():
    bad = json.loads(json.dumps(DOC))
    bad["tracks"]["electronics"]["questions"][0]["answer"] = 9
    with pytest.raises(ValueError):
        placement_test.validate_placement_tests(bad, LIVE)
    bad = json.loads(json.dumps(DOC))
    bad["tracks"]["survival"]["levels"][0]["topics"].append("no-such-guide")
    with pytest.raises(ValueError):
        placement_test.validate_placement_tests(bad, LIVE)


def test_missing_file_turns_the_feature_off_without_errors(tmp_path):
    assert placement_test.load_placement_tests(tmp_path / "missing.json") == {}


def _answers(track, right_levels):
    out = []
    for q in placement_test.ordered_questions(track):
        out.append(q["answer"] if q["level"] in right_levels else (q["answer"] + 1) % len(q["options"]))
    return out


def test_scoring_places_at_highest_consecutive_passed_level():
    track = DOC["tracks"]["electronics"]
    r = placement_test.score_attempt(track, _answers(track, set()))
    assert r["placed_level"] == 0 and r["recommended_level"] == 1 and r["correct"] == 0
    r = placement_test.score_attempt(track, _answers(track, {1, 2}))
    assert r["placed_level"] == 2 and r["recommended_level"] == 3
    assert r["recommended_topics"] == track["levels"][2]["topics"]
    # Passing a higher level does not skip a failed lower one.
    r = placement_test.score_attempt(track, _answers(track, {1, 3, 4}))
    assert r["placed_level"] == 1 and r["recommended_level"] == 2
    r = placement_test.score_attempt(track, _answers(track, {1, 2, 3, 4}))
    assert r["completed_all"] and r["recommended_level"] == 4 and not r["missed"]


def test_seventy_percent_pass_mark():
    track = DOC["tracks"]["survival"]
    answers = _answers(track, {1})
    first_l1 = next(i for i, q in enumerate(placement_test.ordered_questions(track)) if q["level"] == 1)
    q = placement_test.ordered_questions(track)[first_l1]
    answers[first_l1] = (q["answer"] + 1) % 4  # 3 of 4 = 75% still passes
    assert placement_test.score_attempt(track, answers)["placed_level"] == 1


def test_genius_test_command_runs_the_whole_flow_privately(bot):
    for track_id, track in DOC["tracks"].items():
        interaction = FakeInteraction()
        choice = discord.app_commands.Choice(name=track["name"], value=track_id)
        run(bot.genius_test.callback(interaction, choice))
        kind, kw = interaction.rec.calls[-1]
        assert kind == "send_message" and kw["ephemeral"] is True
        view = kw["view"]
        for q in placement_test.ordered_questions(track):
            assert len(kw["embed"]) <= 6000
            button = [b for b in view.children if isinstance(b, bot.PlacementAnswerButton)][q["answer"]]
            step = FakeInteraction()
            run(button.callback(step))
            kind, kw = step.rec.calls[-1]
            assert kind == "edit_message"
            view = kw["view"]
        results = kw["embed"]
        assert f"{len(track['questions'])} of {len(track['questions'])}" in results.title
        assert len(results) <= 6000 and len(results.fields) <= 25
        assert isinstance(view, bot.PlacementResultsView)
        guide_buttons = [b for b in view.children if isinstance(b, bot.PlacementGuideButton)]
        assert guide_buttons
        step = FakeInteraction()
        run(guide_buttons[0].callback(step))
        kind, kw = step.rec.calls[-1]
        assert isinstance(kw["view"], bot.AcademyActionView)


def test_other_members_cannot_answer_someone_elses_test(bot):
    view = bot.PlacementQuestionView("electronics", user_id=1)
    button = [b for b in view.children if isinstance(b, bot.PlacementAnswerButton)][0]
    intruder = FakeInteraction(user_id=2)
    run(button.callback(intruder))
    kind, kw = intruder.rec.calls[-1]
    assert kind == "send_message" and kw["ephemeral"] is True and "someone else" in kw["content"]


def test_retake_and_stop_buttons(bot):
    view = bot.PlacementResultsView("survival", 1, DOC["tracks"]["survival"]["levels"][0]["topics"])
    retake = next(b for b in view.children if getattr(b, "label", "") == "Retake test")
    i = FakeInteraction()
    run(retake.callback(i))
    assert isinstance(i.rec.calls[-1][1]["view"], bot.PlacementQuestionView)
    stop = next(b for b in i.rec.calls[-1][1]["view"].children if getattr(b, "label", "") == "Stop test")
    j = FakeInteraction()
    run(stop.callback(j))
    assert j.rec.calls[-1][1]["view"] is None


def test_unknown_track_gets_a_friendly_message(bot):
    i = FakeInteraction()
    run(bot.genius_test.callback(i, discord.app_commands.Choice(name="x", value="nope")))
    assert "isn't available" in i.rec.calls[-1][1]["content"]
