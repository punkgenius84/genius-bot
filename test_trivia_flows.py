"""Trivia buttons, posting/reveal and the welcome message, driven through bot.py with fake Discord objects."""
import asyncio
import os
from types import SimpleNamespace

import pytest

os.environ.setdefault("DISCORD_BOT_TOKEN", "test-token-not-used")

import discord  # noqa: E402

import trivia  # noqa: E402


def run(coro):
    return asyncio.run(coro)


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


class FakeFollowup:
    def __init__(self):
        self.sent = []

    async def send(self, content=None, **kw):
        self.sent.append((content, kw))


class FakeInteraction:
    def __init__(self, user_id=1, message_id=None, mod=False, channel=None):
        self.response = FakeResponse()
        self.followup = FakeFollowup()
        self.user = SimpleNamespace(id=user_id, guild_permissions=SimpleNamespace(manage_guild=mod), roles=[])
        self.message = SimpleNamespace(id=message_id)
        self.channel = channel


class FakePostedMessage:
    def __init__(self, mid):
        self.id = mid
        self.edits = []

    async def edit(self, **kw):
        self.edits.append(kw)


class FakeChannel:
    def __init__(self, cid=700, name="xrp-trivia", fail=False):
        self.id = cid
        self.name = name
        self.mention = f"<#{cid}>"
        self.fail = fail
        self.sent = []
        self.messages = {}

    async def send(self, content=None, **kw):
        if self.fail:
            raise discord.Forbidden(SimpleNamespace(status=403, reason="test"), "no perms")
        msg = FakePostedMessage(9000 + len(self.sent))
        self.messages[msg.id] = msg
        self.sent.append((content, kw))
        return msg

    async def fetch_message(self, mid):
        return self.messages[mid]


@pytest.fixture
def bot(tmp_path, monkeypatch):
    import bot as bot_module
    store = trivia.TriviaStore(tmp_path / "trivia.db", points_correct=10, first_bonus=5)
    monkeypatch.setattr(bot_module, "trivia_store", store)
    monkeypatch.setattr(bot_module, "trivia_questions", trivia.load_bank(bot_module.TRIVIA_QUESTIONS_FILE))
    monkeypatch.setattr(bot_module, "TRIVIA_ENABLED", True)
    monkeypatch.setattr(bot_module, "_trivia_post_lock", asyncio.Lock())
    yield bot_module
    store.close()


def _fresh_lock(bot):
    bot._trivia_post_lock = asyncio.Lock()


def test_post_answer_and_reveal_flow(bot, monkeypatch):
    channel = FakeChannel()
    monkeypatch.setattr(bot.bot, "get_channel", lambda cid: channel if cid == channel.id else None)

    async def go():
        _fresh_lock(bot)
        first_id = await bot.post_trivia_question(channel)
        assert first_id == 1
        _, kw = channel.sent[0]
        embed, view = kw["embed"], kw["view"]
        assert "Daily XRP Trivia #1" in embed.title
        assert [b.custom_id for b in view.children] == [f"genius_trivia:answer:{i}" for i in range(4)]
        assert len(embed) <= 6000

        post = bot.trivia_store.get_post(1)
        right = post["answer_index"]
        message_id = post["message_id"]

        win = FakeInteraction(user_id=11, message_id=message_id)
        await bot.handle_trivia_answer(win, right)
        text, kw = win.response.sent[0]
        assert kw["ephemeral"] and "Correct" in text and "+15" in text

        lose = FakeInteraction(user_id=12, message_id=message_id)
        await bot.handle_trivia_answer(lose, (right + 1) % 4)
        assert "Not this time" in lose.response.sent[0][0]

        repeat = FakeInteraction(user_id=11, message_id=message_id)
        await bot.handle_trivia_answer(repeat, 0)
        assert "already answered" in repeat.response.sent[0][0]

        # Next day: the old post is revealed and closed, the new post names the answer.
        second_id = await bot.post_trivia_question(channel)
        assert second_id == 2
        old_message = channel.messages[message_id]
        reveal = old_message.edits[-1]
        assert "closed" in reveal["embed"].title
        assert all(b.disabled for b in reveal["view"].children)
        new_embed = channel.sent[1][1]["embed"]
        assert any(f.name == "Last question" and "1 of 2 got it right" in f.value for f in new_embed.fields)

        late = FakeInteraction(user_id=13, message_id=message_id)
        await bot.handle_trivia_answer(late, right)
        assert "closed" in late.response.sent[0][0]
    run(go())


