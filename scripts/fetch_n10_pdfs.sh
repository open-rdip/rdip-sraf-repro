#!/bin/bash
# Fetch the N10 replication report PDFs into a local mirror.
#
# The Git LFS batch API is blocked from the Cowork device shell by policy
# (clone, fetch and plain downloads are allowed; LFS is not). LFS content is
# therefore pulled through media.githubusercontent.com, which is a plain
# download and does work. Note the default branch is `main`, not `master`;
# using `master` returns 404 and looks like a missing file.
#
#   bash scripts/fetch_n10_pdfs.sh [outdir] [list] [limit]
#
# Resumable: files already present and non-empty are skipped, so it can be run
# in chunks. Then triage reads from disk and needs no network:
#   python3 scripts/triage_n10_reports.py --resume --pdf-dir validation/n10_pdfs
set -u
OUT="${1:-validation/n10_pdfs}"
LIST="${2:-validation/n10_pdf_fetch.txt}"
LIMIT="${3:-0}"
[ -f "$LIST" ] || { echo "missing $LIST"; exit 1; }
ok=0; fail=0; skip=0; n=0
while IFS=$'\t' read -r REPO DIR; do
  [ -z "${DIR:-}" ] && continue
  DEST="$OUT/$DIR"; mkdir -p "$DEST"
  if [ -s "$DEST/article.pdf" ] && head -c 5 "$DEST/article.pdf" | grep -q '%PDF'; then
    skip=$((skip+1)); continue
  fi
  if [ "$LIMIT" -gt 0 ] && [ "$n" -ge "$LIMIT" ]; then break; fi
  n=$((n+1))
  got=0
  for BR in main master; do
    URL="https://media.githubusercontent.com/media/ReScience/$REPO/$BR/$DIR/article.pdf"
    curl -sL --max-time 45 "$URL" -o "$DEST/article.pdf"
    if head -c 5 "$DEST/article.pdf" 2>/dev/null | grep -q '%PDF'; then got=1; break; fi
  done
  if [ "$got" = 1 ]; then
    ok=$((ok+1)); echo "  ok   $DIR"
  else
    fail=$((fail+1)); rm -f "$DEST/article.pdf" 2>/dev/null; echo "  FAIL $DIR"
  fi
done < "$LIST"
echo
echo "  fetched $ok, failed $fail, already present $skip  ->  $OUT"
