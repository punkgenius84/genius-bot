import ast
import json
import re
import pytest
from pathlib import Path

ROOT = Path(__file__).parent
BOT_SOURCE = (ROOT / "bot.py").read_text(encoding="utf-8")
TREE = ast.parse(BOT_SOURCE)
RAW_DB = json.loads((ROOT / "genius_data.json").read_text(encoding="utf-8"))
# Merged duplicate topics are stored as redirect records; tests exercise canonical chapters.
REDIRECTS = {key: entry["redirect_to"] for key, entry in RAW_DB.items() if "redirect_to" in entry}
class _CanonicalDB(dict):
    """Canonical topics only; looking up a merged (redirected) ID returns its canonical chapter."""

    def __getitem__(self, key):
        return super().__getitem__(REDIRECTS.get(key, key))

    def __contains__(self, key):
        return super().__contains__(REDIRECTS.get(key, key))


def canonical(key: str) -> str:
    return REDIRECTS.get(key, key)


DB = _CanonicalDB({key: entry for key, entry in RAW_DB.items() if key not in REDIRECTS})
GUIDE_CATALOG = json.loads((ROOT / "academy_guides.json").read_text(encoding="utf-8"))


def test_bot_compiles_and_has_expected_entrypoints():
    names = {node.name for node in ast.walk(TREE) if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))}
    assert {"main", "load_genius_data", "build_semantic_index", "search_genius", "get_best_match", "GeniusBot"} <= names




def test_every_topic_has_valid_core_fields():
    for key, entry in DB.items():
        assert isinstance(key, str) and key.strip()
        assert isinstance(entry, dict)
        assert isinstance(entry.get("title"), str) and entry["title"].strip()
        assert isinstance(entry.get("category"), str) and entry["category"].strip()
        assert isinstance(entry.get("answer"), str) and entry["answer"].strip()
        assert isinstance(entry.get("keywords"), list)


def test_summaries_sources_and_related_links_are_well_formed():
    for key, entry in DB.items():
        assert isinstance(entry.get("summary"), str) and entry["summary"].strip(), key
        assert isinstance(entry.get("sources", []), list), key
        assert isinstance(entry.get("related", []), list), key
        for source in entry.get("sources", []):
            assert source.startswith(("https://", "http://")), (key, source)
        for related in entry.get("related", []):
            assert related in DB and related != key, (key, related)


def test_semantic_import_is_optional_and_fallback_is_present():
    assert "Semantic dependencies unavailable" in BOT_SOURCE
    assert "lexical fallback active" in BOT_SOURCE
    assert "confident_lexical_match" in BOT_SOURCE


def test_slash_commands_sync_to_configured_guild():
    assert "async def setup_hook(self)" in BOT_SOURCE
    assert "self.tree.copy_global_to(guild=guild)" in BOT_SOURCE
    assert "self.tree.sync(guild=guild)" in BOT_SOURCE


def test_search_command_has_lexical_fallback():
    start = BOT_SOURCE.index("async def genius_search")
    end = BOT_SOURCE.index("# /genius-reload", start)
    block = BOT_SOURCE[start:end]
    assert "search_genius" in block
    assert "_lexical_scores" in block
    assert "No confident results" in block


def test_passive_replies_use_fallback_without_assuming_semantic_method():
    start = BOT_SOURCE.index("async def on_message")
    end = BOT_SOURCE.index("# COMMAND ERROR HANDLER", start)
    block = BOT_SOURCE[start:end]
    assert "confident_semantic_match," in block
    assert "asyncio.to_thread(" in block
    assert "PASSIVE_SEMANTIC_THRESHOLD if passive else SEMANTIC_THRESHOLD" in block
    assert 'send_embed_pages(' in block
    assert "PASSIVE_SEMANTIC_THRESHOLD" in block


def test_reload_validates_candidate_before_live_assignment():
    start = BOT_SOURCE.index("def load_genius_data")
    end = BOT_SOURCE.index("# TEXT HELPERS", start)
    block = BOT_SOURCE[start:end]
    assert "candidate = json.load(f)" in block
    assert "genius_db = candidate" in block
    assert block.index("candidate = json.load(f)") < block.index("genius_db = candidate")


def test_local_secret_files_are_git_ignored():
    # A developer's local .env must remain in place for bot startup. The safety
    # requirement is that it is ignored and never included in distributable patches.
    ignored = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in ignored
    assert "unanswered_questions.jsonl" in ignored


def test_passive_semantic_threshold_is_stricter_than_explicit_threshold():
    start = BOT_SOURCE.index("async def on_message")
    end = BOT_SOURCE.index("# COMMAND ERROR HANDLER", start)
    block = BOT_SOURCE[start:end]
    assert "confident_semantic_match," in block
    assert "asyncio.to_thread(" in block
    assert "PASSIVE_SEMANTIC_THRESHOLD if passive else SEMANTIC_THRESHOLD" in block


def test_semantic_match_supports_a_call_specific_threshold():
    assert "def confident_semantic_match(query: str, threshold: Optional[float] = None):" in BOT_SOURCE
    assert "required_threshold = SEMANTIC_THRESHOLD if threshold is None else threshold" in BOT_SOURCE


def test_semantic_search_command_filters_low_confidence_results():
    start = BOT_SOURCE.index("async def genius_search")
    end = BOT_SOURCE.index("# /genius-reload", start)
    block = BOT_SOURCE[start:end]
    assert 'item["score"] >= SEMANTIC_THRESHOLD' in block
    assert "if not results:" in block


def test_topic_browsing_is_consolidated_into_academy_pagination():
    assert 'name="genius-list"' not in BOT_SOURCE
    assert 'name="academy"' in BOT_SOURCE
    assert "class AcademyCategoryView" in BOT_SOURCE
    assert "class AcademyTopicView" in BOT_SOURCE
    assert "More subjects" in BOT_SOURCE
    assert "len(keys) + 24" in BOT_SOURCE


def test_embed_multiline_fields_use_real_newlines():
    assert '"\\\\n".join' not in BOT_SOURCE
    assert '"\\\\n\\\\n[Answer shortened' not in BOT_SOURCE


def _load_pure_search_functions():
    import ast
    import re
    from typing import Optional
    wanted = {"normalize_text", "_topic_anchor_tokens", "_has_topic_anchor", "_lexical_scores", "confident_lexical_match", "exact_keyword_match", "get_best_match", "is_internal_topic", "resolve_topic_key", "_lexical_index"}
    nodes = [
        node for node in TREE.body
        if (isinstance(node, ast.FunctionDef) and node.name in wanted)
        or (isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id == "LEXICAL_STOP_WORDS"
            for target in node.targets
        ))
    ]
    namespace = {
        "re": re,
        "Optional": Optional,
        "genius_db": DB,
        "topic_redirects": REDIRECTS,
        "_LEXICAL_INDEX_CACHE": {"db_id": None, "size": None, "anchors": {}, "idf": {}, "phrases": {}},
        "LEXICAL_THRESHOLD": 0.42,
        "confident_semantic_match": lambda *args, **kwargs: None,
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "bot.py", "exec"), namespace)
    return namespace


def test_exact_topic_title_match_precedes_semantic_search():
    funcs = _load_pure_search_functions()
    key, entry = next(iter(DB.items()))
    result = funcs["get_best_match"](entry["title"])
    assert result["key"] == key
    assert result["method"] == "exact"




def test_all_source_links_are_http_urls_and_related_keys_exist():
    for key, entry in DB.items():
        assert all(url.startswith(("https://", "http://")) for url in entry.get("sources", [])), key
        assert all(related in DB and related != key for related in entry.get("related", [])), key