def test_failed_post_is_not_counted(bot):
    async def go():
        _fresh_lock(bot)
        assert await bot.post_trivia_question(FakeChannel(fail=True)) is None
        assert bot.trivia_store.post_count() == 0
    run(go())


def test_leaderboard_and_stats_commands(bot):
    post_id = bot.trivia_store.create_post("xrp-drops", ["a", "b", "c", "d"], 0, "2026-12-22", 700)
    bot.trivia_store.set_message(post_id, 55, 700)
    bot.trivia_store.record_answer(55, 21, 0)
    bot.trivia_store.record_answer(55, 22, 0)

    async def go():
        board = FakeInteraction(user_id=22)
        await bot.trivia_leaderboard.callback(board)
        embed = board.response.sent[0][1]["embed"]
        assert "<@21>" in embed.description.splitlines()[0] and "15 pts" in embed.description
        assert "#2 of 2" in embed.footer.text

        stats = FakeInteraction(user_id=21)
        await bot.trivia_stats.callback(stats)
        assert "**15**" in stats.response.sent[0][0] and stats.response.sent[0][1]["ephemeral"]
    run(go())


def test_trivia_post_command_is_mod_only(bot, monkeypatch):
    channel = FakeChannel()
    monkeypatch.setattr(bot, "find_trivia_channel", lambda track="xrp": channel)

    async def go():
        _fresh_lock(bot)
        member = FakeInteraction(user_id=5)
        await bot.trivia_post.callback(member)
        assert "Only moderators" in member.response.sent[0][0]
        assert not channel.sent
        mod = FakeInteraction(user_id=6, mod=True)
        await bot.trivia_post.callback(mod)
        assert channel.sent and "Posted XRP Trivia #1" in mod.followup.sent[0][0]
    run(go())


def test_bot_still_never_pings_by_default():
    import bot as bot_module
    mentions = bot_module.bot.allowed_mentions
    assert not mentions.everyone and not mentions.users and not mentions.roles


# --------------------------------------------------------------------------- welcome
class FakeGuild:
    def __init__(self, channels, system_channel=None, gid=None):
        import bot as bot_module
        self.id = gid if gid is not None else bot_module.GUILD_ID
        self.name = "Wayne's World After Dark"
        self.text_channels = channels
        self.system_channel = system_channel

    def get_channel(self, cid):
        return next((c for c in self.text_channels if c.id == cid), None)


def _member(guild, mid=4242, pending=False, is_bot=False):
    return SimpleNamespace(id=mid, mention=f"<@{mid}>", guild=guild, pending=pending, bot=is_bot)


@pytest.fixture
def welcome_bot(monkeypatch):
    import bot as bot_module
    monkeypatch.setattr(bot_module, "WELCOME_ENABLED", True)
    monkeypatch.setattr(bot_module, "WELCOME_CHANNEL_ID", 0)
    monkeypatch.setattr(bot_module, "WELCOME_CHANNEL_NAME", "welcome")
    monkeypatch.setattr(bot_module, "recently_welcomed", {})
    return bot_module


def test_welcome_tags_only_the_new_member(welcome_bot):
    welcome_channel = FakeChannel(1, "welcome")
    guild = FakeGuild([welcome_channel, FakeChannel(2, "rules"), FakeChannel(3, "xrp-market-report")])

    async def go():
        member = _member(guild)
        await welcome_bot.on_member_join(member)
        text, kw = welcome_channel.sent[0]
        assert "<@4242>" in text and "<#2>" in text and "Server Shop" in text
        mentions = kw["allowed_mentions"]
        assert not mentions.everyone and not mentions.roles and [u.id for u in mentions.users] == [4242]
        await welcome_bot.on_member_join(member)  # rejoin spam: no second welcome
        assert len(welcome_channel.sent) == 1
    run(go())


def test_welcome_waits_for_rules_acceptance(welcome_bot):
    channel = FakeChannel(1, "welcome")
    guild = FakeGuild([channel])

    async def go():
        before = _member(guild, pending=True)
        await welcome_bot.on_member_join(before)
        assert not channel.sent
        after = _member(guild, pending=False)
        await welcome_bot.on_member_update(before, after)
        assert len(channel.sent) == 1
        await welcome_bot.on_member_update(after, after)  # other profile changes don't re-welcome
        assert len(channel.sent) == 1
    run(go())


