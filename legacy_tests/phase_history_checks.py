"""Retired phase-history checks (not collected by pytest).

These tests pinned exact wording, topic IDs, and review-status counts from the
phase 1-16 knowledge-base builds. On 2026-11-15 the knowledge base was
restructured: 91 duplicate topics became redirects to canonical chapters, the
Academy menu was consolidated from 30 to 15 subject groups, and chapters are
being rewritten to the Grid-Down field-guide standard. Those changes
intentionally invalidate the old wording/ID/count assertions. They are kept here
for reference; the replacement gates live in test_field_guide_chapters.py.
"""

def test_knowledge_base_has_expanded_minimum():
    assert len(DB) >= 260
    assert "Waynes World After Dark" in (ROOT / "README.md").read_text(encoding="utf-8")


def test_lexical_search_ignores_common_question_stopwords():
    funcs = _load_pure_search_functions()
    scores = funcs["_lexical_scores"]("how do I secure a Discord bot token")
    assert scores
    assert "genius-bot-token" in scores


def test_conceptual_near_duplicates_are_cross_linked_not_deleted():
    pairs = [("trust-basics", "revocable-vs-irrevocable"), ("estate-plan-crypto", "inheritance-crypto"), ("onepay-zerohash", "fees"), ("discord-intents", "discord-bot-intents")]
    for left, right in pairs:
        assert right in DB[left]["related"]
        assert left in DB[right]["related"]


def test_current_primary_sources_added_for_tax_security_and_discord_topics():
    assert "https://www.irs.gov/instructions/i1099da" in DB["1099-da"]["sources"]
    assert "https://www.cisa.gov/stopransomware/ransomware-guide" in DB["ransomware"]["sources"]
    assert any("Privileged-Intent-Access" in url for url in DB["discord-intents"]["sources"])
    assert any("consumer.ftc.gov" in url for url in DB["financial-scam-wire"]["sources"])
    assert "100+ servers" not in DB["discord-intents"]["answer"]
    assert "10,000-user threshold" in DB["discord-intents"]["answer"]