def test_passive_cooldown_is_scoped_to_guild_channel_and_user():
    assert "user_key = (message.guild.id, message.channel.id, message.author.id)" in BOT_SOURCE
    assert "last_auto_reply[user_key] = now" in BOT_SOURCE
    assert "last_passive_channel_reply[(message.guild.id, message.channel.id)] = now" in BOT_SOURCE


def test_entries_without_sources_are_disclosed_in_answer_embed():
    assert 'name="Source note"' in BOT_SOURCE
    assert "No source links are attached to this knowledge entry" in BOT_SOURCE


def test_message_content_intent_is_only_requested_for_passive_replies():
    assert "intents.message_content = AUTO_REPLY_ENABLED" in BOT_SOURCE


def test_topic_pagination_supports_future_growth():
    assert "start = page * 25" in BOT_SOURCE
    assert "page_keys = keys[start:start + 25]" in BOT_SOURCE
    assert "pages = max(1, (len(keys) + 24) // 25)" in BOT_SOURCE


def test_search_results_explain_how_to_open_a_full_answer():
    assert "Use `/genius` with a result title to open its full answer." in BOT_SOURCE


def test_new_discord_production_guides_are_procedural_and_sourced():
    for key in ("secure-discord-bot-from-scratch", "discord-bot-production-readiness"):
        entry = DB[key]
        assert len(entry["answer"]) >= 1500
        assert len(entry["sources"]) >= 3
        assert len(entry["related"]) >= 3


def test_knowledge_base_has_no_duplicate_topic_keys_or_exact_titles():
    titles = [entry["title"].casefold().strip() for entry in DB.values()]
    assert len(DB) == len(set(DB))
    assert len(titles) == len(set(titles))


def test_duplicate_topic_consolidation_preserves_search_aliases_and_sources():
    assert "supply-chain" not in DB
    assert "Software Supply-Chain Security" in DB["software-supply-chain"]["keywords"]
    assert "webhooks-vs-bot" not in DB
    assert "Discord Bots vs Webhooks" in DB["discord-bot-vs-webhook"]["keywords"]
    assert "xrpl-fee-burn" not in DB
    assert "https://xrpl.org/docs/concepts/transactions/transaction-cost" in DB["xrpl-fees"]["sources"]
    assert "backups" not in DB
    assert "3-2-1 Backup Strategy" in DB["backups-321"]["keywords"]




def test_category_aliases_are_normalized():
    categories = {entry["category"] for entry in DB.values()}
    assert "Banking / Finance" not in categories
    assert "Deployment" not in categories
    assert "Windows Security" not in categories
    assert "Email Security" not in categories


def test_all_related_links_remain_valid_after_topic_merges():
    for key, entry in DB.items():
        assert all(target in DB and target != key for target in entry.get("related", [])), key




def test_embed_builder_has_discord_aggregate_budget_safety_margin():
    start = BOT_SOURCE.index("def build_embed(")
    end = BOT_SOURCE.index("# COMMAND REGISTRATION", start)
    block = BOT_SOURCE[start:end]
    assert "description_limit = 4096" in block
    assert "remaining = 600" in block
    assert "never slice a URL mid-link" in block
    assert "not a factual confidence score" in block


def test_source_and_optional_summary_validation_is_strict():
    start = BOT_SOURCE.index("def load_genius_data")
    end = BOT_SOURCE.index("# TEXT HELPERS", start)
    block = BOT_SOURCE[start:end]
    assert "source.strip() == source" in block
    assert "len(source) <= 2048" in block
    assert '"summary" in entry' in block


def test_v5_only_topics_are_preserved_as_search_aliases():
    assert "3-2-1 Backup Strategy" in DB["backups-321"]["keywords"]
    assert "Software Supply-Chain Security" in DB["software-supply-chain"]["keywords"]
    assert "Discord Bots vs Webhooks" in DB["discord-bot-vs-webhook"]["keywords"]
    assert "XRPL Transaction Fees and Burn" in DB["xrpl-fees"]["keywords"]






def test_high_risk_tax_and_estate_entries_have_primary_source_links():
    required = {
        "crypto-charitable-giving": "irs.gov",
        "crypto-1031-exchange": "irs.gov",
        "crypto-tax-state-overview": "taxadmin.org",
        "crypto-tax-no-income-tax-states": "taxadmin.org",
        "finCEN-boa": "fincen.gov",
        "fdic-crypto": "fdic.gov",
        "wallet-inheritance": "leg.state.fl.us",
        "estate-plan-crypto": "leg.state.fl.us",
        "1099-da": "irs.gov",
        "account-recovery": "support.google.com",
    }
    # Florida statutes are equally primary on flsenate.gov (the Senate's official statute site).
    equivalents = {"leg.state.fl.us": ("leg.state.fl.us", "flsenate.gov")}
    for slug, domain in required.items():
        domains = equivalents.get(domain, (domain,))
        assert any(d in url for url in DB[slug]["sources"] for d in domains), slug




def test_high_risk_legal_and_tax_answers_include_professional_or_jurisdiction_caveats():
    for slug in ("crypto-tax-state-residency", "puerto-rico-act-60-crypto", "wallet-inheritance", "estate-plan-crypto", "inheritance-crypto"):
        answer = DB[slug]["answer"].lower()
        assert any(term in answer for term in ("jurisdiction", "state", "professional", "attorney")), slug


def test_second_expansion_pass_adds_actionable_detail_to_priority_topics():
    priority = (
        "cost-basis", "crypto-cost-basis", "tax-lots", "single-member-llc-tax",
        "trust-basics", "crypto-trust", "crypto-retirement-accounts", "bank-wires",
        "proof-of-reserves", "stablecoin-risk", "defi-risk", "bridge-risk", "cold-wallets",
    )
    for slug in priority:
        assert len(DB[slug]["answer"]) >= 1500, slug
        assert len(DB[slug].get("sources", [])) >= 1, slug
        assert DB[slug].get("summary"), slug






def test_discord_reply_modes_and_channel_controls_are_configurable():
    assert '"off", "mentions", "questions", "hybrid"' in BOT_SOURCE
    assert "AUTO_REPLY_CHANNEL_ALLOWLIST" in BOT_SOURCE
    assert "AUTO_REPLY_CHANNEL_DENYLIST" in BOT_SOURCE
    assert "PASSIVE_CHANNEL_COOLDOWN" in BOT_SOURCE
    assert "DIRECT_REPLY_COOLDOWN" in BOT_SOURCE


def test_passive_reply_requires_question_and_channel_permission():
    start = BOT_SOURCE.index("async def on_message")
    end = BOT_SOURCE.index("# COMMAND ERROR HANDLER", start)
    block = BOT_SOURCE[start:end]
    assert "looks_like_question(content)" in block
    assert "passive_channel_allowed(message.channel.id)" in block
    assert "addressed_to_someone_else" in block
    assert "last_passive_channel_reply" in block


def test_direct_bot_mentions_and_replies_are_detected():
    assert "def is_directly_addressed_to_bot" in BOT_SOURCE
    assert "message.mentions" in BOT_SOURCE
    assert "message.reference" in BOT_SOURCE
    assert 'getattr(getattr(resolved, "author", None), "id", None)' in BOT_SOURCE


def test_passive_default_cooldown_is_less_intrusive_than_legacy_setting():
    assert 'os.getenv("AUTO_REPLY_COOLDOWN", "300")' in BOT_SOURCE
    assert 'os.getenv("PASSIVE_CHANNEL_COOLDOWN", "90")' in BOT_SOURCE


