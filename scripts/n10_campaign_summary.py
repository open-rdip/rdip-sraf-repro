#!/usr/bin/env python3
"""Funnel for the badged-contrast campaign, with resource limits held apart.

Section 6.3 of the journal extension states in print that the envelope "is
applied after admission, as a separate filter, and its exclusions are counted
separately so that a resource limit is never confused with a reproduction
failure: a run stopped at the limit is recorded as a resource exclusion, never
as a failure to reproduce."

result_repro/run_all.py does not make that distinction. It records a run that
exceeded its timeout as status "run_failed" with reason "run_timeout", which is
the same bucket as a genuine artefact failure. That vocabulary is kept as it is,
because the Section 6.2 corpus figures were produced with it and must not shift
underneath a published number. This script applies the distinction for the
campaign instead, at reporting time.

Outcome classes
  ran_not_compared    the experiment ran, but no claimed value was recorded for
                      that study, so there was nothing to compare it against.
                      run_all.py cannot tell this apart from a run that produced
                      no metric: both come back as no_metric_in_log. The manifest
                      says which studies had an empty `claimed`, so the two are
                      separated here.
  reproduced          obtained value matched the claim within tolerance
  not_reproduced      the run completed and the number did not match
  artefact_failure    the artefact stopped the run (clone, setup, no command)
  resource_exclusion  the run hit the 12 GPU-hour ceiling or the disk cap
  harness_failure     our own harness stopped the run

The denominator for any reproduction rate is the admitted set minus the
resource exclusions, and that denominator is printed rather than left implied.
"""
import csv, json, os, re, sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUMMARY = os.path.join(ROOT, "result_repro", "results", "summary.json")
OUT_MD  = os.path.join(ROOT, "validation", "n10_campaign.md")

RESOURCE_REASONS = {"run_timeout", "setup_timeout", "disk_cap", "oom", "out_of_memory"}
HARNESS_REASONS  = {"harness", "missing_dependency", "exception"}

def classify(row, no_claim_ids=frozenset()):
    st, why = row.get("status", ""), (row.get("reason") or "").lower()
    if st == "reproduced":
        return "reproduced", why
    if "no_metric_in_log" in why and row.get("study_id") in no_claim_ids:
        return "ran_not_compared", "ran; no claimed value recorded yet"
    if any(k in why for k in RESOURCE_REASONS):
        return "resource_exclusion", why
    if any(k in why for k in HARNESS_REASONS):
        return "harness_failure", why
    if st == "run_failed":
        return "artefact_failure", why
    return "not_reproduced", why

def main():
    if not os.path.exists(SUMMARY):
        sys.exit(f"no campaign results yet: {SUMMARY}\n"
                 "run result_repro/run_n10.sbatch first")
    blob = json.load(open(SUMMARY))
    # run_all.py writes {"summary": {...}, "rows": [...]}; tolerate a bare list.
    rows = blob.get("rows", []) if isinstance(blob, dict) else blob
    rows = [r for r in rows if isinstance(r, dict)
            and str(r.get("study_id", "")).startswith("n10_")]
    if not rows:
        sys.exit("summary.json holds no n10_* rows; was the n10 manifest used?")

    # which studies went into the campaign with no claimed value
    no_claim = set()
    man = os.path.join(ROOT, "result_repro", "manifest_n10.yaml")
    if os.path.exists(man):
        sid = None
        for line in open(man):
            m = re.match(r"- study_id:\s*\"([^\"]+)\"", line)
            if m: sid, seen = m.group(1), False
            if sid and re.match(r"\s*claimed:\s*\[\]\s*$", line): no_claim.add(sid)

    classes = Counter()
    detail = []
    for r in rows:
        c, why = classify(r, no_claim)
        classes[c] += 1
        detail.append((r["study_id"], c, why, r.get("status", "")))

    attempted = len(rows)
    excluded = classes["resource_exclusion"]
    denom = attempted - excluded

    lines = ["# Badged-contrast campaign outcome", "",
             f"Admitted artefacts attempted: **{attempted}**", "",
             "| outcome | n |", "|---|---:|"]
    for k in ("reproduced", "ran_not_compared", "not_reproduced",
              "artefact_failure", "resource_exclusion", "harness_failure"):
        lines.append(f"| {k.replace('_',' ')} | {classes[k]} |")
    lines += ["",
              f"Resource exclusions are **{excluded}**, and they are not counted as",
              f"reproduction failures. Any reproduction rate below therefore has a",
              f"denominator of **{denom}**, not {attempted}.", ""]
    if denom:
        lines.append(f"Reproduced: **{classes['reproduced']} of {denom}** "
                     f"({100*classes['reproduced']/denom:.1f}%).")
    else:
        lines.append("No study ran inside the envelope, so no rate is estimable.")
    lines += ["", "## Per study", "", "| study | outcome | status | reason |",
              "|---|---|---|---|"]
    for sid, c, why, st in sorted(detail):
        lines.append(f"| {sid} | {c.replace('_',' ')} | {st} | {why or '-'} |")

    with open(OUT_MD, "w") as fh:
        fh.write("\n".join(lines) + "\n")
    for k, v in classes.most_common():
        print(f"  {k:<20}: {v}")
    print(f"\nattempted {attempted}, resource exclusions {excluded}, denominator {denom}")
    print(f"wrote {OUT_MD}")

if __name__ == "__main__":
    main()
