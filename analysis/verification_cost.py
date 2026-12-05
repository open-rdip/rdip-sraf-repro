"""N7. Selective verification cost model.

The question: verification is expensive, so can the completeness predictors
from N1/N3 triage which studies to attempt, and how much compute does that
save for how much coverage?

The answer turns on a cost structure that is adversarial to triage. On this
corpus a build that fails fails fast, at a median of 57s, while a build that
succeeds runs to completion at a median of 352s. Compute is therefore
concentrated in exactly the studies a triage rule must not skip, which caps
what any predictor can save before the predictor's quality is even considered.

Every number in section 8's cost paragraph comes from here. Regenerate with:

    python3 analysis/verification_cost.py

Outputs analysis/verification_cost.{md,csv}.
"""
from __future__ import annotations

import csv
import glob
import json
import re
import statistics as st
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parent.parent
# Run as a script, sys.path[0] is analysis/, not the repo root, so the
# instrument adapters are not importable. This silently cost the criterion
# predictors on the first run; the failure is now loud (see below).
import sys
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))
SEED = 20261122
N_PERM = 2000


def load() -> list[dict]:
    """Attempted studies only: a study never attempted has no cost to model."""
    out = []
    for f in sorted(glob.glob(str(REPO / "validation/results/*.json"))):
        d = json.loads(Path(f).read_text())
        sid = str(d.get("study_id", ""))
        if not re.match(r"^study\d{3}$", sid):
            continue
        b = d.get("build") or {}
        if not b.get("attempted"):
            continue
        out.append({
            "sid": sid,
            "dur": float(d.get("duration_s") or 0.0),
            "resolve": bool(b.get("resolve_success")),
            "build": bool(b.get("build_success")),
            "fair_r": float((d.get("fair_r") or {}).get("total_score") or 0.0),
        })
    return out


def attach_instruments(rows: list[dict]) -> list[str]:
    """Add criterion-level predictors. Missing instruments degrade, not crash."""
    added = []
    try:
        from analysis.instruments import sraf, howfairis_fs
    except Exception as e:
        raise RuntimeError(
            "instrument adapters did not import, so the criterion predictors "
            f"would be silently missing from the cost model: {e!r}") from e
    lvl = {"absent": 0.0, "partial": 0.5, "full": 1.0, "fail": 0.0, "pass": 1.0}
    try:
        sf = sraf.frame().scores
        for r in rows:
            if r["sid"] in sf.index:
                r["sraf_licence"] = lvl.get(str(sf.loc[r["sid"], "lvl::Software licence"]), 0.0)
        added.append("sraf_licence")
    except Exception as e:
        raise RuntimeError(f"sraf licence predictor unavailable: {e!r}") from e
    try:
        hf = howfairis_fs.frame().scores
        for r in rows:
            if r["sid"] in hf.index:
                r["howfairis"] = float(hf.loc[r["sid"], "howfairis_total"])
                r["hf_licence"] = lvl.get(str(hf.loc[r["sid"], "lvl::Software licence"]), 0.0)
        added += ["howfairis", "hf_licence"]
    except Exception as e:
        raise RuntimeError(f"howfairis predictors unavailable: {e!r}") from e
    return added


def curve(rows, order, outcome):
    """Walk a ranking, returning (cumulative compute fraction, coverage fraction)."""
    tot_c = sum(r["dur"] for r in rows)
    tot_s = sum(1 for r in rows if r[outcome]) or 1
    c = s = 0.0
    xs, ys = [0.0], [0.0]
    for r in order:
        c += r["dur"]
        s += 1 if r[outcome] else 0
        xs.append(c / tot_c)
        ys.append(s / tot_s)
    return np.array(xs), np.array(ys)


def auc(xs, ys) -> float:
    return float(np.trapezoid(ys, xs)) if hasattr(np, "trapezoid") else float(np.trapz(ys, xs))


def coverage_at(xs, ys, budget) -> float:
    return float(np.interp(budget, xs, ys))


def budget_for(xs, ys, cov) -> float:
    i = int(np.searchsorted(ys, cov))
    return float(xs[min(i, len(xs) - 1)])