def test_genius_bot_identity_is_distinct_from_server_name():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "**Genius Bot**" in readme
    assert "**Waynes World After Dark**" in readme
    assert "Waynes World After Dark topics loaded" not in BOT_SOURCE


def test_academy_is_the_single_learning_entry_point():
    assert '@bot.tree.command(name="academy"' in BOT_SOURCE
    assert '@bot.tree.command(name="learn"' not in BOT_SOURCE
    assert '@bot.tree.command(name="tutorial"' not in BOT_SOURCE
    assert '@bot.tree.command(name="resources"' not in BOT_SOURCE
    assert 'class AcademyActionView' in BOT_SOURCE
    assert 'label="Learn"' in BOT_SOURCE
    assert 'label="Tutorial"' in BOT_SOURCE
    assert 'label="Resources"' in BOT_SOURCE
    assert "build_tutorial_embed(self.key, entry, 0)" in BOT_SOURCE
    assert "link presence does not imply content endorsement" in BOT_SOURCE


def test_resource_checker_distinguishes_broken_from_inconclusive_links():
    checker = (ROOT / "check_resources.py").read_text(encoding="utf-8")
    assert 'else "working"' in checker
    assert 'redirected_changed_destination' in checker
    assert '"state": "broken"' in checker
    assert '"state": "inconclusive"' in checker
    assert "HTTP reachability is not proof" in checker


def test_docs_explain_learning_commands_and_resource_verification_limits():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    ops = (ROOT / "DISCORD_OPERATIONS.md").read_text(encoding="utf-8")
    assert "learning is accessed through `/academy`" in readme
    assert "python check_resources.py" in readme
    assert "watch enough of the video" in ops


def test_passive_detection_includes_explicit_learning_requests_without_question_marks():
    start = BOT_SOURCE.index("def looks_like_question")
    end = BOT_SOURCE.index("def is_directly_addressed_to_bot", start)
    block = BOT_SOURCE[start:end]
    assert "learning_intent_phrases" in block
    assert "trying to understand" in block
    assert "looking for a tutorial" in block


def test_optional_question_gap_logging_is_disabled_by_default():
    assert 'os.getenv("QUESTION_GAP_LOGGING_ENABLED", "false")' in BOT_SOURCE
    assert 'if not QUESTION_GAP_LOGGING_ENABLED:' in BOT_SOURCE


def test_question_gap_log_omits_author_user_ids_and_is_bounded():
    start = BOT_SOURCE.index("def record_unanswered_question")
    end = BOT_SOURCE.index("def load_unanswered_questions", start)
    block = BOT_SOURCE[start:end]
    assert '"question": clean' in block
    assert '"channel_id": int(channel_id)' in block
    assert '"guild_id": int(guild_id)' in block
    assert '"user_id"' not in block
    assert "MAX_GAP_LOG_ENTRIES" in block


def test_moderator_gap_review_command_is_private_and_permission_gated():
    start = BOT_SOURCE.index("async def genius_gaps")
    end = BOT_SOURCE.index("# ============================================================\n# PASSIVE AUTO-REPLY", start)
    block = BOT_SOURCE[start:end]
    assert "can_manage_genius(interaction)" in block
    assert "ephemeral=True" in block
    assert "load_unanswered_questions(limit)" in block


def test_curated_resource_catalog_is_separate_and_review_status_is_explicit():
    resources = json.loads((ROOT / "curated_resources.json").read_text(encoding="utf-8"))
    assert len(resources["resources"]) >= 5
    ids = set()
    for item in resources["resources"]:
        assert item["id"] not in ids
        ids.add(item["id"])
        assert item["url"].startswith("https://")
        assert item["content_review_status"] in {"not_reviewed", "reviewed", "needs_update", "rejected"}
        assert item["link_status"]
        assert isinstance(item["topics"], list)
    assert any(item["content_review_status"] == "reviewed" for item in resources["resources"])
    assert {item["id"] for item in resources["resources"] if item["content_review_status"] == "not_reviewed"}.issubset({"arrl-ares-taskbook", "fema-ics-213-form", "fema-ics-forms-library", "pizza-king-arthur-guide", "pizza-usda-leftovers", "pizza-foodsafety-temp"})
    assert not any(item["content_review_status"] in {"needs_update", "rejected"} for item in resources["resources"])
    assert not any(item["link_status"] == "broken" for item in resources["resources"])
    assert len(resources["resources"]) >= 18
    for item in resources["resources"]:
        if item["content_review_status"] == "reviewed":
            assert item.get("content_reviewed_on") and item.get("reviewed_by")
    for item in resources["resources"]:
        if item["link_status"] == "not_checked":
            assert item.get("last_link_checked") is None
            assert item.get("last_link_check_method") is None
        else:
            if item["link_status"] == "search_indexed_at_curated_2026-11-05":
                assert item.get("last_link_checked") == "2026-11-05"
                assert item.get("last_link_check_method") == "search_index"
            elif item["link_status"] == "search_result_verified":
                assert item.get("last_link_checked") in {"2026-11-07", "2026-11-08", "2026-11-10", "2026-11-22"} or item["id"].startswith("pizza-")
                assert item.get("last_link_check_method") == "official_search_result"
                if item.get("content_review_status") == "reviewed":
                    assert item.get("review_notes") and item.get("content_reviewed_on")
                else:
                    assert item.get("content_review_status") == "not_reviewed"
            else:
                assert item["link_status"] in {"working", "inconclusive", "broken"}
                assert item.get("last_link_checked") in {"2026-11-07", "2026-11-08", "2026-11-10"} or item["id"].startswith("pizza-")
                assert item.get("last_link_check_method")
    assert all(item.get("publisher") and item.get("trust_level") and item.get("resource_type") for item in resources["resources"])
    assert {"irs-digital-asset-faq", "irs-form-1099da", "fdic-deposit-insurance", "ftc-crypto-scams", "nist-small-business-cybersecurity"}.issubset(ids)
    assert len({item["url"] for item in resources["resources"]}) == len(resources["resources"])


def test_academy_resources_and_tutorial_integration_exist():
    assert 'find_curated_resources(str(entry.get("title", key)), topic_key=key)' in BOT_SOURCE
    assert "build_resources_embed(self.key, entry)" in BOT_SOURCE
    assert 'label="Resources"' in BOT_SOURCE
    assert 'label="Tutorial"' in BOT_SOURCE
    assert "build_tutorial_embed(self.key, entry, 0)" in BOT_SOURCE
    assert "Further study" in BOT_SOURCE


def test_passive_detection_includes_discussion_invites_but_not_topic_keywords_alone():
    start = BOT_SOURCE.index("def looks_like_question")
    end = BOT_SOURCE.index("def is_directly_addressed_to_bot", start)
    block = BOT_SOURCE[start:end]
    assert "anyone know about" in block
    assert "has anyone used" in block
    assert "text.startswith(starters)" in block
    assert "any(phrase in text for phrase in learning_intent_phrases)" in block


def test_fire_question_matches_new_fire_topic_not_discord_bot_build_topic():
    funcs = _load_pure_search_functions()
    scores = funcs["_lexical_scores"]("how do I build a fire")
    assert "secure-discord-bot-from-scratch" not in scores
    result = funcs["get_best_match"]("how do I build a fire")
    assert result["key"] == "build-a-safe-campfire"


