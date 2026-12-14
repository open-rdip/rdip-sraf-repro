#!/usr/bin/env python3
"""Identify the ORIGINAL authors' repository by reading each candidate's README.

Name heuristics cannot separate the two sides: replicators name their repository
after the paper they reproduce, and GitHub usernames rarely contain surnames.
A README does separate them. The original authors' README announces the paper.
The replicators' README announces a reproduction OF that paper.

For each candidate this fetches the README with a treeless clone (cheap: no
blobs beyond the one file) and scores it:

  +8  the original paper's title appears in the README, near-verbatim
  +3  strong token overlap with the original title
  -8  the README describes itself as a reproduction, replication or challenge entry
  -3  the replication report's own title appears

Resumable: results are cached, so a run that times out can simply be re-run.
Nothing is written to the manifest; `confirmed` stays a human decision.
"""
import csv, json, os, re, shutil, subprocess, sys, time
from collections import OrderedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADMITTED = os.path.join(ROOT, "validation", "n10_admitted.csv")
REPOS    = os.path.join(ROOT, "validation", "n10_repos.csv")
CACHE    = os.path.join(os.path.expanduser("~"), ".n10_readme_cache.json")
WORK     = os.path.join(os.path.expanduser("~"), "rdchk")
OUT      = os.path.join(ROOT, "validation", "n10_repos_proposed.md")

READMES = ["README.md","README.rst","README.txt","readme.md","Readme.md","README"]
# Only SELF-descriptions count. Original authors routinely write "reproduce the
# results in our paper", so a bare "reproduce" must not be taken as a confession.
REPRO_RE = re.compile(
    r"(reproduc\w+\s+(of|study|report)\b|replicat\w+\s+of\b|re-?implementation\s+of\b"
    r"|\bmlrc\b|\brescience\b|reproducibility\s+challenge|^\s*#\s*\[re\]|\[re\]\s)", re.I)
STOP = set("""a an the of and or for to in on with without using via by from at as is are be
this that these those we our their its it new novel into over under toward towards""".split())

def toks(s):
    return {t for t in re.split(r"[^a-z0-9]+", (s or "").lower()) if t and t not in STOP and len(t) > 2}

def orig_title(cite):
    m = re.search(r"[“\"]([^”\"]{10,200})[”\"]", cite or "")
    return m.group(1) if m else (cite or "")[:120]

def fetch_readme(url, cache):
    if url in cache: return cache[url]
    d = os.path.join(WORK, re.sub(r"[^A-Za-z0-9]+", "_", url))
    txt = ""
    try:
        shutil.rmtree(d, ignore_errors=True)
        p = subprocess.run(["git","clone","--quiet","--depth","1","--filter=blob:none",
                            "--no-checkout",url,d], capture_output=True, timeout=90,
                           env={**os.environ,"GIT_TERMINAL_PROMPT":"0"})
        if p.returncode == 0:
            for name in READMES:
                q = subprocess.run(["git","-C",d,"show",f"HEAD:{name}"],
                                   capture_output=True, text=True, timeout=45)
                if q.returncode == 0 and q.stdout.strip():
                    txt = q.stdout[:4000]; break
        else:
            txt = "__CLONE_FAILED__"
    except Exception as e:
        txt = f"__ERROR__ {e}"
    finally:
        shutil.rmtree(d, ignore_errors=True)
    cache[url] = txt
    json.dump(cache, open(CACHE,"w"))
    return txt

def norm(s): return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()

def score(readme, ot, rt):
    ev, s = [], 0
    if readme.startswith("__CLONE_FAILED__"): return -99, ["repository does not clone"]
    if readme.startswith("__ERROR__"):        return -99, ["fetch error"]
    if not readme.strip():                    return -1,  ["no README"]
    head, nr = readme[:1200], norm(readme)
    if norm(ot) and norm(ot) in nr:
        s += 8; ev.append("README states the original paper's title")
    else:
        ov = toks(ot) & toks(readme)
        if len(ov) >= max(2, len(toks(ot))//2):
            s += 3; ev.append(f"README overlaps the original title on {sorted(ov)[:5]}")
    if REPRO_RE.search(head):
        s -= 8; ev.append("README calls itself a reproduction or challenge entry")
    if norm(rt) and norm(rt)[:60] in nr:
        s -= 3; ev.append("README states the replication's title")
    return s, ev

def main():
    cache = json.load(open(CACHE)) if os.path.exists(CACHE) else {}
    os.makedirs(WORK, exist_ok=True)
    admitted = {r["rescience_dir"]: r for r in csv.DictReader(open(ADMITTED))}
    by = OrderedDict()
    for r in csv.DictReader(open(REPOS)):
        if r["url"]: by.setdefault(r["rescience_dir"], []).append(r)

    budget = float(sys.argv[1]) if len(sys.argv) > 1 else 150.0
    t0, fetched, pending = time.time(), 0, 0
    for d, cands in by.items():
        for c in cands:
            if c["url"] in cache: continue
            if time.time() - t0 > budget: pending += 1; continue
            fetch_readme(c["url"], cache); fetched += 1
    if pending:
        print(f"fetched {fetched} this run, {pending} still to do; re-run to continue")
        return 2

    out = ["# Proposed ORIGINAL-code repository, decided from each README", "",
           "Mark `confirmed`=ORIGINAL on the chosen row in `validation/n10_repos.csv`,",
           "then run `python3 scripts/n10_build_manifest.py`.", ""]
    manual = []
    for d, cands in by.items():
        a = admitted[d]; ot = orig_title(a["original_cite"]); rt = a["replication_title"]
        scored = sorted(((*score(cache.get(c["url"],""), ot, rt), c["url"]) for c in cands),
                        key=lambda x: -x[0])
        out += [f"\n## {d}", f"- original paper: {ot[:130]}"]
        best = scored[0]
        tie = len(scored) > 1 and scored[1][0] == best[0]
        if best[0] <= 0 or tie:
            out.append("\n**NEEDS A HUMAN CALL.**" if not tie else "\n**TIED, needs a human call.**")
            manual.append(d)
        else:
            out.append(f"\n**proposed: {best[2]}**")
        for s, ev, u in scored:
            out.append(f"  {'->' if u == best[2] and best[0] > 0 and not tie else '  '} [{s:+d}] {u}")
            out.append(f"       {'; '.join(ev) or 'no signal'}")
    open(OUT,"w").write("\n".join(out) + "\n")
    print(f"studies with candidates : {len(by)}")
    print(f"proposed from README    : {len(by) - len(manual)}")
    print(f"need a human call       : {len(manual)}")
    for d in manual: print(f"    {d}")
    print(f"\nwrote {OUT}")
    return 0

if __name__ == "__main__":
    sys.exit(main())
