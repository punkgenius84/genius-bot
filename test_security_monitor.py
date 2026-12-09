"""Security monitor: detection quality, redaction, and bot wiring."""
import json
from pathlib import Path

import pytest

import security_monitor as sm

ROOT = Path(__file__).parent
BOT_SOURCE = (ROOT / "bot.py").read_text(encoding="utf-8")

# A valid-format 12-word phrase made of wordlist words (not a real funded wallet).
TWELVE = "abandon ability able about above absent absorb abstract absurd abuse access accident"


def cats(text):
    return sm.scan_message(text).categories


def test_wordlist_is_the_official_bip39_english_list():
    assert len(sm.BIP39_WORDS) == 2048
    assert {"abandon", "zoo", "ability"} <= sm.BIP39_WORDS


@pytest.mark.parametrize("text", [
    TWELVE,
    "my seed: " + TWELVE + " lol",
    "1. abandon 2. ability 3. able 4. about 5. above 6. absent 7. absorb 8. abstract 9. absurd 10. abuse 11. access 12. accident",
    " ".join([TWELVE, TWELVE]),
])
def test_recovery_phrases_are_detected(text):
    result = sm.scan_message(text)
    assert result.has_secret and "recovery_phrase" in result.categories


@pytest.mark.parametrize("text,category", [
    ("secret sn3nxiW7v8KXzPzAqzyHXbSSKNuN9", "xrpl_family_seed"),
    ("123456 234567 345678 456789 567890 678901 789012 890123", "xaman_secret_numbers"),
    ("private key: 0x4c0883a69102937d6231471b5dbb6204fe5129617082792ae468d01a3f362318", "raw_private_key"),
])
def test_other_secret_formats_are_detected(text, category):
    assert category in cats(text)


@pytest.mark.parametrize("text", [
    "what's the XRPL reserve right now? my wallet shows 10 XRP locked",
    "tx 3F5A6C0B5E2C4D1A9F8E7D6C5B4A39281706F5E4D3C2B1A09F8E7D6C5B4A3928 confirmed on ledger",
    "The account was able to absorb the impact and the abstract idea about access was absurd",
    "send XRP to rPT1Sjq2YGrBMTttX4GZHjKu9dyfzbpAYe with tag 12345",
    "never share your seed phrase with anyone, not even support",
    "Do not send your private key to anyone who DMs you",
    "I keep my seed phrase on a metal plate in a safe",
])
def test_normal_conversation_is_not_flagged(text):
    assert cats(text) == []


@pytest.mark.parametrize("text,category", [
    ("I'm buying old wallets, paying $50 each, DM me", "wallet_or_account_trade"),
    ("WTB aged accounts $20", "wallet_or_account_trade"),
    ("selling verified coinbase accounts, kyc'd, cheap", "wallet_or_account_trade"),
    ("send me your seed phrase so I can verify the airdrop", "seed_or_key_request"),
    ("please share your private key with our support team", "seed_or_key_request"),
    ("can I rent your coinbase account for a week", "shared_access"),
    ("add me as a signer on your wallet", "shared_access"),
    ("we farm airdrops with 200 wallets using an anti-detect browser", "sybil_recruitment"),
    ("anyone got aged wallets?", "aged_account_mention"),
])
def test_solicitations_are_flagged(text, category):
    result = sm.scan_message(text)
    assert category in result.categories
    assert not result.has_secret


def test_questions_get_lower_priority_than_offers():
    question = sm.scan_message("is it safe to buy aged wallets?")
    offer = sm.scan_message("buying aged wallets $40 each")
    assert question.top_severity == "medium" and question.findings[0].detail == "question"
    assert offer.top_severity == "high"


def test_redaction_never_leaks_secrets():
    for text in (TWELVE, "secret sn3nxiW7v8KXzPzAqzyHXbSSKNuN9 ok",
                 "pk 0x4c0883a69102937d6231471b5dbb6204fe5129617082792ae468d01a3f362318"):
        red = sm.redact(text)
        assert "sn3nxiW7" not in red and "4c0883a6" not in red and "absorb abstract" not in red


def test_bot_runs_monitor_first_and_protects_secrets():
    on_message = BOT_SOURCE[BOT_SOURCE.index("async def on_message(message: discord.Message):"):]
    head = on_message[:400]
    assert "run_security_monitor(message)" in head  # before auto-reply logic
    assert "async def on_message_edit" in BOT_SOURCE
    monitor = BOT_SOURCE[BOT_SOURCE.index("async def run_security_monitor"):BOT_SOURCE.index("async def on_message_edit")]
    assert "await message.delete()" in monitor
    assert "[withheld — possible secret]" in monitor  # moderators never see the secret
    assert "AllowedMentions.none()" in monitor
    assert "intents.message_content = AUTO_REPLY_ENABLED or SECURITY_MONITOR_ENABLED" in BOT_SOURCE
    for name in ("SECURITY_MONITOR_ENABLED", "SECURITY_ALERT_CHANNEL_ID", "SECURITY_DELETE_SECRETS",
                 "SECURITY_PUBLIC_WARNINGS", "SECURITY_WARNING_COOLDOWN_SECONDS"):
        assert name in (ROOT / ".env.example").read_text(encoding="utf-8"), name


def test_security_event_log_is_gitignored():
    assert "security_events.jsonl" in (ROOT / ".gitignore").read_text(encoding="utf-8")


def test_aged_wallet_topic_exists_and_is_findable():
    db = json.loads((ROOT / "genius_data.json").read_text(encoding="utf-8"))
    entry = db["aged-wallet-acquisition-sybil"]
    assert entry["field_guide_status"] == "field_guide_quality"
    assert entry["category"].startswith("Crypto Security")
    text = entry["answer"].lower()
    for concept in ("sybil", "setregularkey", "money-mule", "never", "seed"):
        assert concept in text, concept


@pytest.mark.parametrize("text", [
    "whats your passphrase", "what's your passphrase?", "what is your seed phrase", "whats ur 25th word",
    "I need your recovery phrase", "can I get your private key", "what's your wallet pin", "send me your 2fa code",
])
def test_direct_asks_for_secrets_are_high_priority_even_as_questions(text):
    result = sm.scan_message(text)
    assert "seed_or_key_request" in result.categories and result.top_severity == "high"


@pytest.mark.parametrize("text", [
    "what's a passphrase?", "how do I set a passphrase on my ledger", "what's your favorite wallet?",
    "what's your backup strategy", "what's your recovery plan", "I need your help with my wallet",
])
def test_ordinary_passphrase_and_backup_talk_is_not_flagged(text):
    assert sm.scan_message(text).categories == []


def test_solicitation_dm_is_category_specific_and_never_echoes_message():
    import security_monitor as s
    dm = s.solicitation_dm(["seed_or_key_request"], "G", True)
    assert "removed" in dm and "seed phrase" in dm and len(dm) < 2000
    assert "left up" in s.solicitation_dm(["wallet_or_account_trade"], "G", False)
    assert set(s.SOLICITATION_DMS) == {c for c in s.CATEGORY_LABELS if c in {
        "seed_or_key_request", "wallet_or_account_trade", "aged_account_mention", "shared_access", "sybil_recruitment"}}
    src = open("bot.py", encoding="utf-8").read()
    assert "SECURITY_DELETE_SOLICITATIONS" in src and "solicitation_dm(" in src