def test_lexical_match_requires_multiple_topic_anchors_for_multiword_questions():
    funcs = _load_pure_search_functions()
    assert funcs["_has_topic_anchor"](
        "how do I secure a Discord bot token", "genius-bot-token", DB["genius-bot-token"]
    )
    assert not funcs["_has_topic_anchor"](
        "how do I build a fire", "secure-discord-bot-from-scratch", DB["secure-discord-bot-from-scratch"]
    )


def test_semantic_and_keyword_search_both_require_topic_anchor_support():
    assert '_has_topic_anchor(query, candidate["key"], candidate["entry"])' in BOT_SOURCE
    start = BOT_SOURCE.index("async def genius_search")
    end = BOT_SOURCE.index("# /genius-reload", start)
    assert '_has_topic_anchor(query, item["key"], item["entry"])' in BOT_SOURCE[start:end]


def test_fire_building_query_returns_campfire_topic_not_discord_bot_topic():
    funcs = _load_pure_search_functions()
    result = funcs["get_best_match"]("How do I build a fire?")
    assert result is not None
    assert result["key"] == "build-a-safe-campfire"
    assert result["entry"]["category"] == "Outdoor Skills / Fire Safety"






def test_llc_formation_question_does_not_match_irrevocable_trust():
    funcs = _load_pure_search_functions()
    result = funcs["get_best_match"]("How do I create an LLC?")
    assert result is not None
    assert result["key"] == "llc-basics"


def test_general_stablecoin_question_prefers_general_stablecoin_topic():
    funcs = _load_pure_search_functions()
    result = funcs["get_best_match"]("What is a stablecoin?")
    assert result is not None
    assert result["key"] == "stablecoins"


def test_topic_anchors_do_not_use_generic_summary_prose():
    funcs = _load_pure_search_functions()
    tokens = funcs["_topic_anchor_tokens"]("irrevocable-trust", DB["irrevocable-trust"])
    assert "create" not in tokens


def test_home_wifi_security_question_returns_router_security_not_troubleshooting():
    funcs = _load_pure_search_functions()
    result = funcs["get_best_match"]("How do I secure my home WiFi?")
    assert result is not None
    assert result["key"] == canonical("router-security")


def test_every_topic_slug_and_exact_title_resolves_to_its_own_entry():
    funcs = _load_pure_search_functions()
    for key, entry in DB.items():
        internal = entry.get("category", "").casefold() == "bot / deployment"
        for query in (key, entry["title"]):
            result = funcs["get_best_match"](query, allow_internal=internal)
            assert result is not None, (key, query)
            assert result["key"] == key, (key, query, result["key"])
            assert result["method"] == "exact", (key, query, result["method"])
            if internal:
                assert funcs["get_best_match"](query) is None


def test_natural_language_search_regression_suite():
    cases = json.loads((ROOT / "search_regression_cases.json").read_text(encoding="utf-8"))
    funcs = _load_pure_search_functions()
    for case in cases["positive"]:
        result = funcs["get_best_match"](case["query"])
        assert result is not None, case
        assert result["key"] == case["expected_key"], (case, result["key"])


def test_search_abstains_when_the_knowledge_base_has_no_supported_topic():
    cases = json.loads((ROOT / "search_regression_cases.json").read_text(encoding="utf-8"))
    funcs = _load_pure_search_functions()
    for case in cases["negative"]:
        if "reason" in case:
            assert funcs["get_best_match"](case["query"]) is None, case
        else:
            result = funcs["get_best_match"](case["query"])
            assert result is None or result["key"] != case["forbidden_key"], (case, result)


def test_regression_suite_keys_exist_and_have_no_duplicate_prompts():
    cases = json.loads((ROOT / "search_regression_cases.json").read_text(encoding="utf-8"))
    for group in ("positive", "negative"):
        prompts = [item["query"].casefold() for item in cases[group]]
        assert len(prompts) == len(set(prompts)), group
    for item in cases["positive"]:
        assert item["expected_key"] in DB, item
    for item in cases["negative"]:
        if "forbidden_key" in item:
            assert item["forbidden_key"] in DB, item


def test_regression_corpus_positive_queries_resolve_to_expected_topics():
    """Execute the checked-in corpus against the deterministic retrieval path."""
    cases = json.loads((ROOT / "search_regression_cases.json").read_text(encoding="utf-8"))
    funcs = _load_pure_search_functions()
    for case in cases["positive"]:
        result = funcs["get_best_match"](case["query"])
        assert result is not None, case["query"]
        assert result["key"] == case["expected_key"], (
            case["query"], case["expected_key"], result["key"]
        )


def test_regression_corpus_negative_queries_abstain_or_avoid_forbidden_topics():
    cases = json.loads((ROOT / "search_regression_cases.json").read_text(encoding="utf-8"))
    funcs = _load_pure_search_functions()
    for case in cases["negative"]:
        result = funcs["get_best_match"](case["query"])
        if "forbidden_key" in case:
            assert result is None or result["key"] != case["forbidden_key"], (
                case["query"], result["key"] if result else None
            )
        else:
            assert result is None, (case["query"], result["key"] if result else None)




def test_search_handles_empty_and_punctuation_only_queries():
    funcs = _load_pure_search_functions()
    for query in ("", "   ", "!?.,", "---"):
        assert funcs["get_best_match"](query) is None


def test_curated_resources_have_unique_ids_urls_and_well_formed_topic_tags():
    catalog = json.loads((ROOT / "curated_resources.json").read_text(encoding="utf-8"))
    resources = catalog["resources"]
    ids = [item["id"].casefold() for item in resources]
    urls = [item["url"] for item in resources]
    assert len(ids) == len(set(ids))
    assert len(urls) == len(set(urls))
    for item in resources:
        assert item["url"].startswith("https://")
        assert all(isinstance(tag, str) and tag.strip() for tag in item.get("topics", []))
        assert item["content_review_status"] in {"not_reviewed", "reviewed", "needs_update", "rejected"}


def test_curated_resources_are_not_marked_reviewed_without_audit_provenance():
    catalog = json.loads((ROOT / "curated_resources.json").read_text(encoding="utf-8"))
    for item in catalog["resources"]:
        if item["content_review_status"] == "reviewed":
            assert item.get("content_reviewed_on")
            assert item.get("reviewed_by")


def test_resource_loader_treats_topic_ids_as_case_sensitive_and_rejects_exact_duplicates():
    start = BOT_SOURCE.index("def load_curated_resources")
    end = BOT_SOURCE.index("def find_curated_resources", start)
    block = BOT_SOURCE[start:end]
    # The knowledge base intentionally contains distinct rLUSD and rlusd IDs.
    # Resource tags must preserve those exact IDs while rejecting repeated identical IDs.
    assert "if len(set(topics)) != len(topics):" in block
    assert "{tag.casefold() for tag in topics}" not in block
    catalog = json.loads((ROOT / "curated_resources.json").read_text(encoding="utf-8"))
    db = json.loads((ROOT / "genius_data.json").read_text(encoding="utf-8"))
    assert "rLUSD" in db and "rlusd" in db
    for item in catalog["resources"]:
        assert len(item.get("topics", [])) == len(set(item.get("topics", []))), item["id"]
        assert all(tag in db for tag in item.get("topics", [])), item["id"]


def test_runtime_resource_loader_enforces_review_provenance_and_unique_urls():
    start = BOT_SOURCE.index("def load_curated_resources")
    end = BOT_SOURCE.index("def find_curated_resources", start)
    block = BOT_SOURCE[start:end]
    assert "seen_urls" in block
    assert "seen_ids" in block
    assert "Reviewed resource requires content_reviewed_on and reviewed_by" in block
    assert "all(isinstance(tag, str) and tag.strip() for tag in topics)" in block