def main() -> None:
    rng = np.random.default_rng(SEED)
    rows = load()
    extra = attach_instruments(rows)
    preds = ["fair_r"] + [p for p in extra if p in rows[0]]
    missing = [p for p in extra if p not in rows[0]]
    assert not missing, f"predictors attached but absent from rows: {missing}"
    assert len(preds) >= 4, f"expected 4 predictors, got {preds}" 

    A = ["# N7. Selective verification cost model", "",
         f"{len(rows)} attempted studies, "
         f"{sum(r['dur'] for r in rows)/3600:.2f}h of verification wall-clock. "
         f"Regenerate with `python3 analysis/verification_cost.py`.", ""]

    A += ["## Why the cost structure caps triage", "",
          "| outcome | n success | n fail | compute on successes | compute on failures | median cost success | median cost failure |",
          "|---|---:|---:|---:|---:|---:|---:|"]
    tot = sum(r["dur"] for r in rows)
    for o in ("resolve", "build"):
        S = [r for r in rows if r[o]]
        F = [r for r in rows if not r[o]]
        cs, cf = sum(r["dur"] for r in S), sum(r["dur"] for r in F)
        A.append(f"| `{o}` | {len(S)} | {len(F)} | {cs/3600:.2f}h ({cs/tot*100:.1f}%) | "
                 f"{cf/3600:.2f}h ({cf/tot*100:.1f}%) | "
                 f"{st.median([r['dur'] for r in S]):.0f}s | {st.median([r['dur'] for r in F]):.0f}s |")
    A += ["", "The compute on failures is the **entire budget a perfect oracle could save**. "
              "A predictor saves some fraction of that, never more.", ""]

    csv_rows = []
    for o in ("resolve", "build"):
        A += [f"## Triage curves, `{o}`", "",
              "Rank studies by a predictor, attempt in that order, stop at a compute budget. "
              "Coverage is the fraction of all successes captured. Random is the mean over "
              f"{N_PERM} permutations; oracle attempts successes cheapest-first and is the "
              "best any ranking can do.", "",
              "| ranking | AUC | coverage @25% | @50% | @75% | budget for 80% | for 90% |",
              "|---|---:|---:|---:|---:|---:|---:|"]

        orders = {}
        orders["oracle"] = (sorted([r for r in rows if r[o]], key=lambda r: r["dur"])
                            + sorted([r for r in rows if not r[o]], key=lambda r: r["dur"]))
        for p in preds:
            orders[p] = sorted(rows, key=lambda r: (-r.get(p, 0.0), r["dur"]))
        orders["cheapest first"] = sorted(rows, key=lambda r: r["dur"])

        accum = []
        for _ in range(N_PERM):
            idx = rng.permutation(len(rows))
            xs, ys = curve(rows, [rows[i] for i in idx], o)
            accum.append((auc(xs, ys), coverage_at(xs, ys, .25),
                          coverage_at(xs, ys, .50), coverage_at(xs, ys, .75)))
        rnd = np.mean(np.array(accum), axis=0)

        for name, order in orders.items():
            xs, ys = curve(rows, order, o)
            a = auc(xs, ys)
            row = [name, a, coverage_at(xs, ys, .25), coverage_at(xs, ys, .50),
                   coverage_at(xs, ys, .75), budget_for(xs, ys, .80), budget_for(xs, ys, .90)]
            A.append(f"| {name} | {a:.3f} | {row[2]:.1%} | {row[3]:.1%} | {row[4]:.1%} | "
                     f"{row[5]:.1%} | {row[6]:.1%} |")
            csv_rows.append([o] + row)
        A.append(f"| _random (mean of {N_PERM})_ | {rnd[0]:.3f} | {rnd[1]:.1%} | {rnd[2]:.1%} | "
                 f"{rnd[3]:.1%} | - | - |")
        csv_rows.append([o, "random", *rnd, "", ""])
        A.append("")

    out_md = REPO / "analysis/verification_cost.md"
    out_md.write_text("\n".join(A) + "\n")
    with open(REPO / "analysis/verification_cost.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["outcome", "ranking", "auc", "cov@25", "cov@50", "cov@75", "budget@80", "budget@90"])
        w.writerows(csv_rows)
    print("\n".join(A))
    print(f"[verification_cost] wrote {out_md}")


if __name__ == "__main__":
    main()
