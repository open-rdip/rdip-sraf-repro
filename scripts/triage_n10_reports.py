#!/usr/bin/env python3
"""Triage N10 candidates by reading their replication reports.

This does NOT decide admission. It reads each report and flags the two things
a human then confirms, so the reading goes from 40 reports to the handful the
signals disagree on.

W.2 gate: did the replicators run the ORIGINAL authors' code, or re-implement?
A from-scratch re-implementation is evidence the original artifact FAILED, so
admitting one inverts the comparison. Reports say this in prose, not metadata.

Envelope: result_repro/validation_manifest.yaml needs a released checkpoint,
small auto-downloading data, an exact eval command and one 48GB GPU. MLRC
reports usually state what the replicators used, which is the cheapest
available signal for whether the engine can attempt the artifact at all.

The report PDFs are Git LFS objects, so raw.githubusercontent returns a 132
byte pointer rather than a PDF. They are fetched through the LFS batch API.

    python scripts/triage_n10_reports.py --limit 5
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = "https://raw.githubusercontent.com/ReScience/{repo}/master/{path}"
LFS = "https://github.com/ReScience/{repo}.git/info/lfs/objects/batch"

USED_AUTHORS_CODE = [
    r"authors?['’]?\s+(code|implementation|repositor|codebase)",
    r"original\s+(code|implementation|repositor|codebase|source)",
    r"code\s+(provided|released|published)\s+by\s+the\s+authors",
    r"publicly\s+available\s+(code|implementation)",
    r"we\s+(use|used|ran|run|forked|cloned)\s+the\s+(official|original|authors)",
    r"official\s+implementation",
]
REIMPLEMENTED = [
    r"\bre-?implement(ed|ation)?\b",
    r"\bfrom\s+scratch\b",
    r"\bwrote\s+our\s+own\b",
    r"no\s+code\s+(was\s+)?(available|provided|released)",
    r"code\s+(was\s+)?not\s+(available|provided|released)",
]
COMPUTE = [
    r"\b(\d+)\s*[x×]\s*(A100|V100|RTX|GTX|T4|P100|TPU|GPU)",
    r"\b(single|one)\s+(GPU|A100|V100|RTX|GTX|T4)",
    r"\bGPU\s*hours?\b", r"\bcompute\s+requirements?\b",
    r"\b(trained|training)\s+for\s+\d+\s+(hours?|days?)",
    r"\bCoLab\b|\bColab\b", r"\bcheckpoint", r"\bpre-?trained\s+weights?\b",
]


def get(url: str, data: bytes | None = None, headers: dict | None = None):
    req = urllib.request.Request(url, data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=45) as fh:
            return fh.read()
    except Exception as exc:
        print(f"    fetch failed {url[:70]}: {exc}", file=sys.stderr)
        return None


PDF_DIR = None        # set by --pdf-dir; a local mirror of the report PDFs


def fetch_pdf(repo: str, path: str) -> bytes | None:
    """Return the report PDF, preferring a local mirror.

    The Git LFS batch API on github.com is blocked from some networks, which
    makes the online path unusable there. --pdf-dir lets the reports be
    fetched once on a machine with access and read from disk thereafter.
    The expected layout mirrors the repository: <pdf-dir>/<rescience_dir>/article.pdf
    """
    if PDF_DIR:
        local = os.path.join(PDF_DIR, path)
        if os.path.exists(local):
            with open(local, "rb") as fh:
                return fh.read()
        return None
    blob = get(RAW.format(repo=repo, path=path))
    if not blob:
        return None
    if not blob.startswith(b"version https://git-lfs"):
        return blob                                    # already a real PDF
    m = re.search(rb"oid sha256:([0-9a-f]+)\s+size (\d+)", blob)
    if not m:
        return None
    oid, size = m.group(1).decode(), int(m.group(2))
    body = json.dumps({"operation": "download", "transfers": ["basic"],
                       "objects": [{"oid": oid, "size": size}]}).encode()
    meta = get(LFS.format(repo=repo), body,
               {"Accept": "application/vnd.git-lfs+json",
                "Content-Type": "application/vnd.git-lfs+json"})
    if not meta:
        return None
    href = (json.loads(meta)["objects"][0]
            .get("actions", {}).get("download", {}).get("href"))
    return get(href) if href else None


def pdf_text(blob: bytes) -> str:
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as fh:
        fh.write(blob)
        p = fh.name
    try:
        out = subprocess.run(["pdftotext", p, "-"], capture_output=True,
                             timeout=90)
        return out.stdout.decode("utf-8", "replace")
    except Exception:
        return ""
    finally:
        os.unlink(p)


def hits(text: str, pats: list[str], n: int = 3) -> list[str]:
    found = []
    for pat in pats:
        for m in re.finditer(pat, text, re.I):
            a, b = max(0, m.start() - 70), min(len(text), m.end() + 70)
            found.append(" ".join(text[a:b].split()))
            if len(found) >= n:
                return found
    return found


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--inp", default=os.path.join(ROOT, "validation", "n10_shortlist.csv"))
    ap.add_argument("--out", default=os.path.join(ROOT, "validation", "n10_triage.csv"))
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--pdf-dir", default=os.environ.get("N10_PDF_DIR"),
                    help="read report PDFs from this local mirror instead of "
                         "the network (layout: <dir>/<rescience_dir>/article.pdf)")
    ap.add_argument("--resume", action="store_true",
                    help="skip rows already carrying a verdict in --out, and "
                         "merge the new ones into it. Lets the 40 reports be "
                         "fetched in chunks across several shell calls.")
    args = ap.parse_args()

    global PDF_DIR
    PDF_DIR = args.pdf_dir
    if PDF_DIR:
        if not os.path.isdir(PDF_DIR):
            print(f"  --pdf-dir does not exist: {PDF_DIR}")
            return 2
        print(f"  reading report PDFs from {PDF_DIR}")

    rows = list(csv.DictReader(open(args.inp, encoding="utf-8")))

    def key(d):
        return (d.get("rescience_dir") or "").strip() or (d.get("arxiv_id") or "").strip()

    done = {}
    if args.resume and os.path.exists(args.out):
        for d in csv.DictReader(open(args.out, encoding="utf-8")):
            if (d.get("authors_code", "").strip()
                    and d.get("authors_code") != "FETCH-FAILED" and key(d)):
                done[key(d)] = d
        print(f"  resume: {len(done)} already triaged, {len(rows) - len(done)} to go")

    todo = [r for r in rows if key(r) not in done]
    if args.limit:
        todo = todo[:args.limit]
    rows_out = rows
    rows = todo
    if not rows:
        print("  nothing left to triage")
        if done:
            cols = list(next(iter(done.values())).keys())
            with open(args.out, "w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
                w.writeheader()
                w.writerows([done[key(r)] for r in rows_out if key(r) in done])
        return 0

    for i, r in enumerate(rows, 1):
        repo = "MLRC" if r["source"].startswith("mlrc") else "articles"
        path = f"{r['rescience_dir']}/article.pdf"
        blob = fetch_pdf(repo, path)
        text = pdf_text(blob) if blob else ""
        if not text:
            # A failed download must never be reported as a finding. Earlier
            # this produced "NO-SIGNAL-read-it", which is indistinguishable
            # from a report that genuinely says nothing.
            r["authors_code"] = "FETCH-FAILED"
            r["evidence_used"] = r["evidence_reimpl"] = r["compute_notes"] = ""
            r["report_chars"] = 0
            print(f"  [{i}/{len(rows)}] {'FETCH-FAILED':<22} "
                  f"{r['replication_title'][:46]}", flush=True)
            continue
        used = hits(text, USED_AUTHORS_CODE)
        reimp = hits(text, REIMPLEMENTED)
        comp = hits(text, COMPUTE, n=4)
        if used and not reimp:
            verdict = "likely-AUTHORS-CODE"
        elif reimp and not used:
            verdict = "likely-REIMPLEMENTED"
        elif used and reimp:
            verdict = "MIXED-read-it"
        else:
            verdict = "NO-SIGNAL-read-it"
        r["authors_code"] = verdict
        r["evidence_used"] = " || ".join(used)[:600]
        r["evidence_reimpl"] = " || ".join(reimp)[:600]
        r["compute_notes"] = " || ".join(comp)[:600]
        r["report_chars"] = len(text)
        print(f"  [{i}/{len(rows)}] {verdict:<22} {r['replication_title'][:46]}",
              flush=True)

    fresh = {key(r): r for r in rows}
    merged = []
    for r in rows_out:
        k = key(r)
        if k in fresh:
            merged.append(fresh[k])
        elif k in done:
            merged.append(done[k])
    assert len(merged) >= len(rows), "merge lost rows"

    cols = list(rows[0].keys())
    with open(args.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(merged)

    from collections import Counter
    print(f"\n  -> {args.out}  ({len(merged)} rows total)")
    for v, n in Counter(r["authors_code"] for r in merged).most_common():
        print(f"    {n:>3}  {v}")
    print("\n  Every verdict is a FIRST PASS. 'likely-AUTHORS-CODE' still needs a")
    print("  human to confirm the quoted sentence means what it appears to.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