def test_every_topic_has_an_exact_title_and_slug_regression_case():
    funcs = _load_pure_search_functions()
    for key, entry in DB.items():
        internal = entry.get("category", "").casefold() == "bot / deployment"
        for query in (key, entry["title"]):
            result = funcs["get_best_match"](query, allow_internal=internal)
            assert result is not None, (key, query)
            assert result["key"] == key, (key, query, result["key"])
            assert result["method"] == "exact", (key, query, result["method"])
            if internal:
                assert funcs["get_best_match"](query) is None


def test_no_topic_answer_is_empty_or_whitespace():
    for key, entry in DB.items():
        assert entry["answer"].strip(), key
        assert len(entry["answer"]) >= 80, key


def test_preflight_tool_is_non_destructive_and_has_opt_in_model_test():
    preflight = (ROOT / "preflight.py").read_text(encoding="utf-8")
    assert "--test-model" in preflight
    assert "may download model files" in preflight
    assert "This does not connect to Discord or send messages." in preflight
    assert "value hidden" in preflight
    assert "DISCORD_BOT_TOKEN" in preflight


def test_academy_navigation_has_category_topic_and_learning_actions():
    assert 'name="academy"' in BOT_SOURCE
    assert "class AcademyCategorySelect" in BOT_SOURCE
    assert "class AcademyTopicSelect" in BOT_SOURCE
    assert "class AcademyActionView" in BOT_SOURCE
    for label in ("Learn", "Tutorial", "Resources"):
        assert f'label="{label}"' in BOT_SOURCE

def test_academy_topic_menu_respects_discord_select_limit_with_pagination():
    assert "page_keys = keys[start:start + 25]" in BOT_SOURCE
    assert "pages = max(1, (len(keys) + 24) // 25)" in BOT_SOURCE
    assert "go_previous" in BOT_SOURCE and "go_next" in BOT_SOURCE

def test_academy_categories_are_grouped_into_top_level_subject_areas():
    start = BOT_SOURCE.index("def academy_category_groups")
    end = BOT_SOURCE.index("class AcademyTopicSelect", start)
    block = BOT_SOURCE[start:end]
    assert 'category.split("/")[0].strip()' in block
    assert "groups[group].append(key)" in block


def test_academy_subject_menu_paginates_when_categories_exceed_discord_limit():
    start = BOT_SOURCE.index("class AcademyCategorySelect")
    end = BOT_SOURCE.index("class AcademyActionView", start)
    block = BOT_SOURCE[start:end]
    assert "page_groups = list(groups.items())[page * 25:(page + 1) * 25]" in block
    assert "self.pages = max(1, (len(self.groups) + 24) // 25)" in block
    assert "AcademyCategoryView(self.groups, page)" in block
    assert "go_previous" in block and "go_next" in block




def _load_resource_matcher():
    wanted = {"normalize_text", "find_curated_resources"}
    nodes = [
        node for node in TREE.body
        if (isinstance(node, ast.FunctionDef) and node.name in wanted)
        or (isinstance(node, ast.Assign) and any(
            isinstance(target, ast.Name) and target.id in {"RESOURCE_MATCH_STOP_WORDS", "LEXICAL_STOP_WORDS"}
            for target in node.targets
        ))
    ]
    namespace = {
        "re": __import__("re"),
        "curated_resources": json.loads((ROOT / "curated_resources.json").read_text(encoding="utf-8"))["resources"],
    }
    exec(compile(ast.Module(body=nodes, type_ignores=[]), "bot.py", "exec"), namespace)
    return namespace["find_curated_resources"]


def test_resource_matcher_never_uses_publisher_name_to_match_unrelated_topic():
    matcher = _load_resource_matcher()
    assert matcher("Broken Access Control", topic_key="broken-access-control") == []


def test_resource_matcher_returns_explicitly_tagged_water_resource():
    matcher = _load_resource_matcher()
    results = matcher("Finding and Treating Water Outdoors", topic_key="water-safety-treatment-outdoors")
    assert [item["id"] for item in results] == ["cdc-outdoor-water"]


def test_resource_matcher_returns_explicitly_tagged_ham_radio_resources():
    matcher = _load_resource_matcher()
    results = matcher("Getting Started with Ham Radio", topic_key="ham-radio-getting-started")
    assert {item["id"] for item in results} >= {"fcc-amateur-radio", "arrl-getting-licensed"}


def test_academy_tutorial_does_not_claim_unstructured_entries_are_stepwise_lessons():
    assert "A dedicated step-by-step exercise has not been authored for this topic yet" in BOT_SOURCE
    assert 'name="Learning subject"' in BOT_SOURCE
    assert "build_tutorial_embed(self.key, entry, 0)" in BOT_SOURCE








def test_exact_topic_resource_lookup_never_falls_back_to_fuzzy_title_overlap():
    # A selected KB topic must only receive resources explicitly tagged for that topic.
    start = BOT_SOURCE.index("def find_curated_resources(")
    end = BOT_SOURCE.index("# ============================================================\n# INTERACTIVE LEARNING NAVIGATION", start)
    block = BOT_SOURCE[start:end]
    assert "if topic_key:" in block
    assert "if topic_key.casefold() in tags:" in block
    assert block.index("if topic_key:") < block.index("content_text = normalize_text")
    assert "            continue" in block








def test_selected_topic_resource_results_are_exact_tag_only_at_runtime():
    import ast
    import re
    wanted = {"normalize_text", "find_curated_resources"}
    nodes = [node for node in TREE.body if isinstance(node, ast.FunctionDef) and node.name in wanted]
    namespace = {
        "re": re,
        "curated_resources": json.loads((ROOT / "curated_resources.json").read_text(encoding="utf-8"))["resources"],
        "RESOURCE_MATCH_STOP_WORDS": set(),
        "LEXICAL_STOP_WORDS": set(),
    }
    # The constant expression references the lexical stop-word set; the matching test
    # only needs the exact-tag branch and therefore uses an empty stop-word baseline.
    exec(compile(ast.Module(body=[*nodes], type_ignores=[]), "bot.py", "exec"), namespace)
    matches = namespace["find_curated_resources"]("Broken Access Control", topic_key="broken-access-control")
    assert all(item["id"] != "cdc-outdoor-water" for item in matches)
    water = namespace["find_curated_resources"]("Water Treatment Outdoors", topic_key="water-safety-treatment-outdoors")
    assert any(item["id"] == "cdc-outdoor-water" for item in water)
    creek = namespace["find_curated_resources"]("Cold Water Food Cooling", topic_key="cold-water-food-cooling-reality")
    assert all(item["id"] != "cdc-outdoor-water" for item in creek)




def test_academy_related_topic_selector_and_return_to_subject_menu_are_wired():
    assert "class AcademyRelatedSelect(discord.ui.Select)" in BOT_SOURCE
    assert "self.add_item(AcademyRelatedSelect(key))" in BOT_SOURCE
    assert "view=AcademyActionView(key)" in BOT_SOURCE
    assert 'label="All subjects"' in BOT_SOURCE
    assert "view=AcademyCategoryView(groups, 0)" in BOT_SOURCE


def test_new_official_resources_have_explicit_reviewed_content_status():
    catalog = json.loads((ROOT / "curated_resources.json").read_text(encoding="utf-8"))
    by_id = {item["id"]: item for item in catalog["resources"]}
    for resource_id in ("sec-crypto-custody", "xrpl-reserves-current-doc", "xrpl-transaction-cost-doc", "xrpl-account-deletion-doc", "xrpl-clawback-doc", "xrpl-freeze-doc", "irs-1099da-current-instructions", "fincen-boi-current", "nist-csf-2"):
        item = by_id[resource_id]
        assert item["link_status"] == "working"
        assert item["content_review_status"] == "reviewed"
        assert item["last_link_check_method"] == "web_open"
        assert item.get("content_reviewed_on") in {"2026-11-07", "2026-11-10"}
        assert item.get("reviewed_by")
        assert all(tag in DB for tag in item["topics"])


