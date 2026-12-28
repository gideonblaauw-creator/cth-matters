#!/usr/bin/env python3
"""Ingest usage.csv (+ optional attribution.csv) and emit static index.html."""

from __future__ import annotations

import argparse
import csv
import html
import json
import sys
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

COT = ZoneInfo("America/Bogota")
UTC = ZoneInfo("UTC")
TOKEN_KEYS = (
    "cache-write-text-tokens",
    "cached-prompt-text-tokens",
    "completion-text-tokens",
    "prompt-text-tokens",
)
GROK_TARGET_SHARE = 1 / 3
UNATTRIBUTED = "unattributed"
EXPECTED_GROK = 1_190_410_621
EXPECTED_CURSOR = 792_559_897


@dataclass
class UsageEvent:
    billing_id: str
    at_cot: datetime
    product: str
    model: str
    tokens: dict[str, int]

    @property
    def total(self) -> int:
        return sum(self.tokens.values())

    @property
    def non_cached(self) -> int:
        return self.total - self.tokens.get("cached-prompt-text-tokens", 0)


@dataclass
class AttributionWindow:
    start: datetime
    end: datetime
    product: str
    model: str | None
    desk: str
    routine: str
    task_id: str


def parse_usage_json(raw: str) -> dict[str, int]:
    data = json.loads(raw)
    return {k: int(data.get(k, 0) or 0) for k in TOKEN_KEYS}


def parse_utc_event_time(raw: str) -> datetime:
    raw = raw.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    return datetime.fromisoformat(raw).astimezone(COT)


def parse_cot_time(raw: str) -> datetime:
    raw = raw.strip()
    if raw.endswith("Z"):
        raw = raw[:-1] + "+00:00"
    dt = datetime.fromisoformat(raw)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=COT)
    return dt.astimezone(COT)


def load_usage_csv(path: Path) -> tuple[list[UsageEvent], int]:
    seen: set[str] = set()
    dupes = 0
    events: list[UsageEvent] = []
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            bid = row["Billing Item ID"]
            if bid in seen:
                dupes += 1
                continue
            seen.add(bid)
            events.append(
                UsageEvent(
                    billing_id=bid,
                    at_cot=parse_utc_event_time(row["Event Time"]),
                    product=row["Product"].strip(),
                    model=row.get("Model", "").strip(),
                    tokens=parse_usage_json(row["Usage"]),
                )
            )
    events.sort(key=lambda e: e.at_cot)
    return events, dupes


def load_attribution(path: Path | None) -> list[AttributionWindow]:
    if path is None or not path.is_file():
        return []
    windows: list[AttributionWindow] = []
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            model = (row.get("model") or "").strip()
            windows.append(
                AttributionWindow(
                    start=parse_cot_time(row["start_cot"]),
                    end=parse_cot_time(row["end_cot"]),
                    product=row["product"].strip(),
                    model=model or None,
                    desk=(row.get("desk") or UNATTRIBUTED).strip() or UNATTRIBUTED,
                    routine=(row.get("routine") or "").strip(),
                    task_id=(row.get("task_id") or "").strip(),
                )
            )
    windows.sort(key=lambda w: w.start)
    return windows


def match_attribution(event: UsageEvent, windows: list[AttributionWindow]) -> AttributionWindow | None:
    for w in windows:
        if event.product != w.product:
            continue
        if w.model and event.model != w.model:
            continue
        if w.start <= event.at_cot < w.end:
            return w
    return None


def fmt_int(n: int) -> str:
    return f"{n:,}"


def fmt_pct(share: float) -> str:
    return f"{share * 100:.1f}%"


