#!/usr/bin/env bash
# Idempotent VPS installer for Docling + OCRmyPDF + Tesseract (BA-02).
# Do NOT run when host load is high or disk is low; script aborts with clear message.
set -euo pipefail

LOAD_CAP="${LOAD_CAP:-12.0}"
OPT_FREE_GB_MIN="${OPT_FREE_GB_MIN:-15}"
ROOT_FREE_GB_MIN="${ROOT_FREE_GB_MIN:-20}"
VENV_NAME="${VENV_NAME:-docling}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MARKER="${SCRIPT_DIR}/.installed-docling-ocrmypdf-vps"

log() { printf '[%s] %s\n' "$(date -u +%Y-%m-%dT%H:%M:%SZ)" "$*"; }
die() { log "ERROR: $*"; exit 1; }

preflight() {
  local load_1m
  load_1m=$(awk '{print $1}' /proc/loadavg)
  awk -v l="$load_1m" -v cap="$LOAD_CAP" 'BEGIN{exit !(l < cap)}' \
    || die "1-min load ${load_1m} >= cap ${LOAD_CAP}; retry when load < ${LOAD_CAP}"

  local opt_avail_kb root_avail_kb
  opt_avail_kb=$(df -k /opt 2>/dev/null | awk 'NR==2 {print $4}' || echo 0)
  root_avail_kb=$(df -k / | awk 'NR==2 {print $4}')
  local opt_avail_gb=$((opt_avail_kb / 1024 / 1024))
  local root_avail_gb=$((root_avail_kb / 1024 / 1024))
  [[ "${root_avail_gb}" -ge "${ROOT_FREE_GB_MIN}" ]] \
    || die "free space on / is ${root_avail_gb}GB (< ${ROOT_FREE_GB_MIN}GB required)"

  if [[ "${opt_avail_gb}" -lt "${OPT_FREE_GB_MIN}" ]]; then
    log "WARN: /opt free ${opt_avail_gb}GB < ${OPT_FREE_GB_MIN}GB; preferring /mnt/data for venv/TMPDIR"
    USE_MNT=1
  else
    USE_MNT=0
  fi
}

select_paths() {
  if [[ "${USE_MNT}" -eq 1 ]] && [[ -d /mnt/data ]]; then
    VENV_DIR="/mnt/data/venvs/${VENV_NAME}"
    export TMPDIR="${TMPDIR:-/mnt/data/tmp}"
  else
    VENV_DIR="/opt/docling-venv"
    export TMPDIR="${TMPDIR:-/opt/docling-tmp}"
  fi
  mkdir -p "$(dirname "${VENV_DIR}")" "${TMPDIR}"
  chmod 1777 "${TMPDIR}" 2>/dev/null || true
}

apt_packages() {
  if command -v apt-get >/dev/null 2>&1; then
    if ! dpkg -s tesseract-ocr tesseract-ocr-eng tesseract-ocr-spa ghostscript qpdf python3-venv python3-pip >/dev/null 2>&1; then
      log "Installing system packages (tesseract, ghostscript, qpdf, python3-venv)..."
      export DEBIAN_FRONTEND=noninteractive
      sudo apt-get update -qq
      sudo apt-get install -y -qq \
        tesseract-ocr tesseract-ocr-eng tesseract-ocr-spa \
        ghostscript qpdf python3-venv python3-pip
    else
      log "System packages already present"
    fi
  else
    log "apt-get not found; assuming tesseract/ghostscript/qpdf are preinstalled"
  fi
}

venv_install() {
  if [[ -x "${VENV_DIR}/bin/python" ]] && [[ -f "${MARKER}" ]]; then
    log "Venv ${VENV_DIR} already provisioned ($(cat "${MARKER}"))"
    return 0
  fi
  log "Creating venv at ${VENV_DIR}"
  python3 -m venv "${VENV_DIR}"
  # shellcheck source=/dev/null
  source "${VENV_DIR}/bin/activate"
  pip install -q --upgrade pip wheel
  pip install -q --index-url https://download.pytorch.org/whl/cpu torch torchvision
  pip install -q ocrmypdf docling
  date -u +%Y-%m-%dT%H:%M:%SZ > "${MARKER}"
  log "Pinned: $(pip freeze | grep -E '^(docling|ocrmypdf|torch|torchvision)==' | tr '\n' ' ')"
}

self_check_smoke() {
  # shellcheck source=/dev/null
  source "${VENV_DIR}/bin/activate"
  export SMOKE_ROOT="${SCRIPT_DIR}"
  log "Self-check: imports"
  python -c "import ocrmypdf, docling; print('imports OK')"
  log "Self-check: citation validator tests"
  python -m unittest discover -s "${SCRIPT_DIR}" -p 'test_*.py' -q
  if [[ -f "${SCRIPT_DIR}/fixtures/ba02-synthetic-2page.pdf" ]]; then
    log "Self-check: ocrmypdf round-trip on committed/regenerated fixture"
    out="${TMPDIR}/ba02-selfcheck.ocr.pdf"
    ocrmypdf --skip-text --language eng+spa --optimize 0 \
      "${SCRIPT_DIR}/fixtures/ba02-synthetic-2page.pdf" "${out}"
    python "${SCRIPT_DIR}/run_docling_extract.py"
    log "Self-check OK (fixture processed)"
  else
    log "Self-check: generating minimal fixture"
    pip install -q reportlab pymupdf pillow
    python "${SCRIPT_DIR}/generate_synthetic_fixture.py"
    out="${TMPDIR}/ba02-selfcheck.ocr.pdf"
    ocrmypdf --skip-text --language eng+spa --optimize 0 \
      "${SCRIPT_DIR}/fixtures/ba02-synthetic-2page.pdf" "${out}"
    python "${SCRIPT_DIR}/run_docling_extract.py"
    log "Self-check OK (generated fixture processed)"
  fi
}

main() {
  preflight
  select_paths
  apt_packages
  venv_install
  self_check_smoke
  log "Install complete. Activate: source ${VENV_DIR}/bin/activate"
  log "TMPDIR=${TMPDIR}"
}

main "$@"