# Token usage dashboard (static HTML)

Build a high-contrast, offline-friendly `index.html` from a Cursor/Grok **usage CSV export** plus an optional **attribution** file filled by Control Tower from Grok Bot usage tools.

## Quick start

```bash
python3 usage-review/dashboard/scripts/usage_dashboard.py \
  --usage /path/to/usage.csv \
  --out-dir /path/to/dashboard/
```

With attribution (desk / routine / task):

```bash
python3 usage-review/dashboard/scripts/usage_dashboard.py \
  --usage /path/to/usage.csv \
  --attribution /path/to/attribution.csv \
  --out-dir /path/to/dashboard/
```

Open `out-dir/index.html` in a browser. No server or CDN required.

## Inputs

### `usage.csv` (required)

Standard billing export columns:

| Column | Notes |
|--------|--------|
| Billing Item ID | Dedupe key; re-runs skip duplicate IDs (idempotent) |
| Event Time | UTC `Z` suffix |
| Product | `grok-bot` or `cursor` |
| Usage | JSON: `cache-write-text-tokens`, `cached-prompt-text-tokens`, `completion-text-tokens`, `prompt-text-tokens` |
| Model | Per-event model id |

**Do not commit** `usage.csv` to git (billing IDs and user emails).

All event times are converted to **America/Bogota (COT)** for daily buckets and heatmaps.

### `attribution.csv` (optional)

Control Tower supplies non-overlapping (or minimally overlapping) windows that map usage to operational dimensions the export does not include.

| Column | Required | Description |
|--------|----------|-------------|
| `start_cot` | yes | Interval start, COT-local ISO (`2026-12-10T08:00:00` or with offset) |
| `end_cot` | yes | Interval end (exclusive) |
| `product` | yes | `grok-bot` or `cursor` |
| `model` | no | If empty, matches any model for that product |
| `desk` | yes | Desk name |
| `routine` | no | Routine id/name (Grok automation, etc.) |
| `task_id` | no | Task or job id |

Copy `attribution.csv.template` as a starting point.

**Matching rule:** for each usage row, the event time in COT must satisfy `start_cot <= t < end_cot`, and `product` must match; if `model` is set on the attribution row, it must match the event model. First matching row wins. Unmatched rows are **`unattributed`** — never invented.

## Outputs

- `index.html` — self-contained dashboard (embedded SVG/CSS; no external assets)
- `dashboard-data.json` — aggregates for debugging or downstream tools (no raw emails)

## Charts and tables

- Daily **stacked** Grok vs Cursor tokens (all types)
- Daily Grok **share** with **33% target** line (Gideon rule: ~1/3 Grok, ~2/3 Cursor)
- Same split **excluding cached-prompt tokens**
- Per-model totals
- Token-type breakdown (cached / write / prompt / completion)
- Hourly heatmap in COT
- Per desk / routine / task (empty state if no attribution file)

## Gideon GO rollout (14 Dec 2026)

Generated dashboards for a given review folder live on the VPS under:

`/opt/claude-files/Infra/usage-review/<YYYY-MM-DD>/dashboard/`

No public hosting until Control Tower signs off.

## Reconciliation

After generation, compare printed totals to `report.md` for the same export. Expected Grok/Cursor totals for the 2026-12-14 review:

- Grok: **1,190,410,621**
- Cursor: **792,559,897**