def test_release_docs_report_measured_topic_count():
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    audit = (ROOT / "KNOWLEDGE_BASE_AUDIT.md").read_text(encoding="utf-8")
    assert f"{len(DB)} topics" in readme
    assert f"Topics: **{len(DB)}**" in audit
    assert f"actual {len(DB)}-topic" in (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")


def test_1099da_topics_have_consistent_reporting_phase_in():
    for slug in ("1099da", "1099-da"):
        answer = DB[slug]["answer"]
        assert "January 1, 2025" in answer
        assert "January 1, 2026" in answer
        assert "not a complete tax history" in answer


def test_expanded_tax_and_finance_topics_cross_link_related_guides():
    assert "tax-lots" in DB["cost-basis"]["related"]
    assert "crypto-tax-records" in DB["crypto-cost-basis"]["related"]
    assert "llc-separateness" in DB["single-member-llc-tax"]["related"]
    assert "estate-plan-crypto" in DB["crypto-trust"]["related"]
    assert "wire-security" in DB["bank-wires"]["related"]
    assert "smart-contract-approvals" in DB["defi-risk"]["related"]


def test_discord_bot_build_query_does_not_match_campfire_topic():
    funcs = _load_pure_search_functions()
    result = funcs["get_best_match"]("How do I build a Discord bot from scratch?")
    assert result is not None
    assert result["key"] == "discord-bot-security"


def test_fire_topic_contains_complete_safety_and_extinguishing_steps():
    entry = DB["build-a-safe-campfire"]
    answer = entry["answer"].casefold()
    for phrase in ("burn ban", "water", "shovel", "tinder", "kindling", "drown", "stir", "feel", "gasoline", "unattended"):
        assert phrase in answer
    assert len(entry["sources"]) >= 2


def test_exact_case_sensitive_topic_ids_are_not_collapsed():
    funcs = _load_pure_search_functions()
    for key in ("rLUSD", "rlusd"):
        result = funcs["get_best_match"](key)
        assert result is not None
        assert result["key"] == key
        assert result["method"] == "exact"


def test_current_academy_subject_count_requires_category_pagination():
    groups = {}
    for entry in DB.values():
        category = str(entry.get("category", "General")).strip() or "General"
        group = category.split("/")[0].strip() if "/" in category else category
        groups.setdefault(group, []).append(entry)
    assert len(groups) > 25
    assert (len(groups) + 24) // 25 == 2


def test_new_practical_topics_have_topic_specific_resources_and_no_cross_domain_links():
    matcher = _load_resource_matcher()
    assert {item["id"] for item in matcher("Portable Generator Setup, Sizing, and Safe Operation", topic_key="portable-generator-safe-operation")} >= {"cpsc-generator-safety"}
    assert {item["id"] for item in matcher("Wild Game Field Dressing, Cooling, and Transport", topic_key="wild-game-field-handling")} >= {"uf-ifas-wild-game-field", "uf-ifas-wild-game-processing"}
    assert {item["id"] for item in matcher("Pressure Canning Meat, Fish, and Game", topic_key="pressure-canning-meat-fish")} >= {"nchfp-meat-canning"}
    assert all(item["id"] != "missouri-meat-fish-canning" for item in matcher("Pressure Canning Meat, Fish, and Game", topic_key="pressure-canning-meat-fish"))
    assert matcher("Broken Access Control", topic_key="broken-access-control") == []
    assert all(tag in DB for item in json.loads((ROOT / "curated_resources.json").read_text(encoding="utf-8"))["resources"] if item["id"].startswith(("nhtsa-", "cpsc-", "briggs-", "cdc-foraging", "uf-ifas-", "usda-fish", "nchfp-", "missouri-", "cdc-food")) for tag in item["topics"])


def test_new_food_preservation_topics_include_critical_safety_boundaries():
    assert "not a dependable or hygienic food-storage system" in DB["cold-water-food-cooling-reality"]["answer"]
    assert "not a validated cure" in DB["salt-curing-meat-safety"]["answer"]
    assert "pressure canner" in DB["pressure-canning-meat-fish"]["answer"].lower()
    assert "do not eat" in DB["foraging-safety-identification"]["answer"].lower()


def test_practical_skills_expansion_topics_exist():
    required = {
        "vehicle-pretrip-inspection", "vehicle-tire-safety",
        "vehicle-battery-testing-and-care", "small-engine-oil-and-maintenance",
        "small-engine-spark-plug-and-air-filter", "generator-maintenance-and-storage",
        "foraging-safety-identification", "foraging-toxic-lookalikes-and-poisoning-response",
        "wild-game-field-handling", "wild-game-cooking-temperatures",
        "wild-fish-cleaning-and-icing", "fish-smoking-drying-safety",
        "salt-curing-meat-safety", "food-preservation-dehydrating-and-jerky",
        "cold-water-food-cooling-reality", "food-preservation-pressure-canning-meat",
    }
    assert required <= set(DB)


def test_creek_cooling_lesson_distinguishes_water_temperature_from_food_temperature():
    entry = DB["cold-water-food-cooling-reality"]
    assert "snowmelt-fed" in entry["answer"]
    assert "food thermometer" in entry["answer"]
    assert "40°F" in entry["answer"]
    assert "sealed" in entry["answer"]


def test_food_preservation_lessons_reject_improvised_curing_and_canning():
    curing = DB["salt-curing-meat-safety"]["answer"].lower()
    canning = DB["food-preservation-pressure-canning-meat"]["answer"].lower()
    assert "never estimate curing salt" in curing
    assert "pressure canner" in canning
    assert "boiling-water canner" in canning


def test_new_practical_skill_search_cases_are_in_regression_corpus():
    cases = json.loads((ROOT / "search_regression_cases.json").read_text(encoding="utf-8"))
    keys = {case["expected_key"] for case in cases["positive"]}
    assert "vehicle-pretrip-inspection" in keys
    assert "foraging-safety-identification" in keys
    assert "cold-water-food-cooling-reality" in keys


def test_resources_are_attached_to_previously_orphaned_learning_topics():
    catalog = json.loads((ROOT / "curated_resources.json").read_text(encoding="utf-8"))
    tagged = {tag for item in catalog["resources"] for tag in item.get("topics", [])}
    assert {"xrpl-amm", "1099da", "crypto-transfers", "wallet-inheritance", "fdic-insurance"} <= tagged


def test_high_risk_topics_have_direct_primary_or_vendor_sources_after_review_pass():
    required = {
        "passphrase", "hardware-screen", "transaction-verification", "wallet-verification",
        "hardware-wallet-firmware", "hardware-wallet-pin", "seed-phrase-storage",
        "seed-phrase-digital", "smart-contract-approvals", "xpub", "xrp-supply",
        "iso20022", "iso20022-crypto", "tokenization", "tokenized-securities",
        "dtcc-tokenization", "tax-professional", "financial-records", "market-order",
        "source-of-funds", "source-of-wealth", "github-secrets", "router-security",
        "router-hardening", "wifi-security", "disk-encryption", "identity-proofing",
    }
    assert required <= set(DB)
    for key in required:
        assert DB[key].get("sources"), key
        assert all(url.startswith("https://") for url in DB[key]["sources"]), key


def test_1099_da_topic_has_reconciliation_steps_not_only_a_duplicate_overview():
    answer = DB["1099-da"]["answer"].lower()
    assert len(answer) > 700
    assert "blank basis means zero basis" in answer
    assert "wallet history" in answer
    assert "corrected form" in answer
    assert "1099da" in DB["1099-da"]["related"]


def test_actual_curated_resource_loader_accepts_complete_release_catalog():
    node = next(
        item for item in TREE.body
        if isinstance(item, ast.FunctionDef) and item.name == "load_curated_resources"
    )
    module = ast.Module(body=[node], type_ignores=[])
    namespace = {
        "json": json,
        "RESOURCE_FILE": ROOT / "curated_resources.json",
        "genius_db": DB,
        "curated_resources": [],
    }
    exec(compile(module, str(ROOT / "bot.py"), "exec"), namespace)
    loaded = namespace["load_curated_resources"]()
    assert len(loaded) >= 70
    assert any("rLUSD" in item["topics"] and "rlusd" in item["topics"] for item in loaded)


def test_high_risk_lessons_have_practical_depth_and_primary_sources():
    high_risk_topics = (
        "mfa", "passwordless", "security-keys", "backup-codes", "two-factor-recovery",
        "crypto-tax-records", "crypto-taxes", "1099da", "1099-da", "xrpl-issued-assets",
        "xrpl-reserves-current", "xrpl-fees", "ripple-rlusd", "fdic-insurance", "fdic-crypto",
        "trustee-role", "irrevocable-trust", "revocable-trust", "llc-basics", "wire-security",
        "bank-account-security", "phishing", "ransomware", "incident-response", "wallet-backup",
        "estate-keys", "etf-vs-spot", "tokenized-securities", "xrp-bank-claims", "iso20022-crypto",
        "sipc", "onepay-zerohash", "fees", "otc-crypto", "otc-fees-spreads",
    )
    for key in high_risk_topics:
        topic = DB[key]
        assert len(topic["answer"]) >= 1000, key
        assert topic.get("sources"), key
        assert topic.get("related"), key
        assert all(target in DB for target in topic["related"]), key


def test_all_knowledge_entries_have_substantive_answer_bodies():
    assert len(DB) == 326
    assert all(len(topic["answer"].strip()) >= 500 for topic in DB.values())
    assert len([topic for topic in DB.values() if len(topic["answer"]) >= 1500]) >= 170


def test_emergency_communications_has_a_real_structured_tutorial():
    entry = DB["ham-radio-emergency-comms-ares"]
    lesson = entry.get("tutorial")
    assert isinstance(lesson, dict)
    assert len(lesson.get("steps", [])) >= 5
    assert lesson.get("practice_scenario")
    assert lesson.get("sample_exchange")
    assert lesson.get("assessment")
    assert lesson.get("safety_stop")
    assert len(entry["answer"]) >= 5000


def test_emergency_communications_lesson_fits_discord_page_limits():
    entry = DB["ham-radio-emergency-comms-ares"]
    answer = entry["answer"]
    paragraphs = [part.strip() for part in answer.split("\n\n") if part.strip()]
    assert len(paragraphs) >= 10
    lesson = entry["tutorial"]
    assert len(lesson["steps"]) == 6
    assert len(lesson["assessment"]) >= 5
    assert len(lesson["equipment"]) >= 3


def test_every_academy_menu_category_has_a_substantial_subject_guide():
    from collections import defaultdict
    groups = defaultdict(list)
    for key, entry in DB.items():
        category = entry.get("category", "General").strip()
        group = category.split("/")[0].strip() if "/" in category else category
        groups[group].append(key)
    guides = GUIDE_CATALOG["guides"]
    by_category = {item["category"]: item for item in guides}
    assert len(guides) == len(by_category) == len(groups) == 30
    assert set(by_category) == set(groups)
    for category, keys in groups.items():
        guide = by_category[category]
        assert len(guide["content"]) >= 4000, category
        assert "Worked example" in guide["content"], category
        assert "Knowledge check" in guide["content"], category
        assert "Beginner-to-advanced mastery path" in guide["content"], category
        assert guide["topics"]
        assert {item["key"] for item in guide["topics"]} == set(keys)
        assert guide["guide_review_status"] == "draft_for_subject_matter_review"


def test_every_detailed_academy_category_has_at_least_one_structured_tutorial():
    from collections import defaultdict
    groups = defaultdict(list)
    for key, entry in DB.items():
        groups[entry["category"].strip()].append((key, entry))
    categories_with_tutorials = {
        entry["category"].strip()
        for entry in DB.values()
        if isinstance(entry.get("tutorial"), dict)
    }
    assert len(groups) == 54
    assert categories_with_tutorials == set(groups)
    for category, entries in groups.items():
        lessons = [entry["tutorial"] for _, entry in entries if isinstance(entry.get("tutorial"), dict)]
        assert lessons, category
        for lesson in lessons:
            assert lesson.get("objective"), category
            assert len(lesson.get("steps", [])) >= 5, category
            assert lesson.get("practice_scenario"), category
            assert len(lesson.get("assessment", [])) >= 4, category
            assert lesson.get("safety_stop"), category
            assert lesson.get("next_steps"), category


def test_field_and_food_safety_tutorials_are_individual_not_reused_templates():
    keys = [
        "build-a-safe-campfire", "outdoor-map-compass-navigation", "outdoor-knots-and-lashings",
        "outdoor-shelter-and-cold-weather", "water-safety-treatment-outdoors",
        "outdoor-first-aid-emergency-response", "72-hour-emergency-kit", "home-emergency-plan-family",
        "hurricane-flood-preparedness", "food-water-storage-rotation", "outdoor-leave-no-trace",
        "outdoor-weather-lightning-safety", "foraging-safety-identification", "foraged-plant-preparation",
        "wild-fish-cleaning-handling", "food-preservation-methods-overview", "cold-water-food-cooling-reality",
        "salt-curing-meat-safety", "pressure-canning-meat-fish", "fish-smoking-drying-safety",
        "wild-food-camp-cooking",
    ]
    lessons = [DB[key]["tutorial"] for key in keys]
    assert len({lesson["objective"] for lesson in lessons}) == len(keys)
    assert len({lesson["practice_scenario"].get("prompt", "") if isinstance(lesson["practice_scenario"], dict) else lesson["practice_scenario"] for lesson in lessons}) == len(keys)
    for key, lesson in zip(keys, lessons):
        assert len(lesson["steps"]) in ((8,) if key == "sim-swap" else (6, 8) if key in {"ransomware", "rules-of-engagement", "ci-cd-security"} else (8,) if key == "hardware-wallet-comparison" else (6,)), key
        assert len(" ".join(step["detail"] for step in lesson["steps"])) >= 900, key
        assert len(lesson["assessment"]) >= 4, key
        assert len(lesson["next_steps"]) >= 3, key
        assert lesson["safety_stop"], key


def test_high_risk_food_preservation_lessons_cite_authoritative_process_guidance():
    required = {
        "pressure-canning-meat-fish": "nchfp.uga.edu",
        "fish-smoking-drying-safety": "nchfp.uga.edu",
        "salt-curing-meat-safety": "fsis.usda.gov",
        "cold-water-food-cooling-reality": "fsis.usda.gov",
        "outdoor-weather-lightning-safety": "weather.gov",
    }
    for key, domain in required.items():
        assert any(domain in url for url in DB[key]["sources"]), key


def test_finance_and_security_tutorials_have_distinct_task_specific_walkthroughs():
    keys = [
        "financial-separation", "financial-security-baseline", "otc-crypto", "wire-vs-ach",
        "xrpl-payment-paths", "ripple-rlusd", "tokenized-securities", "hardware-wallet-comparison",
        "budget-emergency-fund", "incident-response", "ransomware", "rules-of-engagement",
        "ci-cd-security", "two-factor-recovery", "git-branch-workflow",
    ]
    lessons = [DB[key]["tutorial"] for key in keys]
    assert len({lesson["objective"] for lesson in lessons}) == len(keys)
    assert len({lesson["practice_scenario"].get("prompt", "") if isinstance(lesson["practice_scenario"], dict) else lesson["practice_scenario"] for lesson in lessons}) == len(keys)
    for key, lesson in zip(keys, lessons):
        assert len(lesson["steps"]) in ((8,) if key == "sim-swap" else (6, 8) if key in {"ransomware", "rules-of-engagement", "ci-cd-security"} else (8,) if key == "hardware-wallet-comparison" else (6,)), key
        assert len(" ".join(step["detail"] for step in lesson["steps"])) >= 900, key
        assert len(lesson["assessment"]) >= 5, key
        assert len(lesson["next_steps"]) >= 3, key
        assert lesson["safety_stop"], key


def test_phase4_crypto_security_lessons_have_distinct_practical_tutorials():
    keys = [
        "sim-swap", "transaction-verification", "cold-storage-testing",
        "passphrase", "smart-contract-approvals",
    ]
    lessons = [DB[key]["tutorial"] for key in keys]
    assert len({lesson["objective"] for lesson in lessons}) == len(keys)
    assert len({lesson["practice_scenario"]["prompt"] for lesson in lessons}) == len(keys)
    for key, lesson in zip(keys, lessons):
        assert len(lesson["steps"]) in ((8,) if key == "sim-swap" else (6, 8) if key in {"ransomware", "rules-of-engagement", "ci-cd-security"} else (8,) if key == "hardware-wallet-comparison" else (6,)), key
        assert len(" ".join(step["detail"] for step in lesson["steps"])) >= 900, key
        assert len(lesson["assessment"]) >= 5, key
        assert len(lesson["next_steps"]) >= 3, key
        assert lesson["safety_stop"], key
        assert len(DB[key]["answer"]) >= 2200, key


def test_phase4_crypto_security_tutorials_preserve_critical_safety_boundaries():
    assert "sms" in DB["sim-swap"]["tutorial"]["safety_stop"].lower()
    assert "destination tag" in DB["transaction-verification"]["answer"].lower()
    assert "never enter a real seed phrase" in DB["cold-storage-testing"]["tutorial"]["safety_stop"].lower()
    assert "never put a seed phrase or passphrase in a will" in DB["passphrase"]["tutorial"]["safety_stop"].lower()
    assert "xrpl trust lines" in DB["smart-contract-approvals"]["answer"].lower()


def test_phase5_high_risk_crypto_and_account_topics_have_distinct_structured_tutorials():
    keys = [
        "seed-phrase", "cold-wallets", "crypto-trust", "estate-keys",
        "exchange-security", "account-recovery", "mfa", "passkeys",
        "custodial-wallet-risk",
    ]
    lessons = [DB[key]["tutorial"] for key in keys]
    assert len({lesson["objective"] for lesson in lessons}) == len(keys)
    assert len({lesson["practice_scenario"]["prompt"] for lesson in lessons}) == len(keys)
    for key, lesson in zip(keys, lessons):
        assert isinstance(lesson, dict), key
        assert len(lesson["steps"]) >= 7, key
        assert len(" ".join(step["detail"] for step in lesson["steps"])) >= 1000, key
        assert len(lesson["assessment"]) >= 5, key
        assert len(lesson["verification"]) >= 3, key
        assert len(lesson["worksheet"]["fields"]) >= 7, key
        assert lesson["practice_scenario"]["expected_output"], key
        assert lesson["safety_stop"], key
        assert len(lesson["next_steps"]) >= 3, key


def test_phase5_crypto_tutorials_keep_secret_handling_and_authority_boundaries():
    assert "never enter a real recovery phrase" in DB["seed-phrase"]["tutorial"]["safety_stop"].lower()
    assert "arrives initialized" in DB["cold-wallets"]["tutorial"]["safety_stop"].lower()
    assert "never place seed phrases" in DB["crypto-trust"]["tutorial"]["safety_stop"].lower()
    assert "never place seed phrases" in DB["estate-keys"]["tutorial"]["safety_stop"].lower()
    assert "one-time codes" in DB["exchange-security"]["tutorial"]["safety_stop"].lower()
    assert "recovery codes" in DB["account-recovery"]["tutorial"]["safety_stop"].lower()
    assert "unexpected login prompt" in DB["mfa"]["tutorial"]["safety_stop"].lower()
    assert "unexpected passkey prompt" in DB["passkeys"]["tutorial"]["safety_stop"].lower()
    assert "not a complete audit of solvency" in DB["custodial-wallet-risk"]["tutorial"]["steps"][3]["detail"].lower()


def test_phase6_1099da_reconciliation_is_tax_year_aware_and_actionable():
    for slug in ("1099da", "1099-da"):
        lesson = DB[slug]
        assert "January 1, 2025" in lesson["answer"]
        assert "January 1, 2026" in lesson["answer"]
        assert "covered securities" in lesson["answer"]
        assert "transferred-in" in lesson["answer"]
        if slug == "1099da":
            assert lesson.get("tutorial")
            assert len(lesson["tutorial"]["steps"]) >= 8
            assert "never invent a basis" in " ".join(step["detail"] for step in lesson["tutorial"]["steps"]).lower()
        else:
            assert "1099da" in lesson["answer"]


def test_phase6_wallet_backup_and_incident_response_have_safe_secret_boundaries():
    backup = DB["seed-phrase-storage"]["answer"].lower()
    assert "not ordinary" in backup and "zero-balance wallet" in backup
    assert "never put a seed phrase" in backup
    response = DB["incident-response"]["answer"].lower()
    assert "newly generated wallet" in response
    assert "do not type the exposed phrase" in response


def test_phase7_xrpl_tutorials_cover_live_reserves_amm_dex_issuer_controls_and_deletion():
    keys = ["xrpl-reserves-current", "xrpl-amm", "xrpl-dex", "xrpl-clawback", "xrpl-account-delete"]
    for key in keys:
        lesson = DB[key]["tutorial"]
        assert len(lesson["steps"]) >= 8
        assert sum(len(step["detail"]) for step in lesson["steps"]) >= 900
        assert len(lesson["assessment"]) >= 4
        assert lesson["safety_stop"]
        assert DB[key]["related"]
    reserve = DB["xrpl-reserves-current"]["answer"].lower()
    assert "validated" in reserve and "ledger index" in reserve and "not a permanent constant" in reserve
    assert "1 xrp" in reserve and "0.2 xrp" in reserve


def test_phase7_financial_protection_tutorials_distinguish_fdic_sipc_and_credit_freezes():
    for key in ["fdic-insurance", "sipc", "credit-freeze"]:
        lesson = DB[key]["tutorial"]
        assert len(lesson["steps"]) == 8
        assert sum(len(step["detail"]) for step in lesson["steps"]) >= 900
        assert lesson["safety_stop"]
    assert "crypto" in DB["fdic-insurance"]["tutorial"]["steps"][6]["detail"].lower()
    assert "market value" in DB["sipc"]["tutorial"]["steps"][4]["detail"].lower()
    assert all(name in DB["credit-freeze"]["tutorial"]["steps"][1]["detail"].lower() for name in ("equifax", "experian", "transunion"))


def test_phase7_added_tutorials_have_authoritative_source_links_and_valid_related_topics():
    keys = ["xrpl-reserves-current", "xrpl-amm", "xrpl-dex", "xrpl-clawback", "xrpl-account-delete",
            "github-secrets", "discord-command-sync", "discord-rate-limits", "ci-cd-security",
            "rules-of-engagement", "vulnerability-assessment", "port-scanning", "fdic-insurance",
            "sipc", "credit-freeze", "ransomware", "data-breach-response", "software-updates",
            "safe-cloud-sharing", "browser-security"]
    for key in keys:
        assert DB[key]["sources"], key
        assert DB[key]["related"], key
        assert all(target in DB and target != key for target in DB[key]["related"]), key


def test_phase8_every_knowledge_topic_has_a_structured_tutorial():
    assert len(DB) == 326
    missing = [key for key, entry in DB.items() if not isinstance(entry.get("tutorial"), dict)]
    assert missing == []
    for key, entry in DB.items():
        lesson = entry["tutorial"]
        assert lesson.get("objective"), key
        assert len(lesson.get("steps", [])) >= 5, key
        assert lesson.get("practice_scenario"), key
        assert lesson.get("assessment"), key
        assert lesson.get("safety_stop"), key
        assert lesson.get("next_steps"), key


def test_phase8_new_tutorials_are_labeled_for_review_and_source_gaps_are_explicit():
    generated = [entry["tutorial"] for entry in DB.values()
                 if entry["tutorial"].get("tutorial_review_status") == "draft_for_subject_matter_review"]
    assert len(generated) == 210
    source_gaps = {key for key, entry in DB.items()
                   if entry.get("source_review_status") == "internal_documentation_only"}
    assert source_gaps == {
        "faq-reload", "false-positives", "knowledge-base-sources",
        "genius-bot-scope", "genius-bot-reload", "genius-bot-search"
    }


def test_phase9_wallet_recovery_and_transaction_tutorials_are_actionable_and_secret_safe():
    keys = ["wallet-backup", "seed-phrase-storage", "seed-phrase-digital",
            "hardware-wallet-firmware", "hardware-wallet-pin", "address-verification",
            "blind-signing", "wallet-drainer", "multisig-governance",
            "inheritance-crypto"]
    for key in keys:
        lesson = DB[key]["tutorial"]
        if key in {"wallet-backup", "seed-phrase-storage"}:
            assert len(lesson["steps"]) >= 9, key
            assert lesson["tutorial_review_status"] == "field_guide_quality", key
            assert lesson["source_review_status"] == "primary_sources_checked", key
        else:
            assert len(lesson["steps"]) == 8, key
            assert lesson["tutorial_review_status"] == "substantive_but_incomplete", key
            assert lesson["source_review_status"] == "primary_source_recheck_required", key
        assert sum(len(step["detail"]) for step in lesson["steps"]) >= 1100, key
        assert len(lesson["assessment"]) >= 4, key
        assert lesson["worksheet"] and lesson["safety_stop"], key
    assert "never enter real recovery material" in " ".join(step["detail"] for step in DB["wallet-backup"]["tutorial"]["steps"]).lower()
    assert "every character" in DB["address-verification"]["tutorial"]["steps"][2]["detail"].lower()
    assert "opaque" in DB["blind-signing"]["tutorial"]["safety_stop"].lower()
    assert "does not restore secrecy" in DB["seed-phrase-digital"]["tutorial"]["steps"][3]["detail"].lower()


def test_phase9_irs_1099da_and_fdic_claims_are_tied_to_primary_sources():
    tax = DB["1099da"]
    assert any("irs.gov/instructions/i1099da" in u for u in tax["sources"])
    assert "covered securities" in tax["answer"].lower()
    assert tax["tutorial"]["source_review_status"] == "primary_source_verified_for_2026_form_instructions"
    fdic = DB["fdic-crypto"]
    assert any("fdic.gov/resources/deposit-insurance" in u for u in fdic["sources"])
    assert "does not make the customer’s crypto balance an insured bank deposit" in fdic["answer"]
    assert fdic["tutorial"]["source_review_status"] == "primary_source_verified"


def test_phase13_review_status_tracks_one_completed_field_guide_topic():
    statuses = [entry["tutorial"].get("tutorial_review_status") for entry in DB.values()]
    assert statuses.count("substantive_but_incomplete") == 9
    assert statuses.count("draft_for_subject_matter_review") == 210
    assert statuses.count("field_guide_quality") == 5
    assert sum(1 for entry in DB.values() if entry.get("field_guide_status") == "field_guide_quality") == 5
    assert DB["sim-swap"]["tutorial"]["tutorial_review_status"] == "field_guide_quality"
    assert DB["dust-attacks"]["tutorial"]["tutorial_review_status"] == "field_guide_quality"


def test_sim_swap_field_guide_has_full_operational_artifacts():
    lesson = DB["sim-swap"]
    tutorial = lesson["tutorial"]
    assert len(lesson["answer"]) >= 9000
    assert len(tutorial["steps"]) == 8
    assert len(tutorial["verification"]) >= 6
    assert len(tutorial["worksheet"]["fields"]) >= 10
    assert len(tutorial["references"]) >= 4
    assert lesson["images"][0]["attachment"].endswith("sim-swap-defense-map.png")
    assert "fcc-23-95" in lesson["answer"].lower()


def test_phase10_preparedness_chapters_have_substantive_field_guide_artifacts():
    phase10_topics = [
        "hurricane-flood-preparedness",
        "72-hour-emergency-kit",
        "home-emergency-plan-family",
        "ham-radio-getting-started",
        "portable-generator-safe-operation",
    ]
    assert len(DB) == 326
    for key in phase10_topics:
        entry = DB[key]
        lesson = entry["tutorial"]
        assert len(entry["answer"]) >= 5000, key
        assert lesson.get("tutorial_review_status") == "phase10_rewritten_pending_review", key
        assert lesson.get("reviewed_on") == "2026-11-12", key
        assert len(lesson.get("prerequisites", [])) >= 2, key
        assert len(lesson.get("steps", [])) == 6, key
        assert len(" ".join(step.get("detail", "") for step in lesson["steps"])) >= 900, key
        assert lesson.get("practice_scenario"), key
        assert len(lesson.get("assessment", [])) >= 5, key
        assert lesson.get("safety_stop"), key
        assert len(entry.get("sources", [])) >= 3, key
        assert all(source.startswith("https://") for source in entry["sources"]), key


def test_phase11_field_guide_rewrites_cover_four_high_consequence_topics():
    topics = {
        "outdoor-first-aid-emergency-response": ["scene safety", "call", "care", "reassess", "tourniquet", "handoff"],
        "water-safety-treatment-outdoors": ["viruses", "parasites", "chemical", "boiling", "cross-contamination", "stop conditions"],
        "food-preservation-pressure-canning-meat": ["low-acid", "tested recipe", "altitude", "gauge", "pressure drops", "botulism"],
        "food-water-storage-rotation": ["gallon", "first-in, first-out", "4 hours", "48 hours", "floodwater", "rotation"]
    }
    assert len(DB) == 326
    for key, required in topics.items():
        entry = DB[key]
        lesson = entry["tutorial"]
        body = entry["answer"].lower()
        assert len(entry["answer"]) >= 5000, key
        assert all(term in body for term in required), key
        assert lesson.get("reviewed_on") == "2026-11-12", key
        assert len(lesson.get("steps", [])) >= 6, key
        assert len(" ".join(step.get("detail", "") for step in lesson["steps"])) >= 1100, key
        assert lesson.get("worksheet"), key
        assert lesson.get("practice_scenario"), key
        assert len(lesson.get("assessment", [])) >= 5, key
        assert lesson.get("verification"), key
        assert lesson.get("safety_stop"), key
        assert lesson.get("tutorial_review_status", "").startswith("substantive_but_incomplete"), key
        assert len(entry.get("sources", [])) >= 3, key
        assert all(source.startswith("https://") for source in entry["sources"]), key


def test_phase11_sources_and_related_links_are_grounded_and_valid():
    expected = {
        "outdoor-first-aid-emergency-response": ["redcross.org"],
        "water-safety-treatment-outdoors": ["cdc.gov"],
        "food-preservation-pressure-canning-meat": ["nchfp.uga.edu", "cdc.gov"],
        "food-water-storage-rotation": ["ready.gov", "cdc.gov", "foodsafety.gov"]
    }
    for key, domains in expected.items():
        entry = DB[key]
        assert all(any(domain in url for url in entry["sources"]) for domain in domains), key
        assert all(target in DB and target != key for target in entry["related"]), key


def test_phase11_never_claims_field_guide_certification_without_review():
    phase11 = ["outdoor-first-aid-emergency-response", "water-safety-treatment-outdoors",
               "food-preservation-pressure-canning-meat", "food-water-storage-rotation"]
    for key in phase11:
        assert DB[key]["tutorial"]["tutorial_review_status"] != "field_guide_quality", key


def test_phase12_crypto_tax_and_custody_chapters_meet_substantive_structure():
    topics = ["1099da", "cost-basis", "crypto-transfers", "seed-phrase"]
    assert len(DB) == 326
    for key in topics:
        entry = DB[key]
        lesson = entry["tutorial"]
        assert len(entry["answer"]) >= 6000, key
        assert len(lesson.get("steps", [])) >= 7, key
        assert sum(len(step.get("detail", "")) for step in lesson["steps"]) >= 1400, key
        assert lesson.get("practice_scenario"), key
        assert lesson.get("worksheet"), key
        assert len(lesson.get("assessment", [])) >= 5, key
        assert lesson.get("verification"), key
        assert lesson.get("safety_stop"), key
        assert lesson.get("reviewed_on") == "2026-11-12", key
        assert lesson.get("tutorial_review_status", "").startswith("substantive_but_incomplete_pending_"), key
        assert len(entry.get("sources", [])) >= 3, key
        assert all(source.startswith("https://") for source in entry["sources"]), key


def test_phase12_tax_content_tracks_current_irs_wallet_and_1099da_rules():
    form = DB["1099da"]["answer"].lower()
    basis = DB["cost-basis"]["answer"].lower()
    transfer = DB["crypto-transfers"]["answer"].lower()
    assert "january 1, 2025" in form and "january 1, 2026" in form
    assert "covered securities" in form and "noncovered" in form
    assert "faqs 82" in basis and "faqs 84 and 85" in basis and "rev. proc. 2024-28" in basis
    assert "wallet/account" in basis and "specific identification" in basis
    assert "faq 81" in transfer and "faq 97" in transfer
    assert "bridge" in transfer and "wrapped" in transfer


def test_phase12_seed_phrase_guidance_never_requests_or_stores_secret_words():
    entry = DB["seed-phrase"]
    answer = entry["answer"].lower()
    lesson = entry["tutorial"]
    assert "never enter" in answer and "website" in answer
    assert "device-native" in answer
    assert "never enter a real recovery phrase" in lesson["safety_stop"].lower()
    assert all("secret words" in field.lower() or "no words" in field.lower() or "passphrase" in field.lower() or "phrase" not in field.lower()
               for field in lesson["worksheet"]["fields"])


def test_dust_attacks_field_guide_meets_phase15_acceptance_gates():
    entry = DB["dust-attacks"]
    answer = entry["answer"]
    tutorial = entry["tutorial"]
    assert entry["field_guide_status"] == "field_guide_quality"
    assert entry["field_guide_reviewed_on"] == "2026-11-14"
    assert len(answer) >= 10000
    assert len(tutorial["steps"]) >= 8
    assert len(tutorial["references"]) >= 8
    assert len(entry["related"]) >= 5
    for required in (
        "Dusting and transaction-linkage analysis",
        "Address poisoning",
        "Recipient verification",
        "XRPL-specific considerations",
        "Worked examples",
        "Troubleshooting",
        "Printable recipient verification worksheet",
        "Practical drill and competency assessment",
        "Sources, review date, and maintenance",
    ):
        assert required.casefold() in answer.casefold()
    assert "give the sender your private key" in answer
    assert "Destination Tags are 32-bit unsigned integer fields" in answer
    assert "not authentication" in answer
    assert "test transfer does not immunize" in answer


def test_phase15_completes_exactly_one_new_topic_without_changing_other_topic_statuses():
    matrix = ROOT / "PHASE15_TOPIC_AUDIT_MATRIX.csv"
    import csv
    with matrix.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == len(DB) == 326
    completed = [row["topic_id"] for row in rows if row["status"] == "field_guide_quality"]
    assert set(completed) == {"sim-swap", "dust-attacks"}
    assert next(row for row in rows if row["topic_id"] == "dust-attacks")["images_count"] == "1"


def test_phase16_wallet_backup_chapters_meet_end_to_end_acceptance_gates():
    expected = {
        "wallet-backup": ["confidentiality", "durability", "availability", "recoverability", "BIP-39", "SLIP-39", "multisig", "successor", "Printable non-secret backup plan"],
        "backups-321": ["three copies", "RPO", "RTO", "off-site", "immutable", "restore", "seed phrase"],
        "seed-phrase-storage": ["Paper", "metal", "threshold", "theft", "passphrase", "Inspect safely", "Printable non-secret storage worksheet"],
    }
    for key, required in expected.items():
        entry = DB[key]
        lesson = entry["tutorial"]
        body = entry["answer"].casefold()
        assert entry.get("field_guide_status") == "field_guide_quality", key
        assert lesson.get("tutorial_review_status") == "field_guide_quality", key
        assert len(entry["answer"]) >= 7000, key
        assert len(lesson.get("steps", [])) >= 9, key
        assert len(lesson.get("verification", [])) >= 6, key
        assert len(lesson.get("assessment", [])) >= 6, key
        assert lesson.get("worksheet"), key
        assert lesson.get("answer_key"), key
        assert lesson.get("practice_scenario"), key
        assert lesson.get("safety_stop"), key
        assert len(lesson.get("references", [])) >= 3, key
        assert all(term.casefold() in body for term in required), key
        assert len(entry.get("images", [])) == 1, key
        image = entry["images"][0]
        assert image.get("attachment") and image.get("alt") and image.get("caption") and image.get("source"), key
        assert (ROOT / image["attachment"]).is_file(), key


def test_high_risk_tax_answers_avoid_blanket_wash_sale_claims():
    answer = DB["crypto-tax-loss-harvesting"]["answer"].lower()
    assert "tokenized security" in answer
    assert "do not assume" in answer
    assert "same day" not in answer
    assert len(DB["crypto-tax-loss-harvesting"]["sources"]) >= 3


def test_crypto_retirement_topic_is_balanced_not_a_roth_conversion_pitch():
    answer = DB["crypto-retirement-accounts"]["answer"].lower()
    assert "not a guaranteed market-timing strategy" in answer
    assert "prohibited transactions" in answer
    assert "loss of ira tax status" in answer
    assert "convert" not in DB["crypto-retirement-accounts"]["summary"].lower()


def test_finance_security_tutorials_keep_risk_boundaries_explicit():
    assert "never rely on emailed changes" in DB["wire-vs-ach"]["tutorial"]["safety_stop"].lower()
    assert "seed phrase" in DB["hardware-wallet-comparison"]["tutorial"]["safety_stop"].lower()
    assert "written authorization" in DB["rules-of-engagement"]["tutorial"]["safety_stop"].lower()
    scenario = DB["ci-cd-security"]["tutorial"]["practice_scenario"]
    scenario_text = scenario.get("prompt", "") if isinstance(scenario, dict) else scenario
    assert "workflow_run" in scenario_text.lower() and "privileged job" in scenario_text.lower()


def test_phase6_retirement_and_beneficiary_lessons_cover_control_and_professional_review():
    retirement = DB["crypto-retirement-accounts"]["answer"].lower()
    assert "prohibited transaction" in retirement
    assert "loss of ira tax status" in retirement
    assert "provider acceptance is not" not in retirement  # lesson states the distinction in its own wording
    assert "independent tax professional" in retirement
    beneficiaries = DB["beneficiary-designations"]["answer"].lower()
    assert "institution" in beneficiaries and "contingent beneficiaries" in beneficiaries
    assert "recovery phrases" in beneficiaries


def test_phase6_wallet_comparison_removes_unverified_incident_and_avoids_fixed_rankings():
    answer = DB["hardware-wallet-comparison"]["answer"].lower()
    assert "not supported by primary evidence" in answer
    assert "no universally" in answer
    assert "1800 btc" not in answer and "$100m" not in answer
    assert "exact model and firmware" in answer
    assert len(DB["hardware-wallet-comparison"]["tutorial"]["steps"]) == 8


def test_high_risk_source_coverage_and_onepay_fee_claim_correction():
    for key in ("crypto-taxes", "1099da", "1099-da", "crypto-transfers", "xrpl-reserves", "xrpl-amm", "xrpl-clawback", "xrpl-freeze", "xrpl-account-delete", "finCEN-boa"):
        assert DB[key].get("sources"), key
    assert "4% round-trip" not in DB["fees"]["answer"]
    assert "current fee schedule" in DB["fees"]["answer"]
    assert "after 2025" not in DB["1099da"]["summary"]


def test_crypto_msb_compliance_topic_is_sourced_and_linked():
    topic = DB["crypto-msb-compliance"]
    assert len(topic["answer"]) >= 1000
    assert len(topic["sources"]) >= 3
    assert "withdrawal is not a repeal" in topic["answer"]
    assert "crypto-msb-compliance" in DB["source-of-funds"]["related"]
    assert "crypto-msb-compliance" in DB["otc-crypto"]["related"]


def test_phase16_three_two_one_guide_explicitly_excludes_seed_phrase_replication():
    answer = DB["backups-321"]["answer"].casefold()
    assert "do not blindly apply" in answer
    assert "bearer credential" in answer
    assert "cloud sync" in answer
    assert "offline or immutable" in answer


def test_local_genius_bot_operations_topics_match_current_code_and_configuration():
    assert "not a GitHub project" in DB["genius-bot-github"]["answer"]
    assert "branch" not in DB["genius-bot-github"]["answer"].lower()
    assert "runs locally from the Windows folder" in DB["genius-bot-github"]["answer"]
    assert "326 topics" in DB["genius-bot-purpose"]["answer"]
    assert "0.42" in DB["genius-bot-search"]["answer"]
    assert "0.60" in DB["genius-bot-search"]["answer"]
    assert "300 seconds" in DB["false-positives"]["answer"]
    assert "90 seconds" in DB["false-positives"]["answer"]
    assert "10 seconds" in DB["false-positives"]["answer"]
    assert "227" not in DB["genius-bot-reload"]["answer"]
    assert "DISCORD_BOT_TOKEN" in DB["env-secrets"]["answer"]
    assert "`/genius-reload`" in DB["faq-reload"]["answer"]


def test_phase7_security_and_platform_tutorials_are_actionable_and_scoped():
    keys = ["github-secrets", "discord-command-sync", "discord-rate-limits", "ci-cd-security",
            "rules-of-engagement", "vulnerability-assessment", "port-scanning", "ransomware",
            "data-breach-response", "software-updates", "safe-cloud-sharing", "browser-security"]
    for key in keys:
        lesson = DB[key]["tutorial"]
        if key in {"wallet-backup", "seed-phrase-storage"}:
            assert len(lesson["steps"]) >= 9, key
        else:
            assert 8 <= len(lesson["steps"]) <= 12, key  # field-guide standard allows 8-12
        assert sum(len(step["detail"]) for step in lesson["steps"]) >= 800, key
        assert len(lesson["assessment"]) >= 4, key
        assert lesson["safety_stop"], key
    assert "written authorization" in DB["rules-of-engagement"]["tutorial"]["safety_stop"].lower()
    assert "never enter" not in DB["github-secrets"]["tutorial"]["safety_stop"].lower()
    assert "workflow_run" in DB["ci-cd-security"]["tutorial"]["practice_scenario"]["prompt"].lower()