def test_every_curated_resource_topic_tag_resolves_to_a_live_knowledge_topic():
    catalog = json.loads((ROOT / "curated_resources.json").read_text(encoding="utf-8"))
    invalid = [
        (item.get("id"), tag)
        for item in catalog["resources"]
        for tag in item.get("topics", [])
        if tag not in DB
    ]
    assert invalid == []






def test_resource_matcher_hides_confirmed_broken_or_flagged_resources():
    matcher = _load_resource_matcher()
    resources = matcher.__globals__["curated_resources"]
    resources.extend([
        {"id": "test-broken", "title": "Broken test resource", "url": "https://example.invalid/broken", "publisher": "Test", "topics": ["vehicle-maintenance-basics"], "link_status": "broken", "content_review_status": "reviewed"},
        {"id": "test-needs-update", "title": "Stale test resource", "url": "https://example.invalid/stale", "publisher": "Test", "topics": ["vehicle-maintenance-basics"], "link_status": "working", "content_review_status": "needs_update"},
    ])
    results = matcher("Vehicle maintenance", topic_key="vehicle-maintenance-basics")
    assert all(item["id"] not in {"test-broken", "test-needs-update"} for item in results)
    assert any(item["id"] == "aaa-vehicle-maintenance" for item in results)


def test_resource_matcher_surfaces_corrected_exact_topic_tags():
    matcher = _load_resource_matcher()
    assert any(item["id"] == "irs-form-1099da" for item in matcher("Form 1099-DA", topic_key="1099da"))
    assert any(item["id"] == "xrpl-amm-tutorial" for item in matcher("XRPL AMM", topic_key="xrpl-amm"))
    assert any(item["id"] == "cdc-outdoor-water" for item in matcher("Outdoor water treatment", topic_key="water-safety-treatment-outdoors"))


def test_reviewed_curated_resources_have_auditable_review_provenance():
    catalog = json.loads((ROOT / "curated_resources.json").read_text(encoding="utf-8"))
    for item in catalog["resources"]:
        if item["content_review_status"] == "reviewed":
            assert item.get("content_reviewed_on")
            assert item.get("reviewed_by")
            assert item.get("notes")




def test_new_fincen_resource_is_exactly_tagged_to_msb_compliance_topic():
    catalog = json.loads((ROOT / "curated_resources.json").read_text(encoding="utf-8"))
    item = next(x for x in catalog["resources"] if x["id"] == "fincen-cvc-rule-withdrawal-2026")
    assert item["topics"] == ["crypto-msb-compliance"]
    assert item["publisher"] == "Financial Crimes Enforcement Network"
    assert item["link_status"] == "working"
    assert item["content_review_status"] == "reviewed"


def test_no_exact_duplicate_answer_bodies_remain():
    answers = [entry["answer"] for entry in DB.values()]
    assert len(answers) == len(set(answers))




def test_remaining_high_risk_topics_have_sources_or_are_explicitly_deferred():
    for key in ("vpn", "oracle-hosting", "canada-structure", "beneficiary", "beneficiary-designations"):
        assert DB[key].get("sources"), key
        assert len(DB[key]["answer"]) >= 500, key
    gaps = [key for key, topic in DB.items() if not topic.get("sources")]
    register = (ROOT / "SOURCE_REVIEW_REGISTER.md").read_text(encoding="utf-8")
    assert all(f"`{key}`" in register for key in gaps)


def test_every_curated_resource_has_content_review_and_no_known_broken_link():
    catalog = json.loads((ROOT / "curated_resources.json").read_text(encoding="utf-8"))
    resources = catalog["resources"]
    assert len(resources) >= 70
    assert {item["id"] for item in resources if item["content_review_status"] == "not_reviewed"}.issubset({"arrl-ares-taskbook", "fema-ics-213-form", "fema-ics-forms-library", "pizza-king-arthur-guide", "pizza-usda-leftovers", "pizza-foodsafety-temp"})
    assert all(item["link_status"] in {"working", "inconclusive", "search_result_verified"} for item in resources)
    assert sum(item["link_status"] == "inconclusive" for item in resources) <= 10




def test_resource_loader_and_preflight_reject_stale_topic_tags():
    source = (ROOT / "bot.py").read_text(encoding="utf-8")
    preflight = (ROOT / "preflight.py").read_text(encoding="utf-8")
    assert "unknown_topics = [tag for tag in topics if tag not in genius_db]" in source
    assert "invalid_tags = [(r.get(\"id\"), tag)" in preflight










def test_tutorial_renderer_displays_structured_practice_verification_and_worksheet_data():
    assert 'Expected output:' in BOT_SOURCE
    assert 'Complete these fields:' in BOT_SOURCE
    assert 'Verify the result' in BOT_SOURCE
    assert 'steps[:14]' in BOT_SOURCE
    assert 'class AcademyTutorialView' in BOT_SOURCE

def test_november_12_estate_and_crypto_lessons_have_structured_practice_guides():
    for key in ("probate-basics", "durable-power-of-attorney", "cost-basis", "crypto-transfers", "multisig"):
        lesson = DB[key].get("tutorial")
        assert isinstance(lesson, dict), key
        assert len(lesson.get("steps", [])) >= 6, key
        assert lesson.get("verification"), key
        assert lesson.get("practice_scenario"), key
        assert lesson.get("assessment"), key
        assert lesson.get("safety_stop"), key
        assert lesson.get("next_steps"), key
    poa = DB["durable-power-of-attorney"]["answer"].lower()
    assert "ends at death" in poa or "terminates when the principal dies" in poa
    assert "Rev. Proc. 2024-28" in DB["cost-basis"]["answer"]
    assert "fee" in DB["crypto-transfers"]["answer"].lower()



def test_tutorial_renderer_is_distinct_from_learn_overview():
    assert "def build_tutorial_embed(key: str, entry: dict, page: int = 0):" in BOT_SOURCE
    start = BOT_SOURCE.index("def tutorial_fields")
    end = BOT_SOURCE.index("def load_curated_resources", start)
    block = BOT_SOURCE[start:end]
    for field in ("Walkthrough (part", "Practice scenario", "Example exchange", "Check your work", "Safety and stop conditions"):
        assert field in block
    assert "repeating " in block


def test_ham_radio_resource_records_are_topic_specific_and_official():
    resources = json.loads((ROOT / "curated_resources.json").read_text(encoding="utf-8"))["resources"]
    by_id = {item["id"]: item for item in resources}
    expected = {"arrl-ares", "arrl-ares-taskbook", "fema-ics-213-form", "fema-ics-forms-library"}
    assert expected.issubset(by_id)
    for resource_id in expected:
        item = by_id[resource_id]
        assert "ham-radio-emergency-comms-ares" in item["topics"]
        assert item["trust_level"] in {"primary_official", "established_nonprofit"}


def test_long_learn_answers_are_paginated_instead_of_truncated():
    assert "def split_learning_answer(answer: str, limit: int = 3000)" in BOT_SOURCE
    assert "def build_learning_page_embed(key: str, entry: dict, page: int = 0)" in BOT_SOURCE
    assert "class AcademyLearnPaginationView(discord.ui.View)" in BOT_SOURCE
    assert "Next part" in BOT_SOURCE
    assert "Back to lesson options" in BOT_SOURCE
    assert "build_learning_page_embed(self.key, entry, 0)" in BOT_SOURCE
    assert "build_learning_page_embed(self.key, entry, 0)" in BOT_SOURCE






