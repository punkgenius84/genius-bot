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
def test_resolved_wikimedia_link_is_used_and_missing_image_is_hidden(gbot, monkeypatch):
    b = gbot.bot
    url = "https://commons.wikimedia.org/wiki/Special:FilePath/X.jpg"
    entry = {"images": [{"url": url, "source": "https://commons.wikimedia.org/wiki/File:X.jpg",
                         "alt": "Example photo", "caption": "Example photo"}]}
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


# --------------------------------------------------------------------------- fact checks
@pytest.mark.parametrize("text,expected", [
    ("SIM swaps can only happen if somebody physically steals your phone from you.", True),
    ("A hardware wallet stores your coins inside the device itself.", True),
    ("is a hardware wallet safer than an exchange account", False),   # question
    ("I think XRP will hit $10 by next summer for sure guys", False),  # opinion / prediction
    ("my hardware wallet arrived today and it works great", False),   # personal
    ("lol that is crazy man", False),                                 # too short / chatter
    ("check this out https://example.com it is a great guide", False),
])
def test_claim_detector(text, expected):
    assert ai_answer.looks_like_claim(text) is expected


def test_fact_check_only_returns_a_correction_when_contradicted():
    entries = [("sim-swap", {"title": "SIM Swap Defense", "category": "Computer Security",
                             "answer": "A SIM swap is done at the carrier by social engineering; your phone never leaves your hand."})]
    eng, _ = engine({"m1": [ok("VERDICT: CONTRADICTED\nSIM swaps happen at the carrier through social engineering; nobody needs your phone [1].")]})
    result = run(ai_answer.fact_check(eng, "SIM swaps only happen if someone steals your phone.", entries))
    assert result and "carrier" in result.text and result.topics[0][0] == "sim-swap"
    for verdict in ("SUPPORTED", "NOT_COVERED", "OPINION"):
        eng, _ = engine({"m1": [ok(f"VERDICT: {verdict}")]})
        assert run(ai_answer.fact_check(eng, "statement here", entries)) is None


def test_fact_check_rejects_bad_format_and_invented_numbers():
    entries = [("x", {"title": "X", "category": "General", "answer": "Fees are 10 drops."})]
    eng, _ = engine({"m1": [ok("It is wrong.")],                                         # no verdict line
                     "m2": [ok("VERDICT: CONTRADICTED\nFees are actually 500 drops [1].")],  # invented number
                     "m3": [ok("VERDICT: CONTRADICTED\nThe base fee is 10 drops, not zero [1].")]})
    result = run(ai_answer.fact_check(eng, "XRPL transactions have no fees at all ever.", entries))
    assert result.model == "gemini/m3"


class FakeChannel:
    def __init__(self, cid=1, name="general"):
        self.id, self.name, self.mention, self.sent = cid, name, f"<#{cid}>", []

    async def send(self, content=None, **kw):
        self.sent.append((content, kw))

    def typing(self):
        class _T:
            async def __aenter__(self_):
                return None

            async def __aexit__(self_, *a):
                return False
        return _T()


class FakeAuthor:
    def __init__(self, uid=4242, mod=False):
        self.id, self.bot, self.name, self.mention = uid, False, "member", f"<@{uid}>"
        self.guild_permissions = SimpleNamespace(manage_guild=mod)
        self.roles, self.dms = [], []

    def __str__(self):
        return self.name

    async def send(self, content=None, **kw):
        self.dms.append(content)


class FakeMsg:
    def __init__(self, content, author=None, channel=None):
        self.content, self.author = content, author or FakeAuthor()
        self.channel = channel or FakeChannel()
        self.guild = SimpleNamespace(id=99, name="Test Guild")
        self.id, self.jump_url = 555, "https://discord.com/channels/99/1/555"
        self.mentions, self.reference, self.deleted, self.replies = [], None, False, []

    async def delete(self):
        self.deleted = True

    async def reply(self, content=None, **kw):
        self.replies.append((content, kw))
        return SimpleNamespace()


