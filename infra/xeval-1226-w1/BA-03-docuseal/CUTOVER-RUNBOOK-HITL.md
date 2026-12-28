# BA-03 — DocuSeal cutover runbook (`sign.cleantechhub.net`)

**Ticket:** BA-03 (XEVAL-1226-W1, Tier 0)  
**VPS:** `opencode-vps`  
**HITL owner:** Gideon — DNS and Caddy changes are **held** until explicit approval.

Artifacts in this directory:

| File | Purpose |
|------|---------|
| `docker-compose.sign.yml` | Production compose (single stack, `127.0.0.1:3095`) |
| `.env.example` | Non-secret env template |
| `Caddyfile.sign.cleantechhub.net` | Caddy site block snippet |

**Live discovery (2026-12-26):** `docuseal-pilot` already runs ~5 weeks healthy at `127.0.0.1:3095→3000`, compose at `/opt/docuseal/docker-compose.yml`. No Caddy vhost for `sign.cleantechhub.net` yet. **Do not** apply DNS/Caddy during automated runs; VPS load was >12 — avoid duplicate containers.

---

## Step 1 — Pre-cutover audit (existing `docuseal-pilot`)

Run on `opencode-vps` as a user with Docker access.

### 1.1 Container and compose baseline

```bash
cd /opt/docuseal
docker ps --filter name=docuseal --format 'table {{.Names}}\t{{.Status}}\t{{.Ports}}'
docker compose config 2>/dev/null || docker-compose config
ls -la
```

Record: image tag, `container_name`, bind mount sources, postgres volume path, and `.env` keys (not values).

### 1.2 Health (local only — no public DNS required)

```bash
curl -sS -o /dev/null -w 'GET /up → %{http_code}\n' http://127.0.0.1:3095/up
docker inspect docuseal-pilot --format '{{json .State.Health}}' | jq .
```

Expect HTTP `200` on `/up`.

### 1.3 Data inventory (templates, submissions, files)

**UI (recommended):** open DocuSeal admin via SSH tunnel while DNS is still unset:

```bash
# From your laptop:
ssh -L 13095:127.0.0.1:3095 opencode-vps
# Browser: http://127.0.0.1:13095/
```

Export or screenshot:

- Template count and names
- Recent submissions / completed documents
- Account / workspace settings

**Filesystem:**

```bash
# App files (PDFs, uploads) — path may be ./docuseal or /mnt/data/docuseal per compose
sudo du -sh /opt/docuseal/docuseal /mnt/data/docuseal 2>/dev/null
sudo find /opt/docuseal/docuseal /mnt/data/docuseal -maxdepth 2 -type d 2>/dev/null | head -20

# Postgres data dir (common pilot layouts)
sudo du -sh /opt/docuseal/pg_data /mnt/data/docuseal-pg 2>/dev/null
```

**Database (optional, read-only counts):**

```bash
docker exec docuseal-postgres psql -U postgres -d docuseal -c \
  "SELECT 'templates' AS entity, count(*) FROM templates
   UNION ALL SELECT 'submissions', count(*) FROM submissions;" \
  2>/dev/null || echo "Adjust container name / DB name from Step 1.1"
```

### 1.4 Pre-cutover checklist

- [ ] Current image tag and uptime documented
- [ ] Volume host paths documented (`docuseal` app data + `postgres` data)
- [ ] Template/submission counts recorded (UI or SQL)
- [ ] `.env` backed up securely off-repo (`cp .env .env.backup.$(date +%F)` on VPS only)
- [ ] VPS load acceptable (`uptime` — prefer load &lt; 12 before `compose up` / image pull)
- [ ] Decision: **migrate paths** to `/mnt/data/docuseal` + `/mnt/data/docuseal-pg` *or* keep existing mounts and only update compose env/image (update `DOCUSEAL_DATA_DIR` / `POSTGRES_DATA_DIR` in `.env` accordingly)

### 1.5 Staging compose on VPS (no Caddy, no DNS)

When load is safe and audit is complete:

```bash
cd /opt/docuseal
# Copy docker-compose.sign.yml and .env.example from this repo; merge into existing .env
docker compose -f docker-compose.sign.yml config   # validate merge
docker compose -f docker-compose.sign.yml pull
# Prefer: docker compose -f docker-compose.sign.yml up -d --no-deps app   # after reviewing postgres impact
```

