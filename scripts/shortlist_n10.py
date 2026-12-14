#!/usr/bin/env python3
"""Rank the harvested replications as N10 candidates.

Ranks only. It cannot decide the two things that actually admit a row, and
pretending otherwise would be the failure mode paper_notes W.6 warns about.

What it scores
--------------
* venue of the ORIGINAL paper, parsed from the replication's citation string
* year of the original, against the corpus window
* whether an arXiv id is recoverable, which is how the original repository is
  usually found

What it cannot score
--------------------
* `authors_code`: whether the replicators ran the ORIGINAL authors' code or
  re-implemented. W.2 makes this the inclusion criterion, and it inverts the
  test when wrong: a from-scratch re-implementation is evidence the original
  artifact FAILED, so admitting one would compare the corpus against papers
  whose code also did not work. Only the report says.
* the compute envelope. result_repro/validation_manifest.yaml requires a
  released checkpoint, small auto-downloading data, an exact eval command and
  one 48GB GPU. MLRC reports usually state what the replicators used, which is
  the cheapest signal available, but it has to be read.

    python scripts/shortlist_n10.py
"""
from __future__ import annotations

import argparse
import csv
import os
import re
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

#: Venues the 96-study corpus is drawn from, weighted by how squarely a paper
#: there matches it. Vision and NLP research first, since the corpus is mostly
#: Papers-with-Code vision and NLP.
VENUE_TIER = {
    "CVPR": 3, "ICCV": 3, "ECCV": 3, "NEURIPS": 3, "NEURAL INFORMATION": 3,
    "ICML": 3, "ICLR": 3, "ACL": 3, "EMNLP": 3, "NAACL": 3,
    "AAAI": 2, "IJCAI": 2, "WACV": 2, "BMVC": 2, "COLING": 2,
    "KDD": 1, "SIGIR": 1, "RECSYS": 1, "WWW": 1, "CIKM": 1,
    "TMLR": 1, "JMLR": 1, "TPAMI": 1,
}
VENUE_RE = re.compile("|".join(rf"\b{v}\b" for v in VENUE_TIER), re.I)
YEAR_RE = re.compile(r"\b(19|20)\d{2}\b")
ARXIV_RE = re.compile(r"(?:arxiv[:./]|abs/)\s*(\d{4}\.\d{4,5})", re.I)

#: The corpus is recent ML. A replication of a 2013 paper is a different animal.
YEAR_MIN, YEAR_MAX = 2017, 2024


def venue_of(cite: str) -> tuple[str, int]:
    m = VENUE_RE.search(cite or "")
    if not m:
        return "", 0
    key = m.group(0).upper()
    return key, VENUE_TIER.get(key, 0)


def year_of(cite: str) -> int | None:
    years = [int(y) for y in YEAR_RE.findall(cite or "")] if cite else []
    years = [int(m) for m in re.findall(r"\b((?:19|20)\d{2})\b", cite or "")]
    return max(years) if years else None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--inp", default=os.path.join(ROOT, "validation",
                                                  "rescience_candidates.csv"))
    ap.add_argument("--out", default=os.path.join(ROOT, "validation",
                                                  "n10_shortlist.csv"))
    ap.add_argument("--top", type=int, default=40)
    args = ap.parse_args()

    rows = list(csv.DictReader(open(args.inp, encoding="utf-8")))
    for r in rows:
        cite = r.get("original_cite", "")
        v, tier = venue_of(cite)
        y = year_of(cite)
        in_window = bool(y and YEAR_MIN <= y <= YEAR_MAX)
        arx = ARXIV_RE.search((r.get("original_url") or "") + " " +
                              (r.get("original_doi") or "") + " " + cite)
        r["venue"] = v
        r["venue_tier"] = tier
        r["year"] = y or ""
        r["in_year_window"] = "yes" if in_window else "no"
        r["arxiv_id"] = arx.group(1) if arx else ""
        r["score"] = tier * 2 + (1 if in_window else 0) + (1 if arx else 0)

    rows.sort(key=lambda r: (-r["score"], r["venue"], str(r["year"])))
    keep = [r for r in rows if r["venue_tier"] > 0][:args.top]

    cols = ["score", "venue", "venue_tier", "year", "in_year_window", "arxiv_id",
            "source", "replication_title", "original_cite", "original_doi",
            "original_url", "review_url", "authors_code", "repo_url",
            "rescience_dir"]
    with open(args.out, "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(keep)

    print(f"  {len(rows)} candidates in, {len(keep)} with a recognised venue -> {args.out}\n")
    print("  venue distribution of the shortlist:")
    for v, n in Counter(r["venue"] for r in keep).most_common():
        print(f"    {n:>3}  {v}")
    print(f"\n  in the {YEAR_MIN}-{YEAR_MAX} window: "
          f"{sum(1 for r in keep if r['in_year_window']=='yes')} of {len(keep)}")
    print(f"  with a recoverable arXiv id: {sum(1 for r in keep if r['arxiv_id'])}")
    print("\n  top 20 by score:")
    print(f"  {'sc':>3} {'venue':<10}{'yr':<6}{'title':<58}")
    for r in keep[:20]:
        t = r["replication_title"].replace("[Re] ", "")[:56]
        print(f"  {r['score']:>3} {r['venue']:<10}{str(r['year']):<6}{t}")
    print("\n  NEXT, and neither is automatable:")
    print("   1. read each report for the W.2 statement that the replicators ran")
    print("      the ORIGINAL authors' code (authors_code column)")
    print("   2. read it again for the compute the replicators needed, against")
    print("      the single-GPU envelope in result_repro/validation_manifest.yaml")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