def aggregate(
    events: list[UsageEvent], windows: list[AttributionWindow]
) -> dict[str, Any]:
    by_product = defaultdict(int)
    by_product_nc = defaultdict(int)
    by_model: dict[tuple[str, str], int] = defaultdict(int)
    by_type_product: dict[tuple[str, str], int] = defaultdict(int)
    daily: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
    heatmap: dict[str, int] = defaultdict(int)
    by_desk = defaultdict(int)
    by_routine = defaultdict(int)
    by_task = defaultdict(int)
    attributed_count = 0

    for ev in events:
        day = ev.at_cot.date().isoformat()
        hour_key = f"{day}|{ev.at_cot.hour}"
        by_product[ev.product] += ev.total
        by_product_nc[ev.product] += ev.non_cached
        by_model[(ev.product, ev.model)] += ev.total
        for tk, tv in ev.tokens.items():
            by_type_product[(ev.product, tk)] += tv
        daily[day]["grok"] += ev.total if ev.product == "grok-bot" else 0
        daily[day]["cursor"] += ev.total if ev.product == "cursor" else 0
        daily[day]["grok_nc"] += ev.non_cached if ev.product == "grok-bot" else 0
        daily[day]["cursor_nc"] += ev.non_cached if ev.product == "cursor" else 0
        heatmap[hour_key] += ev.total

        aw = match_attribution(ev, windows) if windows else None
        if aw:
            attributed_count += 1
            desk = aw.desk or UNATTRIBUTED
            routine = aw.routine or "(none)"
            task = aw.task_id or "(none)"
        else:
            desk = routine = task = UNATTRIBUTED
        by_desk[desk] += ev.total
        by_routine[routine] += ev.total
        by_task[task] += ev.total

    days_sorted = sorted(daily.keys())
    daily_rows = []
    for d in days_sorted:
        g = daily[d]["grok"]
        c = daily[d]["cursor"]
        t = g + c
        gnc = daily[d]["grok_nc"]
        cnc = daily[d]["cursor_nc"]
        tnc = gnc + cnc
        daily_rows.append(
            {
                "day": d,
                "grok": g,
                "cursor": c,
                "grok_share": (g / t) if t else 0.0,
                "grok_share_nc": (gnc / tnc) if tnc else 0.0,
                "grok_nc": gnc,
                "cursor_nc": cnc,
            }
        )

    total = sum(by_product.values())
    grok = by_product.get("grok-bot", 0)
    cursor = by_product.get("cursor", 0)
    tnc = sum(by_product_nc.values())
    grok_nc = by_product_nc.get("grok-bot", 0)

    model_rows = sorted(
        (
            {
                "product": p,
                "model": m,
                "tokens": tok,
                "share": tok / total if total else 0,
                "events": sum(1 for e in events if e.product == p and e.model == m),
            }
            for (p, m), tok in by_model.items()
        ),
        key=lambda r: -r["tokens"],
    )

    type_rows = []
    for product in ("grok-bot", "cursor"):
        prod_total = by_product.get(product, 0)
        for tk in TOKEN_KEYS:
            tok = by_type_product.get((product, tk), 0)
            type_rows.append(
                {
                    "product": product,
                    "type": tk,
                    "tokens": tok,
                    "share_of_product": tok / prod_total if prod_total else 0,
                }
            )

    heatmap_days = days_sorted
    heatmap_matrix = [
        [heatmap.get(f"{d}|{h}", 0) for h in range(24)] for d in heatmap_days
    ]
    heat_max = max((v for row in heatmap_matrix for v in row), default=1) or 1

    def top_table(mapping: dict[str, int], limit: int = 25) -> list[dict[str, Any]]:
        items = sorted(mapping.items(), key=lambda kv: -kv[1])[:limit]
        return [{"name": k, "tokens": v} for k, v in items]

    span_start = events[0].at_cot if events else None
    span_end = events[-1].at_cot if events else None

    return {
        "event_count": len(events),
        "span_start_cot": span_start.isoformat() if span_start else None,
        "span_end_cot": span_end.isoformat() if span_end else None,
        "totals": {"grok": grok, "cursor": cursor, "all": total},
        "shares": {
            "grok": grok / total if total else 0,
            "cursor": cursor / total if total else 0,
            "grok_nc": grok_nc / tnc if tnc else 0,
            "cursor_nc": 1 - (grok_nc / tnc) if tnc else 0,
        },
        "daily": daily_rows,
        "models": model_rows,
        "token_types": type_rows,
        "heatmap": {"days": heatmap_days, "matrix": heatmap_matrix, "max": heat_max},
        "attribution": {
            "present": bool(windows),
            "windows": len(windows),
            "matched_events": attributed_count,
            "desk": top_table(by_desk),
            "routine": top_table(by_routine),
            "task": top_table(by_task),
        },
    }


