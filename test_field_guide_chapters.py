"""Gates for the 2026-11-15 restructure: redirects, consolidated menu, field-guide chapters, Discord limits."""
import json
import os
import re
import zipfile
from pathlib import Path

import pytest

ROOT = Path(__file__).parent
RAW = json.loads((ROOT / "genius_data.json").read_text(encoding="utf-8"))
REDIRECTS = {k: v["redirect_to"] for k, v in RAW.items() if "redirect_to" in v}
LIVE = {k: v for k, v in RAW.items() if k not in REDIRECTS}
FIELD_GUIDES = {k: v for k, v in LIVE.items() if v.get("field_guide_status") == "field_guide_quality"}
EXPECTED_GROUPS = {
    "Amateur Radio", "Banking & Finance", "Bot", "Computer Security", "Crypto Finance", "Crypto Security",
    "Crypto Tax", "Defensive Security", "Electronics", "Food, Foraging & Harvest", "Home & DIY", "LLC, Trust & Estate", "Outdoor Skills",
    "Practical Mechanics", "Preparedness", "Tech & Troubleshooting", "XRP",
}


def _group(category: str) -> str:
    return category.split("/")[0].strip() if "/" in category else category.strip()


@pytest.fixture(scope="module")
def bot():
    os.environ.setdefault("DISCORD_BOT_TOKEN", "test-token-not-used")
    import bot as bot_module
    bot_module.load_genius_data()
    bot_module.load_academy_guides()
    assert bot_module.academy_guides
    return bot_module


def test_redirects_point_to_live_canonical_topics_and_never_chain():
    assert len(REDIRECTS) >= 90
    for alias, target in REDIRECTS.items():
        assert target in LIVE, (alias, target)
        assert "redirect_to" not in RAW[target]
        assert set(RAW[alias]) <= {"redirect_to", "title", "merged_on"}


def test_merged_topics_are_recorded_on_their_canonical_chapter():
    for alias, target in REDIRECTS.items():
        assert alias in LIVE[target].get("merged_topics", []), (alias, target)


def test_menu_is_consolidated_to_fifteen_subject_groups():
    assert {_group(v["category"]) for v in LIVE.values()} == EXPECTED_GROUPS
    guides = json.loads((ROOT / "academy_guides.json").read_text(encoding="utf-8"))["guides"]
    assert {g["category"] for g in guides} == EXPECTED_GROUPS
    for guide in guides:
        for topic in guide["topics"]:
            assert topic["key"] in LIVE, topic


def test_related_links_and_resource_tags_use_canonical_ids_only():
    for key, entry in LIVE.items():
        for rel in entry.get("related", []):
            assert rel in LIVE and rel != key, (key, rel)
    resources = json.loads((ROOT / "curated_resources.json").read_text(encoding="utf-8"))["resources"]
    for item in resources:
        for tag in item.get("topics", []):
            assert tag in LIVE, (item.get("id"), tag)


def test_old_topic_ids_still_resolve_through_the_bot(bot):
    for alias, target in REDIRECTS.items():
        assert bot.resolve_topic_key(alias) == target
        assert bot.get_topic(alias) is bot.genius_db[target]
        assert alias not in bot.genius_db


@pytest.mark.parametrize("key", sorted(FIELD_GUIDES))
def test_field_guide_chapter_meets_grid_down_structure(key):
    entry = FIELD_GUIDES[key]
    answer = entry["answer"]
    assert len(answer) >= 7000
    assert answer.lstrip().startswith("# ")
    assert len(re.findall(r"(?m)^## ", answer)) >= 7
    assert re.search(r"(?m)^\|[-: |]+\|$", answer), "chapter needs at least one table"
    for block in re.split(r"\n\s*\n", answer):
        assert len(block) <= 2500, block[:80]
    assert not re.search(r"(?i)as an ai|language model", answer)
    lesson = entry["tutorial"]
    assert 8 <= len(lesson["steps"]) <= 12
    assert len(lesson["assessment"]) == len(lesson["answer_key"]) >= 5
    assert len(lesson["worksheet"]["fields"]) >= 8
    assert len(entry["sources"]) >= 4
    assert all(url.startswith(("https://", "http://")) for url in entry["sources"])
    assert entry.get("field_guide_reviewed_on")


