"""Badge roles: Genius Bot gives each badge a matching Discord role (fake Discord guild, no network)."""
import asyncio
import os
from types import SimpleNamespace

import pytest

os.environ.setdefault("DISCORD_BOT_TOKEN", "test-token-not-used")

import discord  # noqa: E402

import badges  # noqa: E402


def run(coro):
    return asyncio.run(coro)


class FakeRole:
    def __init__(self, rid, name, position, managed=False):
        self.id = rid
        self.name = name
        self.position = position
        self.managed = managed


class FakeMember:
    def __init__(self, uid, guild):
        self.id = uid
        self.bot = False
        self.roles = []
        self.guild = guild
        self.mention = f"<@{uid}>"

    async def add_roles(self, *roles, reason=None):
        if self.guild.fail_add:
            raise discord.Forbidden(SimpleNamespace(status=403, reason="test"), "missing perms")
        self.roles.extend(roles)

    async def remove_roles(self, *roles, reason=None):
        self.roles = [r for r in self.roles if r not in roles]


class FakeGuild:
    def __init__(self, *, manage_roles=True, bot_position=10, existing=(), can_create=True):
        self.id = 99
        self.roles = list(existing)
        self.members = {}
        self.created = []
        self.can_create = can_create
        self.fail_add = False
        self.me = SimpleNamespace(top_role=SimpleNamespace(position=bot_position),
                                  guild_permissions=SimpleNamespace(manage_roles=manage_roles, administrator=False))

    def get_member(self, uid):
        return self.members.get(uid)

    async def fetch_member(self, uid):
        raise discord.NotFound(SimpleNamespace(status=404, reason="gone"), "unknown member")

    def get_role(self, rid):
        return next((r for r in self.roles if r.id == rid), None)

    async def create_role(self, *, name, colour, hoist, mentionable, reason):
        if not self.can_create:
            raise discord.Forbidden(SimpleNamespace(status=403, reason="test"), "no")
        role = FakeRole(500 + len(self.created), name, 1)
        self.created.append((name, colour.value, hoist))
        self.roles.append(role)
        return role

    def add(self, uid):
        self.members[uid] = FakeMember(uid, self)
        return self.members[uid]


@pytest.fixture
def gbot(tmp_path, monkeypatch):
    import bot as bot_module
    store = badges.BadgeStore(tmp_path / "badges.db")
    monkeypatch.setattr(bot_module, "badge_store", store)
    monkeypatch.setattr(bot_module, "BADGE_ROLES_ENABLED", True)
    monkeypatch.setattr(bot_module, "BADGE_ROLES_CREATE", True)
    monkeypatch.setattr(bot_module, "_badge_role_warnings", set())
    monkeypatch.setattr(bot_module, "_badge_role_cache", {})
    monkeypatch.setattr(bot_module, "_badge_role_lock", None)
    yield bot_module
    store.close()


def test_creates_colored_role_once_and_gives_it(gbot):
    guild = FakeGuild()
    member = guild.add(7)
    other = guild.add(8)

    async def go():
        assert await gbot.grant_badge_roles(7, ["trivia-champion"], guild=guild) == ["Trivia Champion"]
        assert await gbot.grant_badge_roles(8, ["trivia-champion"], guild=guild) == ["Trivia Champion"]
        assert await gbot.grant_badge_roles(7, ["trivia-champion"], guild=guild) == []  # already has it
    run(go())
    assert guild.created == [("Trivia Champion", badges.ROLE_COLORS["trivia-champion"], False)]
    assert [r.name for r in member.roles] == ["Trivia Champion"] and [r.name for r in other.roles] == ["Trivia Champion"]


def test_uses_existing_role_by_name_and_env_override(gbot, monkeypatch):
    mine = FakeRole(1, "scam hunter", 3)
    guild = FakeGuild(existing=[mine])
    member = guild.add(7)
    monkeypatch.setenv("BADGE_ROLE_XRP_ROOKIE", "🌱 Rookie")
    run(gbot.grant_badge_roles(7, ["scam-hunter", "xrp-rookie"], guild=guild))
    assert [r.name for r in member.roles] == ["scam hunter", "🌱 Rookie"]
    assert [c[0] for c in guild.created] == ["🌱 Rookie"]


