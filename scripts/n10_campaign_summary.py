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
  recipe_not_obtained the engine produced no runnable command, so no experiment
                      was attempted. Jointly a property of the artefact and of
                      the extractor, and not attributable to either from the log
                      alone. Counted apart from artefact_failure for that reason.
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
RESULTS = os.path.join(ROOT, "result_repro", "results")
SUMMARY = os.path.join(RESULTS, "summary.json")
# One JSON per study, written by run_all.py as it goes. These are the source of
# truth for the campaign, because summary.json is rewritten whole on every
# invocation of run_all.py: the campaign runs as a Slurm array, one invocation
# per study, so the last task to finish leaves a summary.json describing only
# itself. The per-study rows do not collide.
ROWS    = os.path.join(RESULTS, "rows")
OUT_MD  = os.path.join(ROOT, "validation", "n10_campaign.md")

RESOURCE_REASONS = {"run_timeout", "setup_timeout", "disk_cap", "oom", "out_of_memory"}
HARNESS_REASONS  = {"harness", "missing_dependency", "exception"}
# No run command is NOT an artefact failure on its own. The recipe is written by
# a 24B open-weight model, because the cluster reaches no external API, and
# Section 5.2 shows the extractor is a larger source of variation than the
# artefact. So "no run command" means either the artefact documents none, which
# is a finding, or this extractor could not find one that exists, which is a
# limit of our automation. The log cannot tell them apart, so the campaign
# reports the class and does not assign blame.
RECIPE_REASONS   = {"recipe", "placeholder"}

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
    if any(k in why for k in RECIPE_REASONS):
        return "recipe_not_obtained", why
    if st == "run_failed":
        return "artefact_failure", why
    return "not_reproduced", why

def main():
    rows, seen = [], set()
    import glob
    for f in sorted(glob.glob(os.path.join(ROWS, "n10_*.json"))):
        try:
            r = json.load(open(f))
        except Exception as e:
            print(f"  warning: {os.path.basename(f)} unreadable: {e}")
            continue
        if isinstance(r, dict) and r.get("study_id"):
            rows.append(r); seen.add(r["study_id"])
    # Fall back to summary.json only for studies the rows directory lacks.
    if os.path.exists(SUMMARY):
        blob = json.load(open(SUMMARY))
        extra = blob.get("rows", []) if isinstance(blob, dict) else blob
        for r in extra or []:
            if (isinstance(r, dict) and str(r.get("study_id", "")).startswith("n10_")
                    and r["study_id"] not in seen):
                rows.append(r); seen.add(r["study_id"])
    rows = [r for r in rows if str(r.get("study_id", "")).startswith("n10_")]
    if not rows:
        sys.exit(f"no campaign results yet in {ROWS}\n"
                 "run result_repro/run_n10.sbatch first")

    # Studies in the manifest that carry a repository but produced no row at all
    # never ran. Report them rather than silently shrinking the denominator.
    import re as _re
    want = set()
    man = os.path.join(ROOT, "result_repro", "manifest_n10.yaml")
    if os.path.exists(man):
        sid = None
        for line in open(man):
            m = _re.match(r"- study_id:\s*\"([^\"]+)\"", line)
            if m: sid = m.group(1)
            if sid and _re.match(r'\s*repo_url:\s*"[^"]+"', line): want.add(sid)
    missing = sorted(want - seen)
    if missing:
        print(f"  NOTE: {len(missing)} resolved studies produced no row: "
              + ", ".join(missing))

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
              "artefact_failure", "recipe_not_obtained", "resource_exclusion",
              "harness_failure"):
        lines.append(f"| {k.replace('_',' ')} | {classes[k]} |")
    lines += ["",
              f"Recipes not obtained: **{classes['recipe_not_obtained']}**. The"
              " extractor is Mistral-24B, served locally because the cluster reaches"
              " no external API. Whether each is an artefact that documents no run"
              " command or an extractor that missed one is not decidable from the"
              " log, so these are reported apart from artefact failures.", "",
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
