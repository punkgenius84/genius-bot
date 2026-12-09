"""Discord interaction-flow tests with fake Discord objects.

These drive the real button/select callbacks and the security monitor exactly as Discord would call them,
recording every send/edit/delete. No network or token is used. They cover what unit tests of the embed
builders cannot: that images actually travel with the message that references them, that every button
works for every topic, and that the security monitor deletes, DMs and alerts as configured.
"""
import asyncio
import os
from types import SimpleNamespace

import pytest

os.environ.setdefault("DISCORD_BOT_TOKEN", "test-token-not-used")

import discord  # noqa: E402


# --------------------------------------------------------------------------- fakes
class Recorder:
    def __init__(self):
        self.calls = []

    def add(self, kind, **kwargs):
        self.calls.append((kind, kwargs))


class FakeResponse:
    def __init__(self, rec):
        self.rec = rec
        self._done = False

    def is_done(self):
        return self._done

    async def send_message(self, content=None, **kw):
        self._done = True
        self.rec.add("send_message", content=content, **kw)

    async def edit_message(self, **kw):
        self._done = True
        self.rec.add("edit_message", **kw)

    async def defer(self, **kw):
        self._done = True
        self.rec.add("defer", **kw)


class FakeFollowup:
    def __init__(self, rec):
        self.rec = rec

    async def send(self, content=None, **kw):
        self.rec.add("followup", content=content, **kw)
        return FakeSentMessage(self.rec)


class FakeSentMessage:
    def __init__(self, rec):
        self.rec = rec

    async def edit(self, **kw):
        self.rec.add("message_edit", **kw)


class FakeInteraction:
    def __init__(self):
        self.rec = Recorder()
        self.response = FakeResponse(self.rec)
        self.followup = FakeFollowup(self.rec)
        self.user = SimpleNamespace(id=1, name="tester", guild_permissions=SimpleNamespace(manage_guild=False), roles=[])
        self.type = discord.InteractionType.component

    async def original_response(self):
        return FakeSentMessage(self.rec)


def _http_error(cls, status):
    return cls(SimpleNamespace(status=status, reason="test"), "test")


class FakeMember:
    def __init__(self, *, name="member", mod=False, dms_open=True):
        self.id = 4242 if not mod else 1
        self.bot = False
        self.name = name
        self.mention = f"<@{self.id}>"
        self.guild_permissions = SimpleNamespace(manage_guild=mod)
        self.roles = []
        self.dms_open = dms_open
        self.dms = []

    def __str__(self):
        return self.name

    async def send(self, content=None, **kw):
        if not self.dms_open:
            raise _http_error(discord.Forbidden, 403)
        self.dms.append(content)


class FakeChannel:
    def __init__(self, cid, name):
        self.id = cid
        self.name = name
        self.mention = f"<#{cid}>"
        self.sent = []

    async def send(self, content=None, **kw):
        self.sent.append((content, kw))


class FakeMessage:
    def __init__(self, content, author, channel, *, can_delete=True):
        self.content = content
        self.author = author
        self.channel = channel
        self.guild = SimpleNamespace(id=99, name="Test Guild")
        self.id = 555
        self.jump_url = "https://discord.com/channels/99/1/555"
        self.can_delete = can_delete
        self.deleted = False
        self.replies = []

    async def delete(self):
        if not self.can_delete:
            raise _http_error(discord.Forbidden, 403)
        self.deleted = True

    async def reply(self, content=None, **kw):
        self.replies.append(content)


def run(coro):
    return asyncio.run(coro)


@pytest.fixture(scope="module")
def bot():
    import bot as bot_module
    bot_module.load_genius_data()
    bot_module.load_academy_guides()
    return bot_module


def _embeds_and_files(kwargs):
    embeds = [kwargs["embed"]] if kwargs.get("embed") is not None else list(kwargs.get("embeds") or [])
    files = list(kwargs.get("files") or kwargs.get("attachments") or [])
    if kwargs.get("file") is not None:
        files.append(kwargs["file"])
    return embeds, files