def test_missing_permission_or_role_order_warns_and_skips(gbot, capsys):
    guild = FakeGuild(manage_roles=False)
    guild.add(7)
    assert run(gbot.grant_badge_roles(7, ["xrp-rookie"], guild=guild)) == []
    assert run(gbot.grant_badge_roles(7, ["xrp-rookie"], guild=guild)) == []
    out = capsys.readouterr().out
    assert out.count("[BADGES] Roles:") == 1  # warned once, not every time

    high = FakeRole(2, "XRP Rookie", 20)  # above Genius Bot's role
    guild = FakeGuild(existing=[high])
    member = guild.add(7)
    assert run(gbot.grant_badge_roles(7, ["xrp-rookie"], guild=guild)) == []
    assert member.roles == [] and "drag Genius Bot's role above" in capsys.readouterr().out

    guild = FakeGuild(can_create=False)
    guild.add(7)
    assert run(gbot.grant_badge_roles(7, ["market-watcher"], guild=guild)) == []
    assert "couldn't create" in capsys.readouterr().out

    guild = FakeGuild()
    guild.add(7)
    guild.fail_add = True
    assert run(gbot.grant_badge_roles(7, ["market-watcher"], guild=guild)) == []


def test_member_who_left_and_roles_off(gbot, monkeypatch):
    guild = FakeGuild()
    assert run(gbot.grant_badge_roles(404, ["xrp-rookie"], guild=guild)) == []
    monkeypatch.setattr(gbot, "BADGE_ROLES_ENABLED", False)
    guild.add(7)
    assert run(gbot.grant_badge_roles(7, ["xrp-rookie"], guild=guild)) == [] and guild.created == []


def test_backfill_gives_roles_for_badges_already_earned(gbot, monkeypatch):
    guild = FakeGuild()
    a, b = guild.add(1), guild.add(2)
    gbot.badge_store.award(1, "xrp-rookie")
    gbot.badge_store.award(1, "crypto-researcher")
    gbot.badge_store.award(2, "scam-hunter")
    gbot.badge_store.award(3, "xrp-rookie")  # left the server
    assert run(gbot.backfill_badge_roles(guild=guild)) == 3
    assert sorted(r.name for r in a.roles) == ["Crypto Researcher", "XRP Rookie"]
    assert [r.name for r in b.roles] == ["Scam Hunter"]
    assert run(gbot.backfill_badge_roles(guild=guild)) == 0  # nothing new the second time


def test_badge_give_and_take_change_the_role(gbot, monkeypatch):
    guild = FakeGuild()
    target_member = guild.add(51)
    monkeypatch.setattr(gbot.bot, "get_guild", lambda gid: guild)
    target = SimpleNamespace(id=51, mention="<@51>", bot=False)
    choice = SimpleNamespace(value="scam-hunter", name="Scam Hunter")

    def mod():
        sent = []

        async def send_message(content=None, **kw):
            sent.append(content)
        return SimpleNamespace(response=SimpleNamespace(send_message=send_message),
                               user=SimpleNamespace(id=1, guild_permissions=SimpleNamespace(manage_guild=True), roles=[])), sent

    inter, sent = mod()
    run(gbot.badge_give.callback(inter, target, choice))
    assert [r.name for r in target_member.roles] == ["Scam Hunter"]
    inter, sent = mod()
    run(gbot.badge_take.callback(inter, target, choice))
    assert target_member.roles == [] and "Took" in sent[0]


def test_earning_a_badge_queues_the_role(gbot, monkeypatch):
    guild = FakeGuild()
    member = guild.add(61)
    monkeypatch.setattr(gbot.bot, "get_guild", lambda gid: guild)
    monkeypatch.setattr(gbot, "trivia_store", None)

    async def go():
        gbot.note_research(61)  # first lookup: XRP Rookie
        await asyncio.sleep(0)
        for _ in range(5):
            if member.roles:
                break
            await asyncio.sleep(0.01)
    run(go())
    assert [r.name for r in member.roles] == ["XRP Rookie"]


def test_role_names_and_colors_cover_every_badge():
    assert set(badges.ROLE_COLORS) == set(badges.ALL_BY_ID)