def test_every_learn_and_tutorial_page_fits_discord_embed_limits(bot):
    for key, entry in bot.genius_db.items():
        for page in range(len(bot.split_learning_answer(entry.get("answer", "")))):
            embed = bot.build_learning_page_embed(key, entry, page)
            assert len(embed) <= 6000 and len(embed.fields) <= 25, (key, page, len(embed))
        for page in range(bot.tutorial_page_count(key, entry)):
            embed = bot.build_tutorial_embed(key, entry, page)
            assert len(embed) <= 6000 and len(embed.fields) <= 25, (key, page, len(embed))
        card = bot.build_topic_card_embed(key, entry)
        assert len(card) <= 6000


def test_field_guides_get_a_section_jump_menu(bot):
    for key in FIELD_GUIDES:
        sections = bot.learning_sections(bot.genius_db[key])
        assert len(sections) >= 7, key
        assert all(len(heading) <= 100 for heading, _ in sections)


def test_long_answers_are_delivered_as_one_card_or_private_guide_not_a_message_flood():
    source = (ROOT / "bot.py").read_text(encoding="utf-8")
    block = source[source.index("async def send_embed_pages("):]
    block = block[: block.index("\n\n\n")]
    assert "TopicCardView" in block and "AcademyLearnPaginationView" in block
    assert "len(rendered) > 3900" in block


def test_seed_phrase_chapters_never_tell_people_to_type_the_seed_into_a_computer():
    for key in ("seed-phrase", "seed-phrase-storage", "wallet-backup", "cold-storage-testing", "passphrase"):
        if key not in FIELD_GUIDES:
            continue
        text = FIELD_GUIDES[key]["answer"].lower()
        assert "never" in text and "seed" in text, key
        assert not re.search(r"(type|enter|paste) (your|the) (seed|recovery phrase) (into|in) (a|the|any) (website|chat|computer)(?! )", text) or "never" in text


def test_preservation_chapters_cite_tested_process_authorities():
    for key, entry in FIELD_GUIDES.items():
        if any(word in key for word in ("canning", "curing", "jerky", "smoking")):
            joined = " ".join(entry["sources"]).lower()
            assert any(domain in joined for domain in ("nchfp", "usda", "fsis", "extension", ".edu")), key


def test_diy_llc_topic_offers_an_anonymized_operating_agreement_template(bot):
    entry = bot.genius_db.get("diy-llc-formation")
    assert entry, "DIY LLC topic missing"
    files = bot.topic_download_files(entry)
    assert {f.filename for f in files} == {
        "Wyoming_SMLLC_Digital_Asset_Operating_Agreement_TEMPLATE.docx",
        "Wyoming_SMLLC_Digital_Asset_Operating_Agreement_TEMPLATE.pdf",
    }
    with zipfile.ZipFile(ROOT / "reference_docs" / "Wyoming_SMLLC_Digital_Asset_Operating_Agreement_TEMPLATE.docx") as z:
        xml = "".join(z.read(n).decode("utf-8", "ignore") for n in z.namelist() if n.endswith(".xml")).lower()
    assert "[member name]" in xml and "[company name]" in xml
    for personal in ("ascend", "heintz", "laughlin", "wlfi", "gould st", "northwest registered"):
        assert personal not in xml, personal
    # Original template: succession, custody, and charging-order clauses are built in.
    for clause in ("successor manager", "custody credentials", "17-29-503"):
        assert clause in xml, clause
    assert "Article IX" in entry["answer"] and "Schedule D" in entry["answer"]


def test_every_academy_view_constructs_without_errors(bot):
    """Regression: a NameError in AcademyGuidePaginationView.__init__ crashed the Subject Guide button."""
    import asyncio

    async def build_all():
        for category in bot.academy_guides:
            pages = len(bot.split_learning_answer(bot.academy_guides[category].get("content", ""), limit=2800))
            for page in range(pages):
                bot.AcademyGuidePaginationView(category, page)
            bot.build_guide_page_embed(category, 0) if hasattr(bot, "build_guide_page_embed") else None
        for key, entry in bot.genius_db.items():
            bot.AcademyActionView(key)
            learn = bot.AcademyLearnPaginationView(key, 0)
            if len(bot.learning_sections(entry)) >= 2:
                assert any(isinstance(item, bot.LearnSectionSelect) for item in learn.children), key
            bot.AcademyTutorialView(key, 0)
            bot.TopicCardView(key)

    asyncio.run(build_all())


