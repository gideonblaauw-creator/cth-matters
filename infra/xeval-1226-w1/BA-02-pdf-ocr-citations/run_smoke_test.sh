#!/usr/bin/env bash
# Live smoke test for BA-02 (managed VM). Writes metrics beside this script.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="${ROOT}/.venv-smoke"
FIXTURES="${ROOT}/fixtures"
METRICS="${ROOT}/.smoke-metrics.env"

rm -f "${METRICS}"
mkdir -p "${FIXTURES}"

if [[ ! -x "${VENV}/bin/python" ]]; then
  python3 -m venv "${VENV}"
fi
# shellcheck source=/dev/null
source "${VENV}/bin/activate"
pip install -q --upgrade pip wheel
pip install -q --index-url https://download.pytorch.org/whl/cpu torch torchvision
pip install -q reportlab pymupdf pillow ocrmypdf docling

python -c "import ocrmypdf, docling; print('imports OK')"

rss_mb() {
  grep -E '^VmRSS:' "/proc/${1}/status" | awk '{printf "%d", $2/1024}'
}

START_TOTAL=$(date +%s.%N)
RSS_BEFORE_MB=$(rss_mb $$)

GEN_START=$(date +%s.%N)
python "${ROOT}/generate_synthetic_fixture.py"
GEN_END=$(date +%s.%N)

INPUT_PDF="${FIXTURES}/ba02-synthetic-2page.pdf"
OCR_PDF="${FIXTURES}/ba02-synthetic-2page.ocr.pdf"

OCR_START=$(date +%s.%N)
ocrmypdf --skip-text --language eng+spa --optimize 0 "${INPUT_PDF}" "${OCR_PDF}"
OCR_END=$(date +%s.%N)

DOC_START=$(date +%s.%N)
export SMOKE_ROOT="${ROOT}"
python "${ROOT}/run_docling_extract.py" &
DOC_PID=$!
DOC_PEAK_MB=0
while kill -0 "${DOC_PID}" 2>/dev/null; do
  cur=$(rss_mb "${DOC_PID}" 2>/dev/null || echo 0)
  if [[ "${cur}" -gt "${DOC_PEAK_MB}" ]]; then
    DOC_PEAK_MB="${cur}"
  fi
  sleep 0.25
done
wait "${DOC_PID}"
DOC_END=$(date +%s.%N)

END_TOTAL=$(date +%s.%N)
RSS_AFTER_MB=$(rss_mb $$)
DISK_AVAIL_MB=$(df -m "${ROOT}" | awk 'NR==2 {print $4}')

{
  echo "PYTHON=$(python -V 2>&1)"
  echo "OCR_VERSION=$(ocrmypdf --version 2>&1)"
  echo "TESSERACT_VERSION=$(tesseract --version 2>&1 | head -1)"
  pip freeze | grep -E '^(docling|ocrmypdf|torch|torchvision|pymupdf|reportlab)==' | while read -r line; do
    key="${line%%==*}"
    val="${line#*==}"
    upper=$(echo "$key" | tr '[:lower:]' '[:upper:]')
    echo "PIP_${upper}=${val}"
  done
  awk -v a="$GEN_END" -v b="$GEN_START" 'BEGIN{printf "TIME_GEN_SEC=%.2f\n", a-b}'
  awk -v a="$OCR_END" -v b="$OCR_START" 'BEGIN{printf "TIME_OCR_SEC=%.2f\n", a-b}'
  awk -v a="$DOC_END" -v b="$DOC_START" 'BEGIN{printf "TIME_DOCLING_SEC=%.2f\n", a-b}'
  awk -v a="$END_TOTAL" -v b="$START_TOTAL" 'BEGIN{printf "TIME_TOTAL_SEC=%.2f\n", a-b}'
  echo "RSS_BEFORE_MB=${RSS_BEFORE_MB}"
  echo "RSS_AFTER_MB=${RSS_AFTER_MB}"
  echo "RSS_DOCLING_PEAK_MB=${DOC_PEAK_MB}"
  echo "DISK_AVAIL_MB=${DISK_AVAIL_MB}"
  echo "INPUT_BYTES=$(stat -c%s "${INPUT_PDF}")"
  echo "OCR_BYTES=$(stat -c%s "${OCR_PDF}")"
} > "${METRICS}"

python -m unittest discover -s "${ROOT}" -p 'test_*.py' -q
echo "Smoke metrics written to ${METRICS}"