def _assert_images_travel_with_message(calls, context):
    """Every attachment:// image must be uploaded in the same call; every uploaded image must be shown."""
    for kind, kwargs in calls:
        embeds, files = _embeds_and_files(kwargs)
        names = {getattr(f, "filename", None) for f in files}
        for embed in embeds:
            url = embed.image.url if embed.image else None
            if url and url.startswith("attachment://"):
                assert url[len("attachment://"):] in names, (context, kind, url, names)
            assert len(embed) <= 6000, (context, kind, len(embed))
        if "attachments" in kwargs or "files" in kwargs:
            shown = {e.image.url[len("attachment://"):] for e in embeds if e.image and e.image.url and e.image.url.startswith("attachment://")}
            image_files = {n for n in names if n and n.lower().endswith((".png", ".jpg", ".jpeg", ".webp", ".gif"))}
            assert image_files <= shown, (context, kind, "image uploaded but not shown", image_files - shown)


def _buttons(view):
    return [child for child in view.children if isinstance(child, discord.ui.Button) and not child.disabled]


# --------------------------------------------------------------------------- topic flows
def test_every_topic_card_and_academy_button_works_for_every_topic(bot):
    async def go():
        for key in bot.genius_db:
            for view in (bot.TopicCardView(key), bot.AcademyActionView(key)):
                for button in _buttons(view):
                    interaction = FakeInteraction()
                    await button.callback(interaction)
                    assert interaction.rec.calls, (key, button.label)
                    _assert_images_travel_with_message(interaction.rec.calls, (key, type(view).__name__, button.label))
    run(go())


def test_paging_through_learn_and_tutorial_keeps_images_consistent(bot):
    async def page_through(view_cls, key, label_words):
        view = view_cls(key, 0)
        for _ in range(60):
            nxt = [b for b in _buttons(view) if any(w in (b.label or "").lower() for w in label_words)]
            if not nxt:
                return
            interaction = FakeInteraction()
            await nxt[0].callback(interaction)
            _assert_images_travel_with_message(interaction.rec.calls, (key, view_cls.__name__, view.page))

    async def go():
        keys = [k for k, e in bot.genius_db.items() if e.get("images")] + ["vpn", "diy-llc-formation"]
        for key in keys:
            if key not in bot.genius_db:
                continue
            await page_through(bot.AcademyLearnPaginationView, key, ("next",))
            await page_through(bot.AcademyTutorialView, key, ("next",))
    run(go())


def test_long_answers_only_show_the_image_on_the_message_that_uploads_it(bot):
    for key, entry in bot.genius_db.items():
        if not entry.get("images"):
            continue
        pages = bot.build_embed_pages(key, entry, "exact")
        for index, embed in enumerate(pages):
            if index > 0:
                assert not (embed.image and embed.image.url), (key, index)


def test_local_image_assets_exist_and_fit_discord_upload_limit(bot):
    for key, entry in bot.genius_db.items():
        for image in entry.get("images") or []:
            if image.get("attachment"):
                path = bot.BASE_DIR / image["attachment"]
                assert path.is_file(), (key, image["attachment"])
                assert path.stat().st_size < 8 * 1024 * 1024, (key, path.stat().st_size)  # under the 8-10 MB tiers
            else:
                assert image["url"].startswith("https://"), key


# --------------------------------------------------------------------------- security monitor
@pytest.fixture()
def monitor(bot, monkeypatch, tmp_path):
    alerts = FakeChannel(777, "mod-alerts")
    monkeypatch.setattr(bot, "SECURITY_MONITOR_ENABLED", True)
    monkeypatch.setattr(bot, "SECURITY_ALERT_CHANNEL_ID", 777)
    monkeypatch.setattr(bot, "SECURITY_DELETE_SECRETS", True)
    monkeypatch.setattr(bot, "SECURITY_DELETE_SOLICITATIONS", True)
    monkeypatch.setattr(bot, "SECURITY_DM_AUTHORS", True)
    monkeypatch.setattr(bot, "SECURITY_PUBLIC_WARNINGS", True)
    monkeypatch.setattr(bot, "SECURITY_EXEMPT_MODERATORS", True)
    monkeypatch.setattr(bot, "SECURITY_EVENT_LOG", str(tmp_path / "events.jsonl"))
    monkeypatch.setattr(bot.bot, "get_channel", lambda cid: alerts if cid == 777 else None)
    bot.last_security_warning.clear()
    return SimpleNamespace(bot=bot, alerts=alerts, log=tmp_path / "events.jsonl")