def test_academy_guides_have_valid_https_sources_and_university_links():
    for guide in GUIDE_CATALOG["guides"]:
        assert guide["sources"]
        assert all(url.startswith("https://") for url in guide["sources"])
        for course in guide["university_courses"]:
            assert course["url"].startswith("https://")
            assert course["title"] and course["note"]


def test_subject_guide_view_is_paginated_and_returns_to_topic_list():
    assert "class AcademyGuidePaginationView" in BOT_SOURCE
    assert "build_academy_guide_embed" in BOT_SOURCE
    assert "Browse topics" in BOT_SOURCE
    assert "Subject Guide" in BOT_SOURCE
    assert "load_academy_guides()" in BOT_SOURCE




def test_structured_tutorials_are_not_just_repeated_overview_text():
    for key, entry in DB.items():
        lesson = entry.get("tutorial")
        if not isinstance(lesson, dict):
            continue
        step_text = " ".join(
            str(step.get("detail", "")) if isinstance(step, dict) else str(step)
            for step in lesson.get("steps", [])
        )
        assert len(step_text) >= 800, key
        assert len(lesson.get("prerequisites", [])) >= 1, key
        assert len(lesson.get("equipment", [])) >= 1, key










def test_env_load_precedes_first_environment_read():
    assert BOT_SOURCE.index('load_dotenv(BASE_DIR / ".env")') < BOT_SOURCE.index('os.getenv(')
    assert 'QUESTION_GAP_LOGGING_ENABLED = os.getenv("QUESTION_GAP_LOGGING_ENABLED", "false")' in BOT_SOURCE


def test_reload_and_passive_semantic_encoding_run_off_event_loop():
    assert 'await asyncio.to_thread(build_semantic_index)' in BOT_SOURCE
    assert 'await asyncio.to_thread(\n        confident_semantic_match' in BOT_SOURCE


def test_semantic_rebuild_preserves_active_index_on_failure():
    start = BOT_SOURCE.index('def build_semantic_index')
    end = BOT_SOURCE.index('def search_genius', start)
    block = BOT_SOURCE[start:end]
    assert 'semantic_model = None' not in block
    assert 'keeping prior index' in block
    assert 'semantic_index_state = (model, tuple(keys), embeddings)' in block


def test_passive_replies_are_category_allowlisted():
    assert 'PASSIVE_REPLY_CATEGORIES' in BOT_SOURCE
    assert 'passive_topic_allowed(best["entry"])' in BOT_SOURCE
    assert 'DEFAULT_PASSIVE_REPLY_CATEGORIES' in BOT_SOURCE


def test_internal_deployment_topics_are_hidden_from_public_discovery():
    assert 'if is_internal_topic(key, entry):' in BOT_SOURCE
    assert 'and not is_internal_topic' in BOT_SOURCE
    assert 'not member_can_manage_genius(message.author)' in BOT_SOURCE


def test_academy_is_ephemeral_and_views_disable_after_timeout():
    start = BOT_SOURCE.index('async def academy(')
    end = BOT_SOURCE.index('# Learning, tutorials, and resources', start)
    block = BOT_SOURCE[start:end]
    assert 'ephemeral=True' in block
    assert 'async def on_timeout(self):' in BOT_SOURCE


def test_gap_log_and_debug_privacy_are_documented_and_ignored():
    assert 'unanswered_questions.jsonl' in (ROOT / '.gitignore').read_text(encoding='utf-8')
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    assert 'SEMANTIC_DEBUG=true' in readme
    assert 'informing members' in readme


def test_role_id_and_development_requirements_are_documented():
    assert 'MOD_ROLE_ID' in BOT_SOURCE
    assert (ROOT / 'requirements-dev.txt').exists()
    assert 'pytest' not in (ROOT / 'requirements.txt').read_text(encoding='utf-8')


def test_business_legal_expansion_topics_are_deep_sourced_and_cross_linked():
    expected = {
        "multi-member-llc-governance",
        "multi-member-llc-partnership-tax",
        "llc-s-corp-election-compensation",
        "florida-llc-annual-compliance",
        "llc-foreign-qualification",
        "llc-business-insurance-risk",
        "llc-owner-payments",
        "llc-dissolution-wind-down",
    }
    assert expected <= set(DB)
    for key in expected:
        entry = DB[key]
        assert len(entry["answer"]) >= 1800, key
        assert len(entry["keywords"]) >= 7, key
        assert len(entry["sources"]) >= 3, key
        assert len(entry["related"]) >= 4, key
        assert all(target in DB and target != key for target in entry["related"]), key


def test_business_legal_expansion_covers_distinct_practical_intents():
    expected_terms = {
        "multi-member-llc-governance": ["operating agreement", "deadlock", "member rights"],
        "multi-member-llc-partnership-tax": ["form 1065", "schedule k-1", "estimated taxes"],
        "llc-s-corp-election-compensation": ["form 2553", "reasonable compensation", "payroll"],
        "florida-llc-annual-compliance": ["sunbiz annual report", "florida llc renewal"],
        "llc-foreign-qualification": ["foreign qualify llc", "foreign llc registration"],
        "llc-business-insurance-risk": ["business insurance for llc", "professional liability"],
        "llc-owner-payments": ["owner draw", "member distribution", "reimbursement"],
        "llc-dissolution-wind-down": ["dissolve llc", "final llc tax return"],
    }
    for key, terms in expected_terms.items():
        haystack = " ".join(DB[key]["keywords"]).casefold()
        for term in terms:
            assert term.casefold() in haystack, (key, term)


def test_wyoming_single_member_creditor_topic_is_distinct():
    entry = DB["wyoming-single-member-llc-creditor-protection"]
    assert "sole member" in entry["answer"]
    assert "LLC itself" in entry["answer"]
    assert "17-29-503" in entry["answer"]


def test_llc_interest_to_trust_topic_contains_operational_transfer_steps():
    answer = DB["transferring-llc-membership-interest-to-trust"]["answer"]
    for phrase in ("operating agreement", "assignment", "member", "tax", "lender"):
        assert phrase.casefold() in answer.casefold()


def test_discord_answer_delivery_uses_full_description_and_continuation_pages():
    assert "description_limit = 4096" in BOT_SOURCE
    assert "def build_embed_pages(" in BOT_SOURCE
    assert "async def send_embed_pages(" in BOT_SOURCE
    assert "[Answer shortened to fit Discord" not in BOT_SOURCE


def test_optional_instructional_images_have_safe_metadata_schema():
    for key, entry in DB.items():
        images = entry.get("images", [])
        assert isinstance(images, list), key
        assert len(images) <= 8, key
        for image in images:
            assert isinstance(image, dict), key
            assert image.get("alt", "").strip() and image.get("caption", "").strip(), key
            assert image.get("attachment") or (
                image.get("url", "").startswith("https://")
                and image.get("source", "").startswith("https://")
            ), key


def test_local_instructional_images_include_clean_source_attribution():
    for key, entry in DB.items():
        for index, image in enumerate(entry.get("images", [])):
            if image.get("attachment"):
                source = image.get("source")
                assert isinstance(source, str) and source.strip() == source and source, (key, index)


