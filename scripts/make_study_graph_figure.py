#!/usr/bin/env python3
"""Render one real study graph as a paper figure.

Nothing here is drawn by hand. Paper-derived triples come from the project's
own rag_pipeline.mapper.map_extraction, the same function that built every
graph in the corpus; repository-derived facts come from the deterministic
sweep in analysis/repo_facts_corpus.json. The figure is a filtered view: a
real study graph runs to several hundred triples and is unreadable at page
width, so one instance per class is drawn with a count of the remainder.

    python3 scripts/make_study_graph_figure.py --study study011 \
        --out ../SRAF_EXT/figures/study_graph_example.pdf
"""
from __future__ import annotations
import argparse, html, json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

PAPER, REPO, HUB = "#2B6CB0", "#B7791F", "#2D3748"


def esc(t, cap: int = 26) -> str:
    t = str(t)
    if len(t) > cap:
        t = t[: cap - 1].rstrip() + "\u2026"
    return html.escape(t, quote=False)


def node(nid, cls, label, colour, extra=0):
    more = f'<BR/><FONT POINT-SIZE="10" COLOR="#718096">+{extra} more</FONT>' if extra else ""
    return (f'  "{nid}" [shape=none, margin=0, label=<'
            f'<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="5" '
            f'COLOR="{colour}" BGCOLOR="white">'
            f'<TR><TD><FONT POINT-SIZE="11" COLOR="{colour}"><B>{esc(cls, 26)}</B></FONT></TD></TR>'
            f'<TR><TD><FONT POINT-SIZE="12">{esc(label)}{more}</FONT></TD></TR>'
            f'</TABLE>>];\n')


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--study", default="study011")
    ap.add_argument("--out", default=os.path.join(ROOT, "figures", "study_graph_example.pdf"))
    ap.add_argument("--extractor", default="gpt-5")
    a = ap.parse_args()

    ext_path = os.path.join(ROOT, "data", "extractions", f"{a.study}__{a.extractor}.json")
    with open(ext_path) as fh:
        ext = json.load(fh)
    meta = ext.get("metadata") or {}

    from rag_pipeline.mapper import map_extraction
    g = map_extraction(a.study, meta)
    n_paper_triples = len(g)

    repo = {x["study_id"]: x for x in
            json.load(open(os.path.join(ROOT, "analysis", "repo_facts_corpus.json")))}[a.study]
    val = json.load(open(os.path.join(ROOT, "validation", "results", f"{a.study}.json")))

    def first(seq, *keys, default="(none)"):
        if not seq:
            return default, 0
        it = seq[0]
        for k in keys:
            if isinstance(it, dict) and it.get(k):
                return it[k], len(seq) - 1
        return (str(it)[:28], len(seq) - 1)

    ds_p, ds_pn = first(meta.get("datasets"), "name")
    hp_p, hp_pn = first(meta.get("hyperparameters"), "name")
    me_p, me_pn = first(meta.get("methods"), "name")
    dep_p, dep_pn = first(meta.get("dependencies"), "name")
    ev = (meta.get("evaluation_results") or [{}])[0]
    ev_lbl = f"{ev.get('metric','?')} = {ev.get('value','?')}"
    ev_n = max(0, len(meta.get("evaluation_results") or []) - 1)

    sd_r, sd_rn = first(repo.get("seeds"), "value")
    hp_r, hp_rn = first(repo.get("hyperparameters"), "canonical", "name")
    ds_r, ds_rn = first(repo.get("datasets"), "canonical", "name")
    py = (val.get("python") or {}).get("used", "?")
    arts = ", ".join(sorted((val.get("artifacts") or {}).get("by_type", {}).keys()))
    commit = (val.get("repo_meta") or {}).get("commit_hash", "")[:12]

    d = ['digraph G {', '  rankdir=TB; bgcolor="transparent"; splines=spline;',
         '  node [fontname="Helvetica"]; edge [fontname="Helvetica", fontsize=11, color="#A0AEC0"];',
         '  graph [fontname="Helvetica", ranksep=0.75, nodesep=0.16];']
    d.append(node("proj", "rdip:ResearchProject", a.study, HUB))
    d.append(node("act", "rdip:DataAnalysisActivity", "training and evaluation", HUB))
    d.append(node("recipe", "rdip:ExecutionRecipe", "run command + setup steps", HUB))

    d.append('  subgraph cluster_repo {')
    d.append(f'    label=<<FONT POINT-SIZE="12" COLOR="{REPO}"><B>repository-derived, deterministic</B></FONT>>;')
    d.append(f'    style=dashed; color="{REPO}"; margin=10;')
    d.append(node("env", "rdip:ComputingEnvironment", f"Python {py}", REPO))
    d.append(node("spec", "rdip:EnvironmentSpec", arts or "(none)", REPO))
    d.append(node("seed", "rdip:RandomSeed", f"value {sd_r}", REPO, sd_rn))
    d.append(node("hpr", "rdip:Parameter", hp_r, REPO, hp_rn))
    d.append(node("dsr", "rdip:Dataset", ds_r, REPO, ds_rn))
    for u, v in [("env", "seed"), ("seed", "hpr"), ("hpr", "dsr")]:
        d.append(f'    "{u}" -> "{v}" [style=invis];')
    d.append('  }')

    d.append('  subgraph cluster_paper {')
    d.append(f'    label=<<FONT POINT-SIZE="12" COLOR="{PAPER}"><B>paper-derived, language model</B></FONT>>;')
    d.append(f'    style=dashed; color="{PAPER}"; margin=10;')
    d.append(node("meth", "rdip:Method", me_p, PAPER, me_pn))
    d.append(node("hpp", "rdip:Parameter", hp_p, PAPER, hp_pn))
    d.append(node("dsp", "rdip:Dataset", ds_p, PAPER, ds_pn))
    d.append(node("evr", "rdip:EvaluationResult", ev_lbl, PAPER, ev_n))
    d.append(node("dep", "rdip:SoftwareDependency", f"{dep_p} (no version)", PAPER, dep_pn))
    for u, v in [("meth", "hpp"), ("hpp", "dsp"), ("dsp", "evr"), ("evr", "dep")]:
        d.append(f'    "{u}" -> "{v}" [style=invis];')
    d.append('  }')

    for s, t, lbl in [("proj", "act", "hasActivity"), ("act", "recipe", "hasRecipe"),
                      ("act", "env", "usedEnv"), ("env", "spec", "hasSpec"),
                      ("act", "seed", "hasSeed"), ("act", "hpr", "hasParam"),
                      ("act", "dsr", "used"), ("act", "meth", "implements"),
                      ("act", "hpp", "hasParam"), ("act", "dsp", "used"),
                      ("act", "evr", "generated"), ("env", "dep", "dependsOn")]:
        d.append(f'  "{s}" -> "{t}" [label="{lbl}"];')
    d.append('}')

    dot = "\n".join(d)
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    dot_path = os.path.splitext(a.out)[0] + ".dot"
    with open(dot_path, "w") as fh:
        fh.write(dot)
    subprocess.run(["dot", "-Tpdf", dot_path, "-o", a.out], check=True)
    print(f"  {a.study}: {n_paper_triples} paper-derived triples from map_extraction, "
          f"repo commit {commit}")
    print(f"  wrote {a.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
