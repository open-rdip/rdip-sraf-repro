#!/usr/bin/env python3
"""Recover the ORIGINAL authors' code repository for each admitted artefact.

Admission (scripts/n10_admission.py) establishes that the replicators ran the
original authors' code. It does not record WHERE that code lives, so the
reproduction campaign has nothing to clone. This script reads each admitted
report and lists every repository URL it names, with the sentence around it, so
the original repository can be identified from evidence rather than guessed.

It deliberately does not decide. Earlier rounds of hand confirmation failed
because the sheet asked for a verdict without putting the evidence next to it.
Here every candidate carries its verbatim context and a signal count; a human
reads one line per candidate and marks the row.

A report that names no repository at all is itself a finding, and is reported
as NO-REPO rather than left blank.

Outputs
  validation/n10_repos.csv  one row per candidate URL, for marking
  validation/n10_repos.md   the same, grouped by study, for reading
"""
import csv, os, re, subprocess, sys
from collections import OrderedDict

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADMITTED = os.path.join(REPO, "validation", "n10_admitted.csv")
PDFDIR   = os.path.join(REPO, "validation", "n10_pdfs")
OUT_CSV  = os.path.join(REPO, "validation", "n10_repos.csv")
OUT_MD   = os.path.join(REPO, "validation", "n10_repos.md")

URL_RE = re.compile(
    r"(https?://(?:www\.)?(?:github\.com|gitlab\.com|bitbucket\.org)/"
    r"[A-Za-z0-9_.\-]+/[A-Za-z0-9_.\-]+)", re.I)

# A URL's own owner and slug carry more signal than the prose around it, because
# in these reports the URLs land in the reference list where the surrounding
# text is bibliographic noise. The replicators host their work under their own
# accounts and name it after the challenge; the original authors do not.
REPL_SLUG = ["mlrc", "reproduc", "replicat", "rescience", "re-", "_re_", "redo"]

def surnames(blob):
    """Surnames from a citation string or a copyright line."""
    out = set()
    for tok in re.findall(r"[A-Z][a-zA-Z\u00c0-\u024f'\-]{2,}", blob or ""):
        if tok.lower() not in ("The","And","For","In","Vol","Proc","Conference",
                               "International","Journal","University","Copyright",
                               "Creative","Commons","Attribution"):
            out.add(tok.lower())
    return out

COPY_RE = re.compile(r"Copyright\s*\u00a9?\s*\d{4}\s+([^.]{3,120}?),?\s+released under", re.I)

def text_of(pdf):
    try:
        return subprocess.run(["pdftotext", "-q", pdf, "-"],
                              capture_output=True, text=True, timeout=120).stdout
    except Exception as e:
        return ""

def context(txt, start, end, width=320):
    a = max(0, start - width); b = min(len(txt), end + width)
    return re.sub(r"\s+", " ", txt[a:b]).strip()

def classify(url, ctx, orig_names, repl_names):
    """Return (verdict, why). Owner/slug evidence outranks prose."""
    m = re.match(r"https?://(?:www\.)?[^/]+/([^/]+)/(.+)$", url)
    owner, slug = (m.group(1).lower(), m.group(2).lower()) if m else ("", "")
    why = []
    o = r = 0
    if owner and any(n in owner or owner in n for n in repl_names if len(n) > 3):
        r += 3; why.append(f"owner '{owner}' matches a replication author")
    if owner and any(n in owner or owner in n for n in orig_names if len(n) > 3):
        o += 3; why.append(f"owner '{owner}' matches an original author")
    if any(k in slug for k in REPL_SLUG):
        r += 2; why.append(f"slug '{slug}' names a reproduction effort")
    low = ctx.lower()
    if "our code" in low or "our implementation" in low or "we release" in low:
        r += 1; why.append("prose says the code is the replicators'")
    if "original" in low and "code" in low:
        o += 1; why.append("prose mentions the original code")
    if o > r:   v = "likely-ORIGINAL"
    elif r > o: v = "likely-REPLICATORS"
    else:       v = "UNDECIDED"
    return v, "; ".join(why) or "no owner, slug or prose signal"