def _svg_stacked_bars(
    daily: list[dict[str, Any]], *, use_non_cached: bool, width: int = 900, height: int = 280
) -> str:
    if not daily:
        return "<p>No daily data</p>"
    margin_l, margin_r, margin_t, margin_b = 56, 24, 28, 48
    inner_w = width - margin_l - margin_r
    inner_h = height - margin_t - margin_b
    max_tok = max(
        (d["grok_nc"] + d["cursor_nc"] if use_non_cached else d["grok"] + d["cursor"])
        for d in daily
    ) or 1
    n = len(daily)
    bar_w = inner_w / n * 0.72
    gap = inner_w / n
    grok_color = "#00e5ff"
    cursor_color = "#ff2d95"
    parts = [
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Daily token stack">',
        f'<rect width="{width}" height="{height}" fill="#0a0a12"/>',
    ]
    # share line (secondary axis 0-100%)
    share_y = lambda s: margin_t + inner_h * (1 - s)
    parts.append(
        f'<line x1="{margin_l}" y1="{share_y(GROK_TARGET_SHARE)}" '
        f'x2="{width - margin_r}" y2="{share_y(GROK_TARGET_SHARE)}" '
        f'stroke="#ffe600" stroke-width="2" stroke-dasharray="6 4"/>'
    )
    parts.append(
        f'<text x="{width - margin_r}" y="{share_y(GROK_TARGET_SHARE) - 6}" '
        f'fill="#ffe600" font-size="11" text-anchor="end">33% Grok target</text>'
    )
    for i, d in enumerate(daily):
        if use_non_cached:
            g, c = d["grok_nc"], d["cursor_nc"]
            share = d["grok_share_nc"]
        else:
            g, c = d["grok"], d["cursor"]
            share = d["grok_share"]
        x = margin_l + i * gap + (gap - bar_w) / 2
        gh = inner_h * (g / max_tok)
        ch = inner_h * (c / max_tok)
        y_base = margin_t + inner_h
        parts.append(
            f'<rect x="{x:.1f}" y="{y_base - gh:.1f}" width="{bar_w:.1f}" '
            f'height="{gh:.1f}" fill="{grok_color}"/>'
        )
        parts.append(
            f'<rect x="{x:.1f}" y="{y_base - gh - ch:.1f}" width="{bar_w:.1f}" '
            f'height="{ch:.1f}" fill="{cursor_color}"/>'
        )
        # grok share point
        px = x + bar_w / 2
        py = share_y(share)
        parts.append(f'<circle cx="{px:.1f}" cy="{py:.1f}" r="3" fill="#ffffff"/>')
        label = d["day"][5:]  # MM-DD
        parts.append(
            f'<text x="{px:.1f}" y="{height - 12}" fill="#ffffff" '
            f'font-size="10" text-anchor="middle">{html.escape(label)}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


def _svg_heatmap(heatmap: dict[str, Any], width: int = 900) -> str:
    days: list[str] = heatmap["days"]
    matrix: list[list[int]] = heatmap["matrix"]
    hmax: int = heatmap["max"]
    if not days:
        return "<p>No heatmap data</p>"
    cell = 22
    margin_l, margin_t = 52, 28
    height = margin_t + len(days) * cell + 40
    width = margin_l + 24 * cell + 16
    parts = [
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="Hourly heatmap COT">',
        f'<rect width="{width}" height="{height}" fill="#0a0a12"/>',
    ]
    for h in range(0, 24, 3):
        x = margin_l + h * cell
        parts.append(
            f'<text x="{x + cell/2}" y="{margin_t - 8}" fill="#ffffff" '
            f'font-size="9" text-anchor="middle">{h:02d}</text>'
        )
    for ri, day in enumerate(days):
        y = margin_t + ri * cell
        parts.append(
            f'<text x="4" y="{y + cell * 0.7}" fill="#ffffff" font-size="9">'
            f'{html.escape(day[5:])}</text>'
        )
        for hi, val in enumerate(matrix[ri]):
            x = margin_l + hi * cell
            intensity = val / hmax if hmax else 0
            # high contrast: dark blue -> cyan -> yellow
            if intensity <= 0:
                color = "#1a1a2e"
            elif intensity < 0.33:
                color = "#0066aa"
            elif intensity < 0.66:
                color = "#00e5ff"
            else:
                color = "#ffe600"
            title = f"{day} {hi:02d}:00 — {fmt_int(val)} tokens"
            parts.append(
                f'<rect x="{x}" y="{y}" width="{cell - 1}" height="{cell - 1}" '
                f'fill="{color}"><title>{html.escape(title)}</title></rect>'
            )
    parts.append("</svg>")
    return "\n".join(parts)


def _table(headers: list[str], rows: list[list[str]]) -> str:
    head = "".join(f"<th>{html.escape(h)}</th>" for h in headers)
    body_rows = []
    for row in rows:
        tds = "".join(f"<td>{html.escape(c)}</td>" for c in row)
        body_rows.append(f"<tr>{tds}</tr>")
    return f'<table><thead><tr>{head}</tr></thead><tbody>{"".join(body_rows)}</tbody></table>'


def render_html(data: dict[str, Any], title: str, source_label: str) -> str:
    grok = data["totals"]["grok"]
    cursor = data["totals"]["cursor"]
    total = data["totals"]["all"]
    attr = data["attribution"]

    model_rows = [
        [
            r["product"],
            r["model"],
            fmt_int(r["tokens"]),
            fmt_pct(r["share"]),
            str(r["events"]),
        ]
        for r in data["models"]
    ]

    type_rows = [
        [r["product"], r["type"], fmt_int(r["tokens"]), fmt_pct(r["share_of_product"])]
        for r in data["token_types"]
        if r["tokens"] > 0
    ]

    def attr_section(name: str, rows: list[dict[str, Any]]) -> str:
        if not attr["present"]:
            return (
                f"<h3>{html.escape(name)}</h3>"
                f'<p class="empty">No <code>attribution.csv</code> supplied. '
                f"Control Tower can attach desk / routine / task windows later.</p>"
            )
        if all(r["name"] == UNATTRIBUTED for r in rows):
            return (
                f"<h3>{html.escape(name)}</h3>"
                f'<p class="empty">Attribution file loaded ({attr["windows"]} windows) '
                f"but no events matched yet.</p>"
            )
        tbl = _table(
            ["Name", "Tokens"],
            [[r["name"], fmt_int(r["tokens"])] for r in rows if r["name"] != "(none)"],
        )
        return f"<h3>{html.escape(name)}</h3>{tbl}"

    stacked_all = _svg_stacked_bars(data["daily"], use_non_cached=False)
    stacked_nc = _svg_stacked_bars(data["daily"], use_non_cached=True)

    heat = _svg_heatmap(data["heatmap"])

    payload = json.dumps(data, separators=(",", ":"))

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>{html.escape(title)}</title>
<style>
  :root {{
    --bg: #0a0a12;
    --panel: #12121f;
    --text: #ffffff;
    --muted: #c8c8e8;
    --grok: #00e5ff;
    --cursor: #ff2d95;
    --target: #ffe600;
    --border: #3d3d5c;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0;
    font-family: ui-sans-serif, system-ui, Segoe UI, Roboto, Helvetica, Arial, sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.45;
  }}
  header {{
    padding: 1.25rem 1.5rem;
    border-bottom: 2px solid var(--border);
    background: #000000;
  }}
  h1 {{ margin: 0 0 0.35rem; font-size: 1.5rem; }}
  .sub {{ color: var(--muted); font-size: 0.95rem; }}
  main {{ padding: 1.25rem 1.5rem 2.5rem; max-width: 1100px; }}
  h2 {{ margin-top: 2rem; border-bottom: 1px solid var(--border); padding-bottom: 0.35rem; }}
  h3 {{ margin-top: 1.25rem; }}
  .cards {{
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 12px;
    margin: 1rem 0;
  }}
  .card {{
    background: var(--panel);
    border: 2px solid var(--border);
    border-radius: 8px;
    padding: 12px 14px;
  }}
  .card .label {{ color: var(--muted); font-size: 0.85rem; }}
  .card .value {{ font-size: 1.35rem; font-weight: 700; }}
  .grok {{ color: var(--grok); }}
  .cursor {{ color: var(--cursor); }}
  .target {{ color: var(--target); }}
  .legend span {{ margin-right: 1rem; font-weight: 600; }}
  svg {{ max-width: 100%; height: auto; border: 2px solid var(--border); border-radius: 8px; }}
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 0.5rem 0 1rem;
    font-size: 0.92rem;
  }}
  th, td {{
    border: 1px solid var(--border);
    padding: 6px 10px;
    text-align: left;
  }}
  th {{ background: #000; color: var(--target); }}
  tr:nth-child(even) {{ background: #181828; }}
  .empty {{ color: var(--target); font-weight: 600; }}
  code {{ background: #000; padding: 2px 6px; border-radius: 4px; }}
</style>
</head>
<body>
<header>
  <h1>{html.escape(title)}</h1>
  <p class="sub">Source: {html.escape(source_label)} · {data["event_count"]:,} events ·
  COT {html.escape(data["span_start_cot"] or "?")} → {html.escape(data["span_end_cot"] or "?")}</p>
</header>
<main>
  <section>
    <h2>Executive summary</h2>
    <div class="cards">
      <div class="card"><div class="label">Grok Bot tokens</div>
        <div class="value grok">{fmt_int(grok)}</div></div>
      <div class="card"><div class="label">Cursor tokens</div>
        <div class="value cursor">{fmt_int(cursor)}</div></div>
      <div class="card"><div class="label">Total</div>
        <div class="value">{fmt_int(total)}</div></div>
      <div class="card"><div class="label">Grok share (all)</div>
        <div class="value grok">{fmt_pct(data["shares"]["grok"])}</div></div>
      <div class="card"><div class="label">Grok share (excl. cached)</div>
        <div class="value grok">{fmt_pct(data["shares"]["grok_nc"])}</div></div>
      <div class="card"><div class="label">Target Grok share</div>
        <div class="value target">{fmt_pct(GROK_TARGET_SHARE)}</div></div>
    </div>
    <p class="legend">
      <span class="grok">■ Grok Bot</span>
      <span class="cursor">■ Cursor</span>
      <span class="target">— — 33% Grok target (white dots = daily Grok share)</span>
    </p>
  </section>

  <section>
    <h2>Daily stacked usage (all token types)</h2>
    {stacked_all}
  </section>

  <section>
    <h2>Daily stacked usage (excluding cached-prompt tokens)</h2>
    {stacked_nc}
  </section>

  <section>
    <h2>Hourly heatmap (America/Bogota)</h2>
    {heat}
  </section>

  <section>
    <h2>Per model</h2>
    {_table(["Product", "Model", "Tokens", "Share of all", "Events"], model_rows)}
  </section>

  <section>
    <h2>Token types</h2>
    {_table(["Product", "Type", "Tokens", "Share of product"], type_rows)}
  </section>

  <section>
    <h2>Attribution (desk / routine / task)</h2>
    {attr_section("By desk", attr["desk"])}
    {attr_section("By routine", attr["routine"])}
    {attr_section("By task", attr["task"])}
    <p class="sub">Matched {attr["matched_events"]:,} / {data["event_count"]:,} events when attribution is present.</p>
  </section>

  <script type="application/json" id="dashboard-data">{payload}</script>
</main>
</body>
</html>"""


def reconcile(data: dict[str, Any]) -> str:
    grok = data["totals"]["grok"]
    cursor = data["totals"]["cursor"]
    lines = [
        f"Computed Grok:  {fmt_int(grok)} (expected {fmt_int(EXPECTED_GROK)})",
        f"Computed Cursor: {fmt_int(cursor)} (expected {fmt_int(EXPECTED_CURSOR)})",
    ]
    ok = grok == EXPECTED_GROK and cursor == EXPECTED_CURSOR
    lines.append("Reconciliation: PASS" if ok else "Reconciliation: MISMATCH")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--usage", type=Path, required=True, help="Path to usage.csv export")
    parser.add_argument("--out-dir", type=Path, required=True, help="Output directory for index.html")
    parser.add_argument("--attribution", type=Path, default=None, help="Optional attribution.csv")
    parser.add_argument("--title", default="Token usage dashboard", help="HTML page title")
    parser.add_argument(
        "--expect-report-totals",
        action="store_true",
        help="Compare totals to 2026-12-14 report.md figures and exit non-zero on mismatch",
    )
    args = parser.parse_args(argv)

    if not args.usage.is_file():
        print(f"usage file not found: {args.usage}", file=sys.stderr)
        return 2

    events, dupes = load_usage_csv(args.usage)
    windows = load_attribution(args.attribution)
    data = aggregate(events, windows)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    html_path = args.out_dir / "index.html"
    json_path = args.out_dir / "dashboard-data.json"
    html_path.write_text(
        render_html(data, args.title, str(args.usage)),
        encoding="utf-8",
    )
    json_path.write_text(json.dumps(data, indent=2), encoding="utf-8")

    print(f"Wrote {html_path}")
    print(f"Wrote {json_path}")
    print(f"Deduplicated rows skipped: {dupes}")
    print(reconcile(data))

    if args.expect_report_totals:
        grok, cursor = data["totals"]["grok"], data["totals"]["cursor"]
        if grok != EXPECTED_GROK or cursor != EXPECTED_CURSOR:
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())