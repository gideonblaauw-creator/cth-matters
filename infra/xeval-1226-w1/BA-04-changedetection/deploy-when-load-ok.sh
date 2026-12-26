#!/usr/bin/env bash
# BA-04 pre-flight deploy gate for opencode-vps (or any host with /mnt/data).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

LOAD_CAP="${LOAD_CAP:-12}"
MIN_DATA_FREE_GB="${MIN_DATA_FREE_GB:-5}"
DATA_MOUNT="${DATA_MOUNT:-/mnt/data}"
COMPOSE_FILES=(-f docker-compose.yml)
COMPOSE_PROFILES=()

usage() {
  cat <<'EOF'
Usage: ./deploy-when-load-ok.sh [--with-playwright] [--dry-run]

Pre-flight checks (abort if any fail):
  - 1-minute load average < 12 (override: LOAD_CAP)
  - /mnt/data free space >= 5 GiB (override: MIN_DATA_FREE_GB, DATA_MOUNT)
  - Docker available; compose files valid

Then: docker compose up -d (changedetection only by default)

Options:
  --with-playwright   Also start sockpuppet browser stack (extra RAM).
  --dry-run           Run checks only; do not start containers.
EOF
}

DRY_RUN=0
while [[ $# -gt 0 ]]; do
  case "$1" in
    --with-playwright)
      COMPOSE_FILES+=(-f docker-compose.playwright.yml)
      COMPOSE_PROFILES+=(--profile playwright)
      shift
      ;;
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "Unknown argument: $1" >&2
      usage
      exit 2
      ;;
  esac
done

load_1m="$(awk '{print $1}' /proc/loadavg)"
load_ok="$(awk -v l="$load_1m" -v cap="$LOAD_CAP" 'BEGIN { print (l < cap) ? 1 : 0 }')"
if [[ "$load_ok" != "1" ]]; then
  echo "ABORT: 1m load ${load_1m} >= cap ${LOAD_CAP}. Try again when load < ${LOAD_CAP}." >&2
  exit 1
fi
echo "OK: load_1m=${load_1m} (< ${LOAD_CAP})"

if [[ ! -d "$DATA_MOUNT" ]]; then
  echo "ABORT: data mount ${DATA_MOUNT} does not exist." >&2
  exit 1
fi

free_kb="$(df -Pk "$DATA_MOUNT" | awk 'NR==2 {print $4}')"
free_gb="$(awk -v k="$free_kb" 'BEGIN { printf "%.2f", k/1024/1024 }')"
need_kb=$((MIN_DATA_FREE_GB * 1024 * 1024))
if (( free_kb < need_kb )); then
  echo "ABORT: ${DATA_MOUNT} free ${free_gb} GiB < required ${MIN_DATA_FREE_GB} GiB." >&2
  exit 1
fi
echo "OK: ${DATA_MOUNT} free ${free_gb} GiB (>= ${MIN_DATA_FREE_GB} GiB)"

mkdir -p "${CHANGEDETECTION_DATASTORE_HOST_PATH:-/mnt/data/changedetection/datastore}"

if ! command -v docker >/dev/null 2>&1; then
  echo "ABORT: docker not installed." >&2
  exit 1
fi

if [[ ! -f .env ]]; then
  echo "WARN: .env missing — copy .env.example and set CHANGEDETECTION_* paths." >&2
fi

docker compose "${COMPOSE_FILES[@]}" config >/dev/null
echo "OK: docker compose config valid"

if [[ "$DRY_RUN" == "1" ]]; then
  echo "DRY RUN: pre-flight passed; not starting containers."
  exit 0
fi

docker compose "${COMPOSE_FILES[@]}" "${COMPOSE_PROFILES[@]}" up -d
docker compose "${COMPOSE_FILES[@]}" ps
echo ""
echo "Next (on VPS): open UI at http://127.0.0.1:${CHANGEDETECTION_HOST_PORT:-5005}, create API key, run:"
echo "  CHANGEDETECTION_API_KEY=... python3 seed_watchers.py"