def test_welcome_off_bots_other_guilds_and_fallback_channel(welcome_bot, monkeypatch):
    system = FakeChannel(9, "general")
    guild = FakeGuild([system], system_channel=system)

    async def go():
        await welcome_bot.on_member_join(_member(guild, mid=1, is_bot=True))
        assert not system.sent
        await welcome_bot.on_member_join(_member(FakeGuild([system], gid=123456), mid=2))
        assert not system.sent
        await welcome_bot.on_member_join(_member(guild, mid=3))  # no #welcome: Discord's system channel
        assert len(system.sent) == 1
        monkeypatch.setattr(welcome_bot, "WELCOME_ENABLED", False)
        await welcome_bot.on_member_join(_member(guild, mid=4))
        assert len(system.sent) == 1
    run(go())


def test_startup_loads_trivia_and_badges(tmp_path, monkeypatch):
    """main() must open trivia and badges before connecting (regression: they were only loaded by /genius-test)."""
    import bot as bot_module
    monkeypatch.setattr(bot_module, "trivia_store", None)
    monkeypatch.setattr(bot_module, "trivia_questions", [])
    monkeypatch.setattr(bot_module, "badge_store", None)
    monkeypatch.setattr(bot_module, "TRIVIA_ENABLED", True)
    monkeypatch.setattr(bot_module, "BADGES_ENABLED", True)
    monkeypatch.setattr(bot_module, "TRIVIA_DB_FILE", tmp_path / "trivia.db")
    monkeypatch.setattr(bot_module, "BADGES_DB_FILE", tmp_path / "badges.db")
    monkeypatch.setattr(bot_module, "TOKEN", "test-token-not-used")
    monkeypatch.setattr(bot_module, "GUILD_ID", 1)
    monkeypatch.setattr(bot_module, "build_semantic_index", lambda: None)
    ran = []
    monkeypatch.setattr(bot_module.bot, "run", lambda token: ran.append(token))
    try:
        bot_module.main()
        assert ran == ["test-token-not-used"]
        assert bot_module.trivia_ready() and len(bot_module.trivia_questions) >= 60
        assert bot_module.badge_store is not None
    finally:
        if bot_module.trivia_store is not None:
            bot_module.trivia_store.close()
        if bot_module.badge_store is not None:
            bot_module.badge_store.close()


def test_every_new_command_is_registered():
    import bot as bot_module
    names = {c.name for c in bot_module.bot.tree.get_commands()}
    assert {"trivia-leaderboard", "trivia-stats", "trivia-post", "badges", "badge-give", "badge-take"} <= names
    assert len(names) == 16


def test_trivia_reset_clears_an_answer_so_it_can_be_redone(bot, monkeypatch):
    channel = FakeChannel()
    monkeypatch.setattr(bot.bot, "get_channel", lambda cid: channel if cid == channel.id else None)

    async def go():
        _fresh_lock(bot)
        await bot.post_trivia_question(channel)
        post = bot.trivia_store.get_post(1)
        right = post["answer_index"]
        await bot.handle_trivia_answer(FakeInteraction(user_id=6, message_id=post["message_id"]), (right + 1) % 4)

        member = FakeInteraction(user_id=7)
        await bot.trivia_reset.callback(member)
        assert "Only moderators" in member.response.sent[0][0]

        mod = FakeInteraction(user_id=6, mod=True)  # a mod resetting their own answer
        await bot.trivia_reset.callback(mod)
        text = mod.response.sent[0][0]
        assert "Cleared your answer" in text and mod.response.sent[0][1]["ephemeral"]

        again = FakeInteraction(user_id=6, message_id=post["message_id"])
        await bot.handle_trivia_answer(again, right)
        assert "Correct" in again.response.sent[0][0]
        assert bot.trivia_store.user_stats(6)["points"] == 15  # first right answer after the reset

        other = SimpleNamespace(id=6, mention="<@6>")
        mod2 = FakeInteraction(user_id=1, mod=True)
        await bot.trivia_reset.callback(mod2, other)
        assert "took back 15 points" in mod2.response.sent[0][0] and "<@6>" in mod2.response.sent[0][0]
        mod3 = FakeInteraction(user_id=1, mod=True)
        await bot.trivia_reset.callback(mod3, other)
        assert "Nothing to clear" in mod3.response.sent[0][0]
        mod4 = FakeInteraction(user_id=1, mod=True)
        await bot.trivia_reset.callback(mod4, other, SimpleNamespace(value="general"))
        assert "no open General Trivia question" in mod4.response.sent[0][0]
    run(go())