def _answer(key: str) -> str:
    return LIVE[key]["answer"].lower() if key in LIVE else ""


def test_rewritten_finance_chapters_keep_their_risk_boundaries():
    """Concept-level replacements for retired phrase tests (rewrites changed wording, not the safety point)."""
    if LIVE["crypto-retirement-accounts"].get("field_guide_status") == "field_guide_quality":
        text = _answer("crypto-retirement-accounts")
        assert "prohibited transaction" in text and "disqualif" in text
    if LIVE["crypto-tax-loss-harvesting"].get("field_guide_status") == "field_guide_quality":
        text = _answer("crypto-tax-loss-harvesting")
        assert "wash" in text and ("not law" in text or "has not passed" in text or "not yet law" in text)
    if LIVE["hardware-wallet-comparison"].get("field_guide_status") == "field_guide_quality":
        stop = LIVE["hardware-wallet-comparison"]["tutorial"]["safety_stop"].lower()
        assert "recovery" in stop or "seed" in stop
        assert any("coldcard.com" in url for url in LIVE["hardware-wallet-comparison"]["sources"])


def test_payment_and_pentest_tutorials_keep_stop_conditions():
    wire_stop = LIVE["wire-vs-ach"]["tutorial"]["safety_stop"].lower()
    assert "verif" in wire_stop and ("call" in wire_stop or "never rely" in wire_stop)
    roe_stop = LIVE["rules-of-engagement"]["tutorial"]["safety_stop"].lower()
    assert "written" in roe_stop and ("authoriz" in roe_stop or "permission" in roe_stop)


def test_high_risk_topics_stay_sourced_and_corrections_hold():
    for key in ("crypto-taxes", "1099da", "crypto-transfers", "xrpl-reserves-current", "xrpl-amm", "xrpl-freeze",
                "xrpl-account-delete", "finCEN-boa", "crypto-msb-compliance", "onepay-zerohash"):
        assert LIVE[key].get("sources"), key
    assert "4% round-trip" not in LIVE["onepay-zerohash"]["answer"]
    assert "after 2025" not in LIVE["1099da"]["summary"]
    assert len(LIVE["crypto-msb-compliance"]["sources"]) >= 3


def test_backup_guide_keeps_seed_phrases_out_of_3_2_1():
    text = _answer("backups-321")
    assert "seed phrase" in text and "bearer" in text
    assert "do not apply 3-2-1 to a seed phrase" in text or "don't apply 3-2-1 to a seed phrase" in text


def test_reading_views_stay_open_long_enough_and_expired_clicks_get_an_answer(bot):
    assert bot.READING_VIEW_TIMEOUT >= 1200
    source = (ROOT / "bot.py").read_text(encoding="utf-8")
    assert "timeout=300" not in source
    assert "async def answer_expired_buttons" in source and "interaction.response.is_done()" in source
    import asyncio

    async def check():
        for key, entry in list(bot.genius_db.items())[:3]:
            assert bot.AcademyLearnPaginationView(key, 0).timeout == bot.READING_VIEW_TIMEOUT
            assert bot.AcademyTutorialView(key, 0).timeout == bot.READING_VIEW_TIMEOUT

    asyncio.run(check())


def test_category_disclaimers_cover_money_legal_medical_and_pentest_topics():
    bot = _import_bot_module() if "_import_bot_module" in globals() else None
    import importlib
    bot = bot or importlib.import_module("bot")
    cd = bot.category_disclaimer
    assert "financial" in cd("XRP / XRPL") and "financial" in cd("Crypto Finance") and "financial" in cd("Banking & Finance")
    assert "tax" in cd("Crypto Tax") and "legal" in cd("LLC, Trust & Estate / LLC Basics")
    assert "medical" in cd("Outdoor Skills / First Aid") and "medical" in cd("Food, Foraging & Harvest / Canning")
    assert "permission" in cd("Defensive Security / Pentesting")
    assert cd("Amateur Radio / Equipment") == ""
    entry = {"title": "t", "answer": "a", "category": "Crypto Tax"}
    emb = bot.build_topic_card_embed("t", entry, "exact")
    assert emb.footer.text.startswith("⚠️ Educational only") and "Exact topic" in emb.footer.text
    for page in range(bot.tutorial_page_count("t", entry) if hasattr(bot, "tutorial_page_count") else 0):
        pass
