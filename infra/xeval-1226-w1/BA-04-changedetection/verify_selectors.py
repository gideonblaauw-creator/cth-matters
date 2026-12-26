#!/usr/bin/env python3
"""Pre-flight HTTP + CSS extraction checks for grant portal watchers (BA-04).

Runs on any VM with network; does not require changedetection.io to be running.
"""

from __future__ import annotations

import json
import re
import sys
import urllib.error
import urllib.request
from dataclasses import asdict, dataclass
from html.parser import HTMLParser
from typing import Iterable

USER_AGENT = (
    "CTH-GrantWatch/1.0 (+https://github.com/gideonblaauw-creator/cth-matters)"
)


class _TextExtractor(HTMLParser):
    def __init__(self, selectors: list[str]) -> None:
        super().__init__()
        self._selectors = selectors
        self._tags = [s.lstrip("#.").split()[0] for s in selectors if s.startswith((".", "#"))]
        self._ids = [s[1:] for s in selectors if s.startswith("#")]
        self._classes = []
        for s in selectors:
            if s.startswith("."):
                self._classes.append(s[1:].split()[0])
        self._capture_depth = 0
        self._chunks: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {k: (v or "") for k, v in attrs}
        if self._capture_depth:
            self._capture_depth += 1
            return
        el_id = attr.get("id", "")
        classes = attr.get("class", "").split()
        if any(el_id == i for i in self._ids):
            self._capture_depth = 1
        elif any(c in classes for c in self._classes):
            self._capture_depth = 1
        elif tag in self._tags and not self._ids and not self._classes:
            self._capture_depth = 1

    def handle_endtag(self, tag: str) -> None:
        if self._capture_depth:
            self._capture_depth -= 1

    def handle_data(self, data: str) -> None:
        if self._capture_depth:
            self._chunks.append(data.strip())

    def text(self) -> str:
        return re.sub(r"\s+", " ", " ".join(c for c in self._chunks if c)).strip()


def _css_first_selector(css: str) -> str:
    return css.split(",")[0].strip()


@dataclass
class WatchProbe:
    donor: str
    url: str
    css_filter: str
    fetch_backend: str
    http_status: int | None
    final_url: str | None
    extracted_chars: int
    extracted_sample: str
    js_rendered_hint: bool
    ok: bool
    notes: str = ""


def fetch(url: str, timeout: int = 30) -> tuple[int, str, str]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = resp.read()
        charset = resp.headers.get_content_charset() or "utf-8"
        try:
            text = body.decode(charset, errors="replace")
        except LookupError:
            text = body.decode("utf-8", errors="replace")
        return resp.status, resp.geturl(), text


def probe_watch(
    donor: str,
    url: str,
    css_filter: str,
    fetch_backend: str,
    notes: str = "",
    min_chars: int = 40,
) -> WatchProbe:
    status: int | None = None
    final: str | None = None
    sample = ""
    chars = 0
    js_hint = False
    ok = False
    try:
        status, final, html = fetch(url)
        # Prefer BeautifulSoup when available for compound selectors.
        try:
            from bs4 import BeautifulSoup

            soup = BeautifulSoup(html, "lxml")
            nodes = soup.select(css_filter)
            sample = re.sub(
                r"\s+",
                " ",
                " ".join(n.get_text(" ", strip=True) for n in nodes[:5]),
            ).strip()
        except ImportError:
            extractor = _TextExtractor([_css_first_selector(css_filter)])
            extractor.feed(html)
            sample = extractor.text()
        chars = len(sample)
        js_hint = fetch_backend == "html_webdriver" or (
            len(html) < 15_000 and "<app-root></app-root>" in html.replace(" ", "")
        )
        ok = status == 200 and chars >= min_chars and not js_hint
        if fetch_backend == "html_webdriver":
            ok = status == 200  # extraction verified separately with Playwright on VPS
    except urllib.error.HTTPError as exc:
        status = exc.code
        final = url
        notes = (notes + f" HTTPError {exc.code}").strip()
    except Exception as exc:  # noqa: BLE001
        notes = (notes + f" {type(exc).__name__}: {exc}").strip()

    return WatchProbe(
        donor=donor,
        url=url,
        css_filter=css_filter,
        fetch_backend=fetch_backend,
        http_status=status,
        final_url=final,
        extracted_chars=chars,
        extracted_sample=sample[:280],
        js_rendered_hint=js_hint,
        ok=ok,
        notes=notes,
    )


def load_seed(path: str) -> Iterable[dict]:
    with open(path, encoding="utf-8") as fh:
        data = json.load(fh)
    return data["watchers"]


def main() -> int:
    seed_path = sys.argv[1] if len(sys.argv) > 1 else "watchers-seed.json"
    results = [
        probe_watch(
            w["donor"],
            w["url"],
            w["css_filter"],
            w.get("fetch_backend", "html_requests"),
            w.get("verification_notes", ""),
            w.get("min_extracted_chars", 40),
        )
        for w in load_seed(seed_path)
    ]
    payload = {"probes": [asdict(r) for r in results], "all_http_ok": all(r.http_status == 200 for r in results)}
    print(json.dumps(payload, indent=2))
    failures = [r for r in results if not r.ok and r.fetch_backend != "html_webdriver"]
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())