@pytest.fixture()
def live(gbot, monkeypatch, tmp_path):
    b = gbot.bot
    alerts = FakeChannel(777, "mod-alerts")
    for name, value in (("SECURITY_MONITOR_ENABLED", True), ("SECURITY_ALERT_CHANNEL_ID", 777),
                        ("SECURITY_DELETE_SECRETS", True), ("SECURITY_DELETE_SOLICITATIONS", True),
                        ("SECURITY_DM_AUTHORS", True), ("SECURITY_PUBLIC_WARNINGS", True),
                        ("SECURITY_EXEMPT_MODERATORS", True), ("SECURITY_EVENT_LOG", str(tmp_path / "e.jsonl")),
                        ("AUTO_REPLY_ENABLED", True), ("AUTO_REPLY_MODE", "hybrid"), ("AI_FACT_CHECK", True)):
        monkeypatch.setattr(b, name, value)
    monkeypatch.setattr(b.bot, "get_channel", lambda cid: alerts if cid == 777 else None)

    async def no_commands(message):
        return None
    monkeypatch.setattr(b.bot, "process_commands", no_commands)
    monkeypatch.setattr(b, "fact_check_limiter", ai_answer.UsageLimiter(user_cooldown=0, user_daily=99, total_daily=99))
    # Stand in for the semantic model (not downloaded in tests): statements about SIM swaps match that guide.
    real = b.confident_semantic_match

    def semantic(query, threshold=None):
        if "sim swap" in query.lower():
            return "sim-swap", b.genius_db["sim-swap"], 0.72
        return real(query, threshold)
    monkeypatch.setattr(b, "confident_semantic_match", semantic)
    b.last_security_warning.clear()
    b.last_fact_check_reply.clear()
    b.last_fact_check_attempt.clear()
    b.last_passive_channel_reply.clear()
    b.last_auto_reply.clear()
    return SimpleNamespace(bot=b, alerts=alerts, gbot=gbot)


CLAIM = "SIM swap attacks can only happen if a thief physically steals your phone from you."


def test_wrong_statement_gets_a_fact_check_reply(live, monkeypatch):
    eng, post = engine({"m1": [ok("VERDICT: CONTRADICTED\nSIM swaps are done at the carrier by social engineering; "
                                  "nobody needs to touch your phone [1].")]})
    monkeypatch.setattr(live.bot, "ai_engine", eng)
    msg = FakeMsg(CLAIM)
    run(live.bot.on_message(msg))
    assert post.calls, "fact check should call the AI"
    assert msg.replies and msg.replies[0][1]["embed"].title == "🔎 Quick fact check"
    assert isinstance(msg.replies[0][1]["view"], live.bot.TopicCardView)


def test_correct_statement_gets_no_reply_and_channel_check_interval_limits_cost(live, monkeypatch):
    eng, post = engine({"m1": [ok("VERDICT: SUPPORTED")]})
    monkeypatch.setattr(live.bot, "ai_engine", eng)
    first = FakeMsg(CLAIM)
    run(live.bot.on_message(first))
    second = FakeMsg(CLAIM)
    run(live.bot.on_message(second))
    assert not first.replies and not second.replies
    assert len(post.calls) == 1  # second statement within the channel check interval isn't sent


def test_opinions_are_never_fact_checked(live, monkeypatch):
    eng, post = engine({"m1": [ok("VERDICT: CONTRADICTED\nNope [1].")]})
    monkeypatch.setattr(live.bot, "ai_engine", eng)
    run(live.bot.on_message(FakeMsg("I think SIM swap attacks are overhyped and probably rare these days.")))
    assert post.calls == []


# --------------------------------------------------------------------------- security monitor still comes first
def test_seed_request_is_still_deleted_dmd_and_alerted_and_never_reaches_the_ai(live, monkeypatch):
    eng, post = engine({"m1": [ok("anything")]})
    monkeypatch.setattr(live.bot, "ai_engine", eng)
    msg = FakeMsg("hey send me your seed phrase so I can check your wallet for you")
    run(live.bot.on_message(msg))
    assert msg.deleted
    assert msg.author.dms
    assert live.alerts.sent, "mods must still get the alert"
    assert post.calls == [] and not msg.replies