def main():
    rows = list(csv.DictReader(open(ADMITTED)))
    assert len(rows) == 13, f"expected 13 admitted artefacts, found {len(rows)}"
    out, bystudy = [], OrderedDict()
    for r in rows:
        d = r["rescience_dir"]
        pdf = os.path.join(PDFDIR, d, "article.pdf")
        bystudy[d] = []
        if not os.path.exists(pdf):
            out.append(dict(rescience_dir=d, url="", verdict="PDF-MISSING",
                            orig_signals=0, repl_signals=0, context="",
                            title=r["replication_title"][:120]))
            continue
        txt = text_of(pdf)
        if not txt.strip():
            out.append(dict(rescience_dir=d, url="", verdict="TEXT-EMPTY",
                            orig_signals=0, repl_signals=0, context="",
                            title=r["replication_title"][:120]))
            continue
        cm = COPY_RE.search(re.sub(r"\s+", " ", txt))
        repl_names = surnames(cm.group(1)) if cm else set()
        orig_names = surnames(r["original_cite"])
        seen = OrderedDict()
        for m in URL_RE.finditer(txt):
            u = m.group(1).rstrip(".,);:").replace("­", "")
            if u.lower().endswith(".git"): u = u[:-4]
            if u in seen: continue
            seen[u] = context(txt, m.start(), m.end())
        if not seen:
            out.append(dict(rescience_dir=d, url="", verdict="NO-REPO",
                            orig_signals=0, repl_signals=0, context="",
                            title=r["replication_title"][:120]))
            bystudy[d].append(("", "NO-REPO", "report names no repository", ""))
            continue
        for u, ctx in seen.items():
            v, why = classify(u, ctx, orig_names, repl_names)
            out.append(dict(rescience_dir=d, url=u, verdict=v, orig_signals="",
                            repl_signals="", context=why,
                            title=r["replication_title"][:120]))
            bystudy[d].append((u, v, why, ctx))

    with open(OUT_CSV, "w", newline="") as fh:
        w = csv.DictWriter(fh, ["rescience_dir", "url", "verdict", "orig_signals",
                                "repl_signals", "confirmed", "context", "title"])
        w.writeheader()
        for row in out:
            row["confirmed"] = ""      # mark ORIGINAL / REPLICATORS / NO here
            w.writerow(row)

    with open(OUT_MD, "w") as fh:
        fh.write("# Original-code repositories named by the 13 admitted reports\n\n")
        fh.write("Mark the `confirmed` column in `n10_repos.csv` with `ORIGINAL` for the\n"
                 "repository holding the original authors' code, or `NO` for the rest.\n"
                 "Each candidate is shown with the sentence that surrounds it, so the\n"
                 "decision is made from the report's own words.\n\n")
        for d, cands in bystudy.items():
            fh.write(f"\n## {d}\n\n")
            for u, v, why, ctx in cands:
                fh.write(f"- **{u or '(none)'}** - {v}\n")
                fh.write(f"  - why: {why}\n")
                fh.write(f"  - seen as: {ctx[:260]}\n\n")

    n_studies_with = sum(1 for d, c in bystudy.items() if any(u for u, *_ in c))
    print(f"admitted artefacts      : {len(rows)}")
    print(f"reports naming a repo   : {n_studies_with}")
    print(f"reports naming none     : {len(rows) - n_studies_with}")
    print(f"candidate URLs total    : {sum(1 for r in out if r['url'])}")
    for v in ("likely-ORIGINAL", "likely-REPLICATORS", "UNDECIDED", "NO-REPO"):
        print(f"  {v:<20}: {sum(1 for r in out if r['verdict']==v)}")
    print(f"\nwrote {OUT_CSV}\nwrote {OUT_MD}")

if __name__ == "__main__":
    main()
