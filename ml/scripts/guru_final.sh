#!/usr/bin/env bash
# Final step for the teacher study (D-35) + teacher-correction recalibration (D-36), one command.
#   bash scripts/guru_final.sh <Google-Form-CSV>            -> reports/tables + reports/figures (E10, E11), then checks
#   bash scripts/guru_final.sh <Google-Form-CSV> --dry-run  -> runs/<ts>_guru_dryrun/ only (nothing in reports/)
# Never modifies data/processed/guru_study/ (key.csv is read only). Run from ml/.
set -euo pipefail
CSV="${1:?pakai: bash scripts/guru_final.sh <csv-jawaban-formulir> [--dry-run]}"
PY=.venv/bin/python
[ -f "$CSV" ] || { echo "CSV tidak ditemukan: $CSV"; exit 1; }
if [ "${2:-}" = "--dry-run" ]; then
  OUT="runs/$(date +%Y%m%d-%H%M)_guru_dryrun"; mkdir -p "$OUT"
  $PY scripts/guru_study_analyze.py --responses "$CSV" --tables "$OUT" --figures "$OUT"
  $PY scripts/teacher_correction_recal.py --d35-responses "$CSV" --out "$OUT"
  echo "dry run -> $OUT (tidak ada yang ditulis ke reports/)"; exit 0
fi
$PY scripts/guru_study_analyze.py --responses "$CSV"
$PY scripts/teacher_correction_recal.py --d35-responses "$CSV"
$PY -m ruff check src tests scripts
$PY scripts/check_numbers.py | tail -1
$PY -m pytest -q 2>&1 | tail -1
git status --short reports/ ../README.md ../docs/cac/final/TANYA_JAWAB.md
echo "Selesai. Berikutnya: tulis angka E10/E11 (dengan CI, label 'studi awal guru, D-35, data CV') di README dan Q&A,"
echo "jalankan check_numbers lagi, commit, push main."