Use `docker compose ... up -d` only after confirming volume paths — **one** `docuseal-pilot` container on `127.0.0.1:3095`.

---

## Step 2 — DNS (HOLD FOR GIDEON HITL)

**Status: DO NOT CREATE OR CHANGE RECORDS until Gideon approves.**

| Field | Value |
|-------|--------|
| Name | `sign.cleantechhub.net` |
| Type | `A` (preferred) **or** `CNAME` to existing apex/wildcard target |
| Target | Public IPv4 of `opencode-vps` (confirm with `curl -4 ifconfig.me` on VPS) |
| TTL | 300s for cutover window, raise after stable |

Pre-check (no change):

```bash
dig +short sign.cleantechhub.net
```

After HITL approval, create the record in the DNS provider, wait for propagation, then proceed to Step 3.

---

## Step 3 — Caddy, validate, reload, smoke tests, backups

### 3.1 Install Caddy snippet (HITL)

```bash
sudo cp /path/from/git/Caddyfile.sign.cleantechhub.net /etc/caddy/snippets/sign.cleantechhub.net.caddy
# Or append the site block to /etc/caddy/Caddyfile per your fleet pattern.
```

### 3.2 Validate and reload Caddy

```bash
sudo caddy validate --config /etc/caddy/Caddyfile
sudo systemctl reload caddy
# If your unit uses a different pattern:
# sudo caddy reload --config /etc/caddy/Caddyfile
```

### 3.3 Smoke-test checklist (after DNS resolves)

| # | Test | Expected |
|---|------|----------|
| 1 | `curl -sS -o /dev/null -w '%{http_code}\n' https://sign.cleantechhub.net/up` | `200` |
| 2 | Browser login / setup page loads over HTTPS | No CSRF/422 loops |
| 3 | Create a test template | Saves successfully |
| 4 | Send test signature (self or test email) | Signer completes flow |
| 5 | Download completed PDF | File opens, signatures visible |
| 6 | Audit log / submission history | Entry for test sign |
| 7 | Large upload (&lt; 25MB) | Succeeds (Caddy `request_body` limit) |

Local upstream check (anytime):

```bash
curl -sS -o /dev/null -w 'localhost /up → %{http_code}\n' http://127.0.0.1:3095/up
```

### 3.4 B2 backup inclusion

Include these paths in the existing **Backblaze B2** (restic/kopia/rclone) job for `opencode-vps`:

| Path | Contents |
|------|----------|
| `/mnt/data/docuseal` | App data (`/data/docuseal` in container) |
| `/mnt/data/docuseal-pg` | PostgreSQL 18 data (if migrated) |
| `/opt/docuseal/docuseal` | Legacy app data (until migrated and verified) |
| `/opt/docuseal/pg_data` | Legacy Postgres data (until migrated) |
| `/opt/docuseal/.env` | Env file (**encrypt at rest** in backup vault; not in git) |

After cutover, run a **manual backup** and confirm restore procedure for DocuSeal data + DB volume.

---

## Step 4 — Rollback

### 4.1 Fast rollback (keep DNS, disable public vhost)

```bash
# Comment out or remove the sign.cleantechhub.net block in /etc/caddy/Caddyfile
sudo caddy validate --config /etc/caddy/Caddyfile
sudo systemctl reload caddy
```

Service remains on `http://127.0.0.1:3095` via SSH tunnel.

### 4.2 Application rollback (image / compose)

```bash
cd /opt/docuseal
# Restore previous compose + .env from backup
docker compose -f docker-compose.yml up -d
docker ps --filter name=docuseal
curl -sS -o /dev/null -w '%{http_code}\n' http://127.0.0.1:3095/up
```

### 4.3 Data rollback

If new volumes were introduced and data was copied:

- Stop stack: `docker compose down`
- Re-point compose mounts to previous host paths
- Start stack and re-run Step 1.2–1.3 checks

### 4.4 DNS rollback (HITL)

Remove or repoint `sign.cleantechhub.net` A/CNAME record in DNS provider.

---

## HITL sign-off (Gideon)

- [ ] Step 1 audit complete; data paths and counts accepted
- [ ] VPS load &lt; 12; single-container policy confirmed
- [ ] Step 2 DNS applied and propagated
- [ ] Step 3 Caddy validated/reloaded; smoke tests passed
- [ ] Step 3.4 B2 paths updated; backup verified
- [ ] Rollback steps acknowledged