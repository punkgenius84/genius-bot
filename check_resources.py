#!/usr/bin/env python3
"""Check HTTP(S) source links in genius_data.json without treating blocked sites as dead."""
import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE = Path(__file__).resolve().parent


def check_url(url: str, timeout: float = 12.0) -> dict:
    headers = {"User-Agent": "GeniusBot-ResourceCheck/1.0 (+community knowledge-base link audit)"}
    for method in ("HEAD", "GET"):
        request = Request(url, headers=headers, method=method)
        if method == "GET":
            request.add_header("Range", "bytes=0-0")
        try:
            with urlopen(request, timeout=timeout) as response:
                code = response.status
                final_url = response.geturl()
                if method == "GET":
                    response.read(1)
                state = ("redirected_changed_destination" if final_url.rstrip("/") != url.rstrip("/") else "working") if 200 <= code < 400 else "inconclusive"
                return {"url": url, "final_url": final_url, "http_status": code, "state": state, "method": method}
        except HTTPError as exc:
            if exc.code in (405, 501) and method == "HEAD":
                continue
            if exc.code in (401, 403, 429):
                return {"url": url, "final_url": exc.geturl(), "http_status": exc.code, "state": "inconclusive", "method": method, "note": "Access blocked or rate-limited; manually verify."}
            return {"url": url, "final_url": exc.geturl(), "http_status": exc.code, "state": "broken" if exc.code in (404, 410) else "inconclusive", "method": method}
        except (URLError, TimeoutError, OSError) as exc:
            if method == "HEAD":
                continue
            return {"url": url, "final_url": None, "http_status": None, "state": "inconclusive", "method": method, "note": type(exc).__name__}
    return {"url": url, "final_url": None, "http_status": None, "state": "inconclusive", "method": "HEAD/GET", "note": "No conclusive response."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--topic", help="Only check links attached to this topic key")
    parser.add_argument("--output", default="resource_check_report.json", help="Report path (default: resource_check_report.json)")
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()

    data = json.loads((BASE / "genius_data.json").read_text(encoding="utf-8"))
    catalog_path = BASE / "curated_resources.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf-8")) if catalog_path.exists() else {"resources": []}
    if args.topic and args.topic not in data and not any(args.topic in item.get("topics", []) or item.get("id") == args.topic for item in catalog.get("resources", [])):
        parser.error(f"Unknown topic/resource tag: {args.topic}")
    selected = {args.topic: data[args.topic]} if args.topic in data else ({key: value for key, value in data.items() if not args.topic or args.topic in key} if args.topic else data)
    topic_urls = {url: {"kind": "knowledge_topic_source", "topics": [key for key, entry in selected.items() if url in entry.get("sources", [])]} for entry in selected.values() for url in entry.get("sources", [])}
    curated = [item for item in catalog.get("resources", []) if not args.topic or args.topic == item.get("id") or args.topic in item.get("topics", [])]
    for item in curated:
        topic_urls[item["url"]] = {"kind": "curated_resource", "resource_id": item.get("id"), "title": item.get("title"), "topics": item.get("topics", []), "content_review_status": item.get("content_review_status"), "last_link_checked": item.get("last_link_checked"), "last_link_check_method": item.get("last_link_check_method"), "trust_level": item.get("trust_level"), "resource_type": item.get("resource_type"), "publisher": item.get("publisher")}
    urls = sorted(topic_urls)
    results = []
    with ThreadPoolExecutor(max_workers=max(1, min(args.workers, 12))) as pool:
        futures = {pool.submit(check_url, url): url for url in urls}
        for future in as_completed(futures):
            results.append(future.result())
    results.sort(key=lambda item: item["url"])
    for result in results:
        result.update(topic_urls.get(result["url"], {}))
    report = {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "topics": list(selected),
        "unique_urls": len(urls),
        "summary": {state: sum(item["state"] == state for item in results) for state in ("working", "redirected_changed_destination", "broken", "inconclusive")},
        "results": results,
        "limitations": "HTTP reachability is not proof that a page is accurate, safe, current, or that a video contains the described material. Redirects are reported separately. Curated-resource content_review_status is never changed by this script. Review content and publisher before marking a resource vetted.",
    }
    output = Path(args.output)
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Checked {len(urls)} unique URLs: {report['summary']}")
    print(f"Report: {output.resolve()}")


if __name__ == "__main__":
    main()
