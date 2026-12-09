"""Tests for the free hosted AI answers (ai_answer.py and its wiring in bot.py).

No network: every provider call goes through a fake post function that records the request.
"""
import asyncio
import os
from types import SimpleNamespace

import pytest

os.environ.setdefault("DISCORD_BOT_TOKEN", "test-token-not-used")

import ai_answer  # noqa: E402
from ai_answer import AIUnavailable, AnswerEngine, ModelSlot  # noqa: E402


def run(coro):
    return asyncio.run(coro)


class Clock:
    def __init__(self, t=1_765_000_000.0):
        self.t = t

    def __call__(self):
        return self.t


def ok(text):
    return 200, {}, {"choices": [{"message": {"content": text}}]}


class FakePost:
    """Replies per model from a script: {model: [response, ...]}; records every request."""

    def __init__(self, script):
        self.script = {k: list(v) for k, v in script.items()}
        self.calls = []

    async def __call__(self, url, headers, payload, timeout):
        self.calls.append((url, payload))
        queue = self.script.get(payload["model"]) or [(500, {}, None)]
        result = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(result, Exception):
            raise result
        return result


def engine(script, clock=None, models=("m1", "m2", "m3"), endpoint=ai_answer.GEMINI_ENDPOINT):
    slots = [ModelSlot(f"gemini/{m}", endpoint, "key", m) for m in models]
    post = FakePost(script)
    return AnswerEngine(slots, post=post, clock=clock or Clock(), log=lambda _: None), post


# --------------------------------------------------------------------------- engine
def test_spent_gemini_quota_rests_until_pacific_midnight_and_next_model_answers():
    clock = Clock()
    eng, post = engine({"m1": [(429, {}, None)], "m2": [ok("answer from m2")]}, clock)
    text, model = run(eng.complete("sys", "user"))
    assert (text, model) == ("answer from m2", "gemini/m2")
    m1 = eng.slots[0]
    assert m1.blocked_until == ai_answer.next_pacific_midnight(clock.t)
    # Rested model is skipped without another HTTP call.
    run(eng.complete("sys", "user"))
    assert [p["model"] for _, p in post.calls] == ["m1", "m2", "m2"]


def test_short_retry_after_only_rests_that_long():
    clock = Clock()
    eng, _ = engine({"m1": [(429, {"Retry-After": "30"}, None)], "m2": [ok("fine")]}, clock)
    run(eng.complete("sys", "user"))
    assert eng.slots[0].blocked_until == clock.t + 30


@pytest.mark.parametrize("status,rest", [(404, 6 * 3600), (400, 6 * 3600), (401, 3600), (503, 120)])
def test_errors_rest_the_model_and_fail_over(status, rest):
    clock = Clock()
    eng, _ = engine({"m1": [(status, {}, None)], "m2": [ok("fine")]}, clock)
    assert run(eng.complete("sys", "user"))[1] == "gemini/m2"
    assert eng.slots[0].blocked_until == clock.t + rest


def test_network_error_fails_over():
    eng, _ = engine({"m1": [OSError("down")], "m2": [ok("fine")]})
    assert run(eng.complete("sys", "user"))[0] == "fine"


def test_rejected_answer_tries_next_model_without_resting_the_first():
    eng, _ = engine({"m1": [ok("It costs $999.")], "m2": [ok("It costs $40 [1].")]})
    text, model = run(eng.complete("s", "u", validate=lambda t: "bad" if "999" in t else None))
    assert model == "gemini/m2" and eng.slots[0].blocked_until == 0


def test_everything_unavailable_raises():
    eng, _ = engine({"m1": [(429, {}, None)], "m2": [(500, {}, None)], "m3": [ok("")]})
    with pytest.raises(AIUnavailable):
        run(eng.complete("s", "u"))


def test_reasoning_tags_are_stripped():
    eng, _ = engine({"m1": [ok("<think>hmm</think>Final answer.")]})
    assert run(eng.complete("s", "u"))[0] == "Final answer."


