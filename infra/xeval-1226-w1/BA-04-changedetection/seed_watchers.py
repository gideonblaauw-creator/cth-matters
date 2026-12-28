#!/usr/bin/env python3
"""Seed CSS-scoped grant portal watches into a running changedetection.io instance.

Reads watchers-seed.json and POSTs watches via the REST API. All watches are created
with notification_muted=true and empty notification URLs (Tier-0 / zero outbound alerts).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path

DEFAULT_SEED = Path(__file__).with_name("watchers-seed.json")


def api_request(
    base_url: str,
    api_key: str,
    method: str,
    path: str,
    body: dict | None = None,
) -> dict | list:
    url = f"{base_url.rstrip('/')}{path}"
    data = None
    headers = {
        "x-api-key": api_key,
        "Accept": "application/json",
    }
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, method=method, headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp:
        raw = resp.read().decode("utf-8")
        return json.loads(raw) if raw else {}


def list_existing_urls(base_url: str, api_key: str) -> set[str]:
    watches = api_request(base_url, api_key, "GET", "/api/v1/watch")
    urls: set[str] = set()
    if isinstance(watches, dict):
        for item in watches.values():
            if isinstance(item, dict) and item.get("url"):
                urls.add(item["url"])
    return urls


def build_payload(entry: dict, policy: dict) -> dict:
    tags = list(policy.get("tags", []))
    donor = entry.get("donor")
    if donor:
        tags.append(f"donor:{donor.lower().replace(' ', '-')}")

    return {
        "url": entry["url"],
        "title": entry.get("title", entry["url"]),
        "css_filter": entry.get("css_filter", ""),
        "fetch_backend": entry.get(
            "fetch_backend", policy.get("default_fetch_backend", "html_requests")
        ),
        "time_between_check": entry.get("time_between_check", {"days": 1}),
        "time_between_check_use_default": False,
        "notification_muted": bool(entry.get("notification_muted", policy.get("notification_muted", True))),
        "notification_urls": entry.get("notification_urls", []),
        "tag": ",".join(tags),
        "ignore_text": entry.get("ignore_text", []),
        "include_filters": entry.get("include_filters", []),
        "subtract_selectors": entry.get("subtract_selectors", []),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Seed BA-04 grant portal watches")
    parser.add_argument(
        "--seed",
        type=Path,
        default=DEFAULT_SEED,
        help="Path to watchers-seed.json",
    )
    parser.add_argument(
        "--base-url",
        default=os.environ.get("CHANGEDETECTION_BASE_URL", "http://127.0.0.1:5005"),
    )
    parser.add_argument(
        "--api-key",
        default=os.environ.get("CHANGEDETECTION_API_KEY", ""),
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print payloads without calling the API",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Create even if the same URL already exists",
    )
    args = parser.parse_args()

    if not args.api_key and not args.dry_run:
        print("ERROR: set CHANGEDETECTION_API_KEY or pass --dry-run", file=sys.stderr)
        return 2

    with open(args.seed, encoding="utf-8") as fh:
        seed = json.load(fh)

    policy = seed.get("policy", {})
    watchers = seed.get("watchers", [])
    existing: set[str] = set()
    if not args.dry_run and not args.force:
        existing = list_existing_urls(args.base_url, args.api_key)

    created = 0
    skipped = 0
    for entry in watchers:
        if entry["url"] in existing:
            print(f"skip existing: {entry.get('title', entry['url'])}")
            skipped += 1
            continue
        payload = build_payload(entry, policy)
        if args.dry_run:
            print(json.dumps(payload, indent=2))
            created += 1
            continue
        try:
            api_request(args.base_url, args.api_key, "POST", "/api/v1/watch", payload)
            print(f"created: {payload['title']}")
            created += 1
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            print(f"ERROR {entry.get('title')}: HTTP {exc.code} {body}", file=sys.stderr)
            return 1

    print(f"done: created={created} skipped={skipped} dry_run={args.dry_run}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())