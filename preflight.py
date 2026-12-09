#!/usr/bin/env python3
"""Pre-deployment checks for Genius Bot. Never prints secrets or downloads models by default."""
import argparse
import importlib.metadata
import json
import os
import sys
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parent


def check(label, ok, detail, failures, warnings):
    status = "PASS" if ok else "WARN"
    print(f"[{status}] {label}: {detail}")
    if not ok:
        warnings.append(label)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test-model", action="store_true", help="Load the configured sentence-transformer model; may download model files.")
    args = parser.parse_args()

    failures, warnings = [], []
    env = {**dotenv_values(ROOT / ".env.example"), **dotenv_values(ROOT / ".env"), **os.environ}
    token = str(env.get("DISCORD_BOT_TOKEN") or "").strip()
    token_ready = bool(token and token not in {"your_bot_token_here", "YOUR_DISCORD_BOT_TOKEN", "PASTE_YOUR_ROTATED_BOT_TOKEN_HERE"})
    check("Discord token", token_ready,
          "configured (value hidden)" if token_ready else "missing or still a template value; set DISCORD_BOT_TOKEN in .env", failures, warnings)
    guild = str(env.get("DISCORD_GUILD_ID") or "").strip()
    check("Guild ID", guild.isdigit() and int(guild) > 0, "configured" if guild.isdigit() and int(guild or 0) > 0 else "missing or invalid", failures, warnings)

    for module, dist in (("discord", "discord.py"), ("dotenv", "python-dotenv"), ("sentence_transformers", "sentence-transformers")):
        try:
            version = importlib.metadata.version(dist)
            __import__(module)
            check(f"Dependency {dist}", True, version, failures, warnings)
        except Exception as exc:
            check(f"Dependency {dist}", False, f"not ready ({type(exc).__name__}); install requirements.txt", failures, warnings)

    db = None
    try:
        raw_db = json.loads((ROOT / "genius_data.json").read_text(encoding="utf-8"))
        redirects = {k: v.get("redirect_to") for k, v in raw_db.items() if isinstance(v, dict) and "redirect_to" in v}
        db = {k: v for k, v in raw_db.items() if k not in redirects}
        bad_redirects = [k for k, target in redirects.items() if target not in db]
        valid = isinstance(db, dict) and bool(db) and not bad_redirects and all(
            isinstance(k, str) and isinstance(v, dict)
            and all(isinstance(v.get(f), str) and v[f].strip() for f in ("title", "category", "answer"))
            for k, v in db.items()
        )
        check("Knowledge base", valid,
              f"{len(db)} topics + {len(redirects)} merged-topic redirects" if valid else f"invalid JSON/schema (bad redirects: {bad_redirects[:3]})",
              failures, warnings)
    except Exception as exc:
        check("Knowledge base", False, f"cannot load ({type(exc).__name__})", failures, warnings)

    try:
        catalog = json.loads((ROOT / "curated_resources.json").read_text(encoding="utf-8"))
        resources = catalog.get("resources", [])
        ids = [r.get("id", "").casefold() for r in resources]
        urls = [r.get("url", "") for r in resources]
        valid = (isinstance(resources, list) and len(ids) == len(set(ids))
                 and len(urls) == len(set(urls))
                 and all(r.get("url", "").startswith("https://") for r in resources))
        if valid and isinstance(db, dict):
            invalid_tags = [(r.get("id"), tag) for r in resources for tag in r.get("topics", []) if tag not in db]
            valid = not invalid_tags
        else:
            invalid_tags = []
        check("Curated resources", valid,
              f"{len(resources)} records; topic tags resolve" if valid else f"invalid catalog or unknown topic tags: {invalid_tags[:5]}",
              failures, warnings)
        from collections import Counter
        link_counts = Counter(r.get("link_status", "missing") for r in resources)
        review_counts = Counter(r.get("content_review_status", "missing") for r in resources)
        check("Resource review status", True,
              f"links {dict(link_counts)}; content {dict(review_counts)}", failures, warnings)
        broken = link_counts.get("broken", 0)
        if broken:
            check("Broken curated links", False, f"{broken} confirmed broken record(s) are suppressed from Academy results", failures, warnings)
    except Exception as exc:
        check("Curated resources", False, f"cannot load ({type(exc).__name__})", failures, warnings)

    try:
        guide_catalog = json.loads((ROOT / "academy_guides.json").read_text(encoding="utf-8"))
        guides = guide_catalog.get("guides", [])
        guide_map = {item.get("category"): item for item in guides}
        expected_groups = set()
        if isinstance(db, dict):
            for entry in db.values():
                category = str(entry.get("category", "General")).strip() or "General"
                expected_groups.add(category.split("/")[0].strip() if "/" in category else category)
        guide_ok = (len(guide_map) == len(guides) == len(expected_groups)
                    and set(guide_map) == expected_groups
                    and all(isinstance(item.get("content"), str) and len(item["content"]) >= 2000 for item in guides))
        if guide_ok:
            invalid_topics = [(item.get("category"), topic.get("key"))
                              for item in guides for topic in item.get("topics", [])
                              if not isinstance(topic, dict) or topic.get("key") not in db]
            invalid_urls = [(item.get("category"), url) for item in guides
                            for url in item.get("sources", []) if not isinstance(url, str) or not url.startswith("https://")]
            invalid_courses = [(item.get("category"), course) for item in guides
                               for course in item.get("university_courses", [])
                               if not isinstance(course, dict) or not str(course.get("url", "")).startswith("https://")]
            guide_ok = not invalid_topics and not invalid_urls and not invalid_courses
        check("Academy subject guides", guide_ok,
              f"{len(guides)} guides cover all {len(expected_groups)} menu categories" if guide_ok else
              f"guide coverage or references invalid; unknown topics={invalid_topics[:3] if 'invalid_topics' in locals() else []}; invalid URLs={invalid_urls[:3] if 'invalid_urls' in locals() else []}; invalid courses={invalid_courses[:3] if 'invalid_courses' in locals() else []}",
              failures, warnings)
    except Exception as exc:
        check("Academy subject guides", False, f"cannot load ({type(exc).__name__})", failures, warnings)

    auto = str(env.get("AUTO_REPLY_ENABLED", "true")).lower() == "true"
    mode = str(env.get("AUTO_REPLY_MODE", "hybrid")).lower()
    security_on = str(env.get("SECURITY_MONITOR_ENABLED", "true")).lower() == "true"
    needs_content = (auto and mode != "off") or security_on
    reasons = [r for r, on in (("message-based replies", auto and mode != "off"), ("the security monitor", security_on)) if on]
    # Informational: the portal toggle cannot be checked from here, so this never fails.
    check("Message Content intent", True,
          f"REQUIRED in the Discord Developer Portal for {' and '.join(reasons)}" if needs_content else "not required (slash-command-only, security monitor off)",
          failures, warnings)

    if args.test_model:
        try:
            from sentence_transformers import SentenceTransformer
            model_name = str(env.get("SEMANTIC_MODEL") or "all-MiniLM-L6-v2")
            model = SentenceTransformer(model_name)
            vector = model.encode(["Genius Bot semantic runtime preflight"], normalize_embeddings=True)
            check("Semantic model runtime", getattr(vector, "shape", (0,))[0] == 1,
                  f"loaded {model_name} and encoded a test prompt", failures, warnings)
        except Exception as exc:
            check("Semantic model runtime", False, f"failed ({type(exc).__name__}); check network/cache/disk", failures, warnings)

    print("\nPreflight summary: " + ("READY FOR LOCAL CONFIGURATION TESTS" if not warnings else f"{len(warnings)} item(s) need attention"))
    print("This does not connect to Discord or send messages.")
    return 0 if not warnings else 1


if __name__ == "__main__":
    sys.exit(main())