def _post(m, text, **member_kw):
    author = FakeMember(**member_kw)
    channel = FakeChannel(1, "waynes-world")
    message = FakeMessage(text, author, channel)
    removed = run(m.bot.run_security_monitor(message))
    return SimpleNamespace(author=author, channel=channel, message=message, removed=removed)


SEED = "abandon ability able about above absent absorb abstract absurd abuse access accident"


def test_posted_seed_phrase_is_deleted_author_dmd_and_mods_alerted_without_the_secret(monitor):
    r = _post(monitor, SEED)
    assert r.removed and r.message.deleted
    assert r.author.dms and "removed" in r.author.dms[0].lower()
    assert len(monitor.alerts.sent) == 1
    embed = monitor.alerts.sent[0][1]["embed"]
    text = str(embed.to_dict())
    assert "abandon ability" not in text and "withheld" in text
    assert "abandon" not in monitor.log.read_text()


def test_seed_request_is_deleted_author_gets_specific_dm_and_mods_alerted(monitor):
    r = _post(monitor, "whats your passphrase")
    assert r.removed and r.message.deleted
    assert "seed phrase" in r.author.dms[0] and "removed" in r.author.dms[0]
    assert monitor.alerts.sent and "HIGH" in monitor.alerts.sent[0][1]["embed"].title
    assert any("removed by Genius Bot" in (c or "") for c, _ in r.channel.sent)


def test_wallet_sale_offer_is_deleted_with_wallet_specific_dm(monitor):
    r = _post(monitor, "anyone buying aged wallets? paying cash")
    assert r.message.deleted
    assert "buying or selling wallets" in r.author.dms[0]


def test_question_is_not_deleted_but_author_dmd_and_mods_alerted(monitor):
    r = _post(monitor, "is it safe to sell my old wallet?")
    assert not r.message.deleted and not r.removed
    assert r.author.dms and "left up" in r.author.dms[0]
    assert r.message.replies  # public safety note as a reply
    footer = monitor.alerts.sent[0][1]["embed"].footer.text
    assert "question" in footer.lower()


def test_safety_advice_is_not_flagged(monitor):
    r = _post(monitor, "never share your seed phrase with anyone")
    assert not r.message.deleted and not r.author.dms and not monitor.alerts.sent


def test_moderator_warning_post_is_exempt_but_moderator_secret_is_still_removed(monitor):
    r = _post(monitor, "whats your passphrase", mod=True)
    assert not r.message.deleted and not monitor.alerts.sent
    r = _post(monitor, SEED, mod=True)
    assert r.message.deleted and monitor.alerts.sent


def test_missing_manage_messages_and_closed_dms_are_reported_to_mods(monitor):
    author = FakeMember(dms_open=False)
    channel = FakeChannel(1, "waynes-world")
    message = FakeMessage("whats your passphrase", author, channel, can_delete=False)
    run(monitor.bot.run_security_monitor(message))
    actions = str(monitor.alerts.sent[0][1]["embed"].to_dict())
    assert "could NOT delete" in actions and "DM to author failed" in actions


def test_public_note_respects_cooldown_but_every_offense_is_deleted_and_alerted(monitor):
    first = _post(monitor, "whats your passphrase")
    second = _post(monitor, "whats your passphrase")
    assert first.message.deleted and second.message.deleted
    assert len(monitor.alerts.sent) == 2
    assert any("removed by Genius Bot" in (c or "") for c, _ in first.channel.sent)
    assert not any("removed by Genius Bot" in (c or "") for c, _ in second.channel.sent)


def test_alert_never_pings_anyone(monitor):
    _post(monitor, "whats your passphrase")
    allowed = monitor.alerts.sent[0][1]["allowed_mentions"]
    assert allowed.everyone is False and allowed.users is False and allowed.roles is False


def test_edited_message_is_rescanned(monitor):
    author = FakeMember()
    channel = FakeChannel(1, "waynes-world")
    before = FakeMessage("hello", author, channel)
    after = FakeMessage(SEED, author, channel)
    run(monitor.bot.on_message_edit(before, after))
    assert after.deleted


def test_generated_docs_and_manifest_match_the_live_data():
    import subprocess, sys
    result = subprocess.run([sys.executable, "build_docs.py", "--check"], capture_output=True, text=True,
                            cwd=os.path.dirname(os.path.abspath(__file__)))
    assert result.returncode == 0, result.stdout + result.stderr
