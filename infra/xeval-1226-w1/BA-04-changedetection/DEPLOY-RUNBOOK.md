# BA-04 — changedetection.io Grant Portal Watchdog

**Ticket:** XEVAL-1226-W1 / BA-04 (Tier-0 ship, Maker run)  
**Policy:** Zero outbound alerts until **Gideon HITL GO**. Do not deploy containers on `opencode-vps` while **load ≥ 12** or root disk is critically full.

## What ships in this folder

| File | Purpose |
|------|---------|
| `docker-compose.yml` | Lean stack: changedetection.io on `127.0.0.1:5005`, 512m RAM / 0.5 CPU, datastore on `/mnt/data` |
| `docker-compose.playwright.yml` | Optional merge file + `--profile playwright` for Angular/SPA portals |
| `.env.example` | Non-secret configuration template |
| `watchers-seed.json` | Five donor watches, CSS-scoped, `notification_muted: true` |
| `seed_watchers.py` | API seeder (after UI/API key) |
| `verify_selectors.py` | HTTP + CSS extraction checks (no Docker required) |
| `deploy-when-load-ok.sh` | Load + disk pre-flight before `docker compose up -d` |

## HITL hold points (do not skip)

1. **Deploy gate** — Run `deploy-when-load-ok.sh` only when 1m load **< 12** and `/mnt/data` has adequate free space.
2. **First boot** — Create admin login + API key in the UI; keep notification channels **empty**.
3. **Seed watches** — `python3 seed_watchers.py` (confirms all watches muted).
4. **Playwright (EU portal)** — Enable `docker-compose.playwright.yml` + profile only after capacity sign-off; re-check EU watch.
5. **Gideon GO** — Only then enable Slack `#cth-ops-alerts` or email digest in changedetection notification settings **and** unmute watches.

## Deploy on opencode-vps

```bash
cd /path/to/cth-matters/infra/xeval-1226-w1/BA-04-changedetection
cp .env.example .env
# edit .env: CHANGEDETECTION_DATASTORE_HOST_PATH, BASE_URL behind proxy, etc.

./deploy-when-load-ok.sh          # aborts if load >= 12
# optional SPA support:
./deploy-when-load-ok.sh --with-playwright
```

Datastore path (default): `/mnt/data/changedetection/datastore` → container `/datastore`.

### Seed watchers after API key

```bash
export CHANGEDETECTION_BASE_URL=http://127.0.0.1:5005
export CHANGEDETECTION_API_KEY="<from UI Settings → API>"
python3 seed_watchers.py
python3 seed_watchers.py --dry-run   # inspect payloads without API key
```

## Tailscale / Caddy (internal access)

changedetection listens on **loopback only**. Expose via Caddy on the Tailscale interface (example — adjust hostnames):

```caddyfile
# /etc/caddy/snippet-cth-changedetection.caddy
changedetection.internal.example.com {
    bind 100.x.x.x
    reverse_proxy 127.0.0.1:5005
    basicauth /* {
        # use `caddy hash-password`; store hash outside git
        ops $2a$14$REPLACE_ME
    }
}
```

Reload Caddy after validating config. Do **not** publish port `5005` on `0.0.0.0`.

## Enabling notifications (post-HITL only)

1. Confirm Gideon approval in writing (ticket / Slack).
2. In changedetection **Settings → Notifications**, add **one** channel:
   - Slack: `#cth-ops-alerts` webhook (create in Slack app; paste URL in UI only), **or**
   - Email digest via Apprise `mailto://` — credentials **not** in git.
3. Per watch: set `notification_muted` → **off** only for donors you want live.
4. Send test notification; verify single channel, no duplicate webhooks.

## Optional: GGGI In-Tend live tender table

The seeded GGGI watch tracks the public procurement page (portal links + copy). For row-level tender text on `in-tendhost.co.uk`, add a **sixth** watch after Playwright is enabled:

- URL: `https://in-tendhost.co.uk/gggi/aspx/Tenders/Current`
- `fetch_backend`: `html_webdriver`
- `css_filter`: `.box-body table.table`
- `notification_muted`: `true` until HITL GO

## Verification (any machine)

```bash
pip install beautifulsoup4 lxml   # optional but recommended
python3 verify_selectors.py watchers-seed.json | tee verification-results.json
```

See `VERIFICATION-RESULTS.json` in this folder for the Maker-run snapshot (2026-12-26).

## Maker run note (2026-12-26)

Containers were **not** started on `opencode-vps` (load > 12, disk pressure). Stack validated via compose config + selector probes in the cloud agent VM only.