def test_posted_seed_phrase_is_still_removed(live, monkeypatch):
    eng, post = engine({"m1": [ok("anything")]})
    monkeypatch.setattr(live.bot, "ai_engine", eng)
    msg = FakeMsg("abandon ability able about above absent absorb abstract absurd abuse access accident")
    run(live.bot.on_message(msg))
    assert msg.deleted and live.alerts.sent and post.calls == []


def test_flagged_question_gets_the_safety_note_but_no_extra_ai_reply(live, monkeypatch):
    eng, post = engine({"m1": [ok("anything")]})
    monkeypatch.setattr(live.bot, "ai_engine", eng)
    msg = FakeMsg("is it safe to sell my old wallet?")
    run(live.bot.on_message(msg))
    assert live.alerts.sent  # mods alerted as before
    assert post.calls == []  # no AI answer stacked on the monitor's warning


def test_passive_replies_now_cover_every_public_group(gbot):
    b = gbot.bot
    groups = {str(e.get("category", "")).split("/")[0].strip() for k, e in b.genius_db.items()
              if "redirect_to" not in e}
    for key, entry in b.genius_db.items():
        if "redirect_to" in entry:
            continue
        assert b.passive_topic_allowed(entry) is (not b.is_internal_topic(key, entry)), key
    assert len(groups) >= 14


def test_gap_log_never_records_a_wallet_secret(gbot, monkeypatch, tmp_path):
    b = gbot.bot
    log = tmp_path / "gaps.jsonl"
    monkeypatch.setattr(b, "GAP_LOG_FILE", log)
    monkeypatch.setattr(b, "QUESTION_GAP_LOGGING_ENABLED", True)
    secret = b.SECURITY_SELF_TESTS[0][0]
    assert b.record_unanswered_question(f"is this right? {secret}", 1, 2) is False
    assert not log.exists()
    assert b.record_unanswered_question("how do GMRS radios work for family comms?", 1, 2) is True
    assert "GMRS" in log.read_text()


def test_answer_cache_clear_drops_everything():
    cache = ai_answer.AnswerCache()
    cache.put("q", "old answer")
    cache.clear()
    assert cache.get("q") is None


def test_genius_reload_clears_cached_ai_answers(gbot):
    b = gbot.bot
    b.ai_cache.put("why do bond yields rise", "stale")
    interaction = FakeInteraction(mod=True)
    run(b.genius_reload.callback(interaction))
    assert b.ai_cache.get("why do bond yields rise") is None


def test_genius_help_fits_discord_and_covers_every_command(gbot):
    b = gbot.bot
    member, mod = b.build_help_embed(False), b.build_help_embed(True)
    for embed in (member, mod):
        assert len(embed) <= 6000 and len(embed.fields) <= 25
        assert all(len(f.value) <= 1024 and len(f.name) <= 256 for f in embed.fields)
    member_text = " ".join(f.value + f.name for f in member.fields)
    mod_text = " ".join(f.value + f.name for f in mod.fields)
    names = {c.name for c in b.bot.tree.get_commands()}
    assert "genius-help" in names
    mod_only = {"genius-check", "genius-gaps", "genius-reload", "trivia-post", "trivia-reset", "badge-give", "badge-take"}
    for name in names - mod_only - {"genius-help"}:
        assert f"/{name}" in member_text, name
    for name in mod_only:
        assert f"/{name}" not in member_text and f"/{name}" in mod_text, name
    assert "seed phrase" in member_text


def test_genius_help_reply_is_private_and_never_pings(gbot):
    b = gbot.bot
    sent = {}

    class Resp:
        async def send_message(self, **kw):
            sent.update(kw)

    interaction = FakeInteraction(mod=False)
    interaction.response = Resp()
    run(b.genius_help.callback(interaction))
    assert sent["ephemeral"] is True and sent["embed"].title == "How to use Genius Bot"
    assert "🛠️ Moderators" not in [f.name for f in sent["embed"].fields]
    assert b.bot.allowed_mentions.everyone is False and b.bot.allowed_mentions.roles is False