def test_slots_from_env_order(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    monkeypatch.setenv("GROQ_API_KEY", "q")
    monkeypatch.delenv("GEMINI_MODELS", raising=False)
    names = [s.name for s in ai_answer.build_slots_from_env()]
    assert names[0] == "gemini/gemini-3.8-flash"
    assert names.index("groq/openai/gpt-oss-120b") == len(ai_answer.DEFAULT_GEMINI_MODELS)
    assert names[-1] == "gemini/gemma-4-26b-it"
    monkeypatch.setenv("GEMINI_MODELS", "a, b")
    assert [s.name for s in ai_answer.build_slots_from_env()] == ["gemini/a", "gemini/b", "groq/openai/gpt-oss-120b"]
    monkeypatch.delenv("GEMINI_API_KEY")
    monkeypatch.delenv("GROQ_API_KEY")
    assert ai_answer.build_slots_from_env() == []


# --------------------------------------------------------------------------- answer checks
def test_ungrounded_numbers_catches_invented_figures_only():
    context = "A Faraday bag costs $25 to $40. Keep 3 days of water, 1 gallon per person."
    assert ai_answer.ungrounded_numbers("Expect $25-$40 [1]. Keep 3 days [2].", context) == []
    assert ai_answer.ungrounded_numbers("A good bag is $129.", context) == ["129"]
    assert ai_answer.ungrounded_numbers("Step 2: seal it.", context) == []  # single digits ignored


def test_clip_answer_neutralizes_mass_pings_and_trims_at_a_sentence():
    text = "@everyone look. " + "Sentence here. " * 300
    clipped = ai_answer.clip_answer(text, 200)
    assert "@everyone" not in clipped and len(clipped) <= 205 and clipped.endswith("…")


def test_grounded_answer_uses_numbered_excerpts_and_rejects_invented_numbers():
    entries = [("water", {"title": "Water Storage", "category": "Preparedness", "answer": "Store 1 gallon per person per day for 14 days."})]
    eng, post = engine({"m1": [ok("Buy a 500 gallon tank.")], "m2": [ok("Store 1 gallon per person per day for 14 days [1].")]})
    answer = run(ai_answer.answer_question(eng, "how much water?", entries, allow_general=True))
    assert answer.grounded and answer.topics == [("water", "Water Storage", "Preparedness")]
    assert "[1] Water Storage" in post.calls[0][1]["messages"][1]["content"]
    assert answer.model == "gemini/m2"


def test_general_answers_only_when_allowed():
    eng, post = engine({"m1": [ok("General info.")]})
    with pytest.raises(AIUnavailable):
        run(ai_answer.answer_question(eng, "q", [], allow_general=False))
    assert post.calls == []
    answer = run(ai_answer.answer_question(eng, "q", [], allow_general=True))
    assert not answer.grounded and answer.text == "General info."


def test_usage_limiter_cooldown_daily_and_total():
    clock = Clock()
    lim = ai_answer.UsageLimiter(user_cooldown=10, user_daily=2, total_daily=3, clock=clock)
    assert lim.check(1) is None
    lim.record(1)
    assert "wait" in lim.check(1)
    clock.t += 11
    lim.record(1)
    clock.t += 11
    assert "limit" in lim.check(1)
    assert lim.check(1, exempt=True) is None
    lim.record(2)
    assert "budget" in lim.check(3)
    clock.t += 86400
    assert lim.check(1) is None


def test_cache_expires():
    clock = Clock()
    cache = ai_answer.AnswerCache(ttl=60, clock=clock)
    cache.put("q", "a")
    assert cache.get("q") == "a"
    clock.t += 61
    assert cache.get("q") is None


# --------------------------------------------------------------------------- bot wiring
class Rec:
    def __init__(self):
        self.calls = []


class FakeFollowup:
    def __init__(self, rec):
        self.rec = rec

    async def send(self, content=None, **kw):
        self.rec.calls.append(("followup", content, kw))
        return SimpleNamespace()


class FakeInteraction:
    def __init__(self, mod=False):
        self.rec = Rec()
        self.followup = FakeFollowup(self.rec)
        self.response = SimpleNamespace(defer=self._defer)
        self.user = SimpleNamespace(id=7 if not mod else 1, guild_permissions=SimpleNamespace(manage_guild=mod), roles=[])

    async def _defer(self, **kw):
        self.rec.calls.append(("defer", None, kw))


@pytest.fixture()
def gbot(monkeypatch):
    import bot as bot_module
    bot_module.load_genius_data()
    bot_module.load_academy_guides()
    eng, post = engine({"m1": [ok("Lock your number with a carrier PIN and port-out protection [1].")]})
    monkeypatch.setattr(bot_module, "ai_engine", eng)
    monkeypatch.setattr(bot_module, "AI_ENABLED", True)
    monkeypatch.setattr(bot_module, "ai_cache", ai_answer.AnswerCache())
    monkeypatch.setattr(bot_module, "ai_limiter", ai_answer.UsageLimiter(user_cooldown=0, user_daily=99, total_daily=99))
    return SimpleNamespace(bot=bot_module, post=post, engine=eng)


def _slash(b, question, mod=False):
    interaction = FakeInteraction(mod=mod)
    run(b.genius.callback(interaction, question))
    return [c for c in interaction.rec.calls if c[0] == "followup"]


QUESTION = "how do i stop someone from stealing my phone number with a sim swap"


def test_genius_question_gets_ai_answer_with_guide_button(gbot):
    sends = _slash(gbot.bot, QUESTION)
    assert len(sends) == 1
    kw = sends[0][2]
    embed = kw["embed"]
    assert embed.title.startswith("🧠")
    assert "carrier PIN" in embed.description
    assert any(f.name == "From the Genius field guides" for f in embed.fields)
    assert isinstance(kw["view"], gbot.bot.TopicCardView) and kw["ephemeral"] is True
    prompt = gbot.post.calls[0][1]["messages"][1]["content"]
    assert "SIM" in prompt or "sim" in prompt.lower()


def test_exact_topic_name_opens_the_guide_without_ai(gbot):
    key, entry = next((k, e) for k, e in gbot.bot.genius_db.items()
                      if "redirect_to" not in e and not gbot.bot.is_internal_topic(k, e))
    sends = _slash(gbot.bot, entry["title"])
    assert sends and gbot.post.calls == []


def test_secret_in_question_is_refused_and_never_sent(gbot):
    seed = "abandon ability able about above absent absorb abstract absurd abuse access accident"
    sends = _slash(gbot.bot, seed)
    assert gbot.post.calls == [] and "wallet secret" in sends[0][1]


def test_ai_outage_falls_back_to_the_topic_cards(gbot, monkeypatch):
    eng, post = engine({"m1": [(500, {}, None)], "m2": [(500, {}, None)], "m3": [(500, {}, None)]})
    monkeypatch.setattr(gbot.bot, "ai_engine", eng)
    sends = _slash(gbot.bot, QUESTION)
    assert post.calls and sends
    assert not any((c[2].get("embed") and c[2]["embed"].title.startswith("🧠")) for c in sends)


def test_unmatched_question_gets_labeled_general_answer(gbot, monkeypatch):
    eng, post = engine({"m1": [ok("Bananas are berries.")]})
    monkeypatch.setattr(gbot.bot, "ai_engine", eng)
    sends = _slash(gbot.bot, "are bananas technically berries in botany")
    embed = sends[0][2]["embed"]
    assert "not from the Genius field guides" in embed.footer.text
    assert "view" not in sends[0][2]


def test_passive_reply_never_uses_general_answers(gbot):
    answer = run(gbot.bot.get_ai_answer("are bananas technically berries in botany", 7, passive=True))
    assert answer is None and gbot.post.calls == []


def test_member_limits_fall_back_to_cards_but_mods_are_exempt(gbot, monkeypatch):
    monkeypatch.setattr(gbot.bot, "ai_limiter", ai_answer.UsageLimiter(user_cooldown=0, user_daily=0, total_daily=99))
    assert run(gbot.bot.get_ai_answer(QUESTION, 7)) is None
    assert run(gbot.bot.get_ai_answer(QUESTION, 1, exempt=True)) is not None


def test_bot_output_never_pings():
    import bot as bot_module
    mentions = bot_module.bot.allowed_mentions
    assert not mentions.everyone and not mentions.users and not mentions.roles


# --------------------------------------------------------------------------- images and /genius-check
def _remote_image_topic(b):
    return next((k, e) for k, e in b.genius_db.items()
                if isinstance(e.get("images"), list) and e["images"] and e["images"][0].get("url"))


def test_resolved_wikimedia_link_is_used_and_missing_image_is_hidden(gbot, monkeypatch):
    b = gbot.bot
    key, entry = _remote_image_topic(b)
    url = entry["images"][0]["url"]
    monkeypatch.setitem(b.resolved_image_urls, url, "https://upload.wikimedia.org/wikipedia/commons/a/ab/X.jpg")
    embed = b.add_topic_image(b.discord.Embed(title="t"), entry)
    assert embed.image.url == "https://upload.wikimedia.org/wikipedia/commons/a/ab/X.jpg"
    monkeypatch.setitem(b.resolved_image_urls, url, None)
    embed = b.add_topic_image(b.discord.Embed(title="t"), entry)
    assert not embed.image.url and not embed.fields


def test_genius_check_is_moderator_only(gbot):
    rec = []

    async def send_message(content=None, **kw):
        rec.append(content)

    interaction = SimpleNamespace(user=SimpleNamespace(id=7, guild_permissions=SimpleNamespace(manage_guild=False), roles=[]),
                                  response=SimpleNamespace(send_message=send_message))
    run(gbot.bot.genius_check.callback(interaction))
    assert rec and "moderators" in rec[0]


def test_security_self_test_phrases_match_the_monitor(gbot):
    import security_monitor
    for text, expected in gbot.bot.SECURITY_SELF_TESTS:
        result = security_monitor.scan_message(text)
        got = "secret" if result.has_secret else ("flag" if result.findings else "ignore")
        assert got == expected, text