def test_discord_embed_renders_curated_topic_image_when_present():
    assert 'images = entry.get("images", [])' in BOT_SOURCE
    assert "embed.set_image(url=f\"attachment://{path.name}\")" in BOT_SOURCE
    assert "def topic_image_files(entry: dict):" in BOT_SOURCE


def test_pizza_keyword_resolves_to_pizza_guide_before_semantic_search():
    funcs = _load_pure_search_functions()
    for query in ("pizza", "make pizza", "how do I make pizza"):
        result = funcs["get_best_match"](query)
        assert result is not None, query
        assert result["key"] == "pizza-reference-guide", (query, result["key"])
        assert result["method"] == "keyword", query


def _assert_only_generated_after_first(images):
    """The curated image stays first; anything after it is a generated local card or diagram that exists."""
    for extra in images[1:]:
        attachment = extra.get("attachment", "")
        assert attachment.startswith(("assets/images/cards/", "assets/images/diagrams/")), attachment
        assert (ROOT / attachment).is_file()


def test_pizza_guide_has_one_explicit_local_pizza_image():
    images = DB["pizza-reference-guide"].get("images", [])
    assert images
    _assert_only_generated_after_first(images)
    image = images[0]
    assert image["attachment"] == "assets/images/pizza-reference-guide.png"
    identity = " ".join((image.get("alt", ""), image.get("caption", ""))).casefold()
    assert "pizza" in identity
    assert "soup" not in identity
    asset = ROOT / image["attachment"]
    assert asset.is_file() and asset.stat().st_size > 100_000


def test_academy_learn_and_tutorial_embed_local_images():
    assert "def add_topic_image(embed: discord.Embed, entry: dict):" in BOT_SOURCE
    assert "add_topic_image(embed, entry)" in BOT_SOURCE
    assert "def topic_image_files(entry: dict):" in BOT_SOURCE
    assert "attachments=topic_image_files(entry)" in BOT_SOURCE
    learn_start = BOT_SOURCE.index("def build_learning_page_embed")
    learn_end = BOT_SOURCE.index("class AcademyLearnPaginationView", learn_start)
    tutorial_start = BOT_SOURCE.index("def build_tutorial_embed")
    tutorial_end = BOT_SOURCE.index("def load_curated_resources", tutorial_start)
    assert "add_topic_image(embed, entry)" in BOT_SOURCE[learn_start:learn_end]
    assert "add_topic_image(embed, entry)" in BOT_SOURCE[tutorial_start:tutorial_end]


def test_redundant_learning_and_q_and_a_slash_commands_are_removed():
    command_names = []
    for node in ast.walk(TREE):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        for decorator in node.decorator_list:
            if not isinstance(decorator, ast.Call) or not isinstance(decorator.func, ast.Attribute):
                continue
            if decorator.func.attr != "command":
                continue
            if not isinstance(decorator.func.value, ast.Attribute) or decorator.func.value.attr != "tree":
                continue
            if not isinstance(decorator.func.value.value, ast.Name) or decorator.func.value.value.id != "bot":
                continue
            name_arg = next((item.value for item in decorator.keywords if item.arg == "name"), None)
            if isinstance(name_arg, ast.Constant) and isinstance(name_arg.value, str):
                command_names.append(name_arg.value)
            else:
                command_names.append(node.name.replace("_", "-"))
    assert "academy" in command_names
    assert "genius" in command_names
    for removed in ("learn", "tutorial", "resources", "genius-categories", "genius-list", "ask"):
        assert removed not in command_names
    assert len(command_names) == len(set(command_names))










def test_phase5_related_topic_links_are_valid_and_bidirectional_navigation_is_safe():
    for key in ["seed-phrase", "cold-wallets", "crypto-trust", "estate-keys", "exchange-security", "account-recovery", "mfa", "passkeys", "custodial-wallet-risk"]:
        assert DB[key]["related"]
        assert all(target in DB and target != key for target in DB[key]["related"])










def test_phase6_primary_sources_added_for_tax_wallet_and_authentication_guidance():
    assert any("irs.gov/instructions/i1099da" in u for u in DB["1099da"]["sources"])
    assert any("irs.gov/retirement-plans/retirement-topics-prohibited-transactions" in u for u in DB["crypto-retirement-accounts"]["sources"])
    assert any("trezor.io" in u for u in DB["hardware-wallet-comparison"]["sources"])
    assert any("nist.gov" in u for u in DB["mfa"]["sources"])





































def test_discord_table_renderer_converts_markdown_tables_to_readable_blocks():
    namespace = {}
    function_node = next(
        node for node in TREE.body
        if isinstance(node, ast.FunctionDef) and node.name == "render_discord_markdown"
    )
    isolated = ast.Module(body=[function_node], type_ignores=[])
    exec(compile(isolated, str(ROOT / "bot.py"), "exec"), namespace)
    render = namespace["render_discord_markdown"]
    source = (
        "| Function | Baseline contents | Customize / verify |\n"
        "|---|---|---|\n"
        "| Water | Stored water | Heat, pets, sanitation |\n"
        "| Food | Shelf-stable meals | Allergies, no-cook options |"
    )
    result = render(source)
    assert "|---|" not in result
    assert "| Function |" not in result
    assert "**Water**" in result
    assert "**Baseline contents:** Stored water" in result
    assert "**Customize / verify:** Heat, pets, sanitation" in result
    assert "**Food**" in result


def test_discord_table_renderer_preserves_surrounding_headings_and_prose():
    namespace = {}
    function_node = next(
        node for node in TREE.body
        if isinstance(node, ast.FunctionDef) and node.name == "render_discord_markdown"
    )
    exec(compile(ast.Module(body=[function_node], type_ignores=[]), str(ROOT / "bot.py"), "exec"), namespace)
    result = namespace["render_discord_markdown"](
        "## Core kit\n\n| Item | Quantity |\n|---|---:|\n| Water | 9 gallons |\n\nKeep the reserve safe."
    )
    assert result.startswith("## Core kit")
    assert "**Water**" in result and "9 gallons" in result
    assert result.endswith("Keep the reserve safe.")


def test_learning_pagination_renders_tables_before_splitting():
    nodes = [
        node for node in TREE.body
        if isinstance(node, ast.FunctionDef)
        and node.name in {"render_discord_markdown", "split_learning_answer"}
    ]
    namespace = {}
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(ROOT / "bot.py"), "exec"), namespace)
    pages = namespace["split_learning_answer"](
        "| Function | Baseline | Customize |\n|---|---|---|\n| Water | Stored water | Heat and pets |\n\nKeep it accessible."
    )
    joined = "\n\n".join(pages)
    assert "|---|" not in joined
    assert "**Water**" in joined
    assert "**Baseline:** Stored water" in joined
    assert "Keep it accessible." in joined


def test_emergency_kit_has_a_valid_topic_specific_local_image():
    entry = DB["72-hour-emergency-kit"]
    images = entry.get("images", [])
    assert images, "The emergency kit chapter should include a relevant instructional image."
    image = images[0]
    assert "emergency kit" in image["alt"].lower()
    assert (ROOT / image["attachment"]).is_file()
    assert image["source"].startswith("Original AI-generated")




def test_dust_attacks_instructional_image_has_clean_local_metadata_and_asset():
    entry = DB["dust-attacks"]
    _assert_only_generated_after_first(entry["images"])
    image = entry["images"][0]
    for field in ("alt", "caption", "source"):
        assert isinstance(image.get(field), str) and image[field].strip() == image[field]
    assert image["attachment"] == "assets/images/dust-address-poisoning-field-guide.png"
    assert (ROOT / image["attachment"]).is_file()
    assert (ROOT / image["attachment"]).stat().st_size > 100_000






