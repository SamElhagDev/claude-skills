#!/usr/bin/env python3
"""Extract keywords from a job description and match them against a resume."""
import argparse
import json
import re
import sys
from pathlib import Path

from _paths import refuse_repo_output

TOKEN_RE = re.compile(r"[A-Za-z0-9.#+/]+")

STOPWORDS = set("""
a about above after again against all also am an and any are as at be because been before being below
between both but by can could did do does doing down during each few for from further had has have having
he her here hers him his how i if in into is it its itself just me more most my no nor not now of off on
once only or other our ours out over own same she should so some such than that the their theirs them then
there these they this those through to too under until up us very was we were what when where which while
who whom why will with would you your yours etc eg ie via per within without among able like including
include includes plus will want need needs well new get across using use used
experience team work works working years year ability abilities strong stronger skills skill role roles
job position candidate candidates looking join growing responsibilities requirements required requirement
preferred qualifications qualification knowledge understanding excellent good great proven demonstrated
familiarity hands-on solid ideal opportunity company us every day least five three two one
senior junior engineer engineers mentor others value clear communication professional
""".split())
# Words kept out of the stopword set above only where they could be real keywords.
STOPWORDS -= {"senior", "junior", "engineer", "engineers"}


def _tokens(text: str) -> list:
    out = []
    for raw in TOKEN_RE.findall(text):
        tok = raw.strip("/").rstrip(".")
        if tok.startswith("."):
            tok = "." + tok.lstrip(".")
        else:
            tok = tok.lstrip(".")
        if len(tok) < 1 or not re.search(r"[A-Za-z]", tok):
            continue
        out.append(tok)
    return out


def extract_keywords(job_text: str, top_n: int = 40) -> list:
    counts, first, display = {}, {}, {}
    for i, tok in enumerate(_tokens(job_text)):
        key = tok.lower()
        if key in STOPWORDS or (len(key) == 1 and key not in ("c", "r")):
            continue
        counts[key] = counts.get(key, 0) + 1
        if key not in first:
            first[key] = i
            display[key] = tok
    ranked = sorted(counts, key=lambda k: (-counts[k], first[k]))
    return [display[k] for k in ranked[:top_n]]


def _strings(obj):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, dict):
        for v in obj.values():
            yield from _strings(v)
    elif isinstance(obj, (list, tuple)):
        for v in obj:
            yield from _strings(v)


def match_keywords(keywords: list, resume: dict) -> dict:
    blob = "\n".join(_strings(resume))
    matched, missing = [], []
    for kw in keywords:
        pat = r"(?<![A-Za-z0-9])" + re.escape(kw) + r"(?![A-Za-z0-9])"
        (matched if re.search(pat, blob, re.IGNORECASE) else missing).append(kw)
    return {"matched": matched, "missing": missing}


def report_markdown(result: dict) -> str:
    lines = ["## Matched", ""]
    lines += [f"- {k}" for k in result.get("matched", [])] or ["- (none)"]
    lines += ["", "## Missing (add only if true)", ""]
    lines += [f"- {k}" for k in result.get("missing", [])] or ["- (none)"]
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("job")
    ap.add_argument("resume")
    ap.add_argument("-o", "--output", required=True)
    args = ap.parse_args(argv)
    if refuse_repo_output(args.output):
        return 2
    try:
        job = Path(args.job).read_text(encoding="utf-8-sig")
        resume = json.loads(Path(args.resume).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        print(f"Error: cannot read inputs: {exc}", file=sys.stderr)
        return 1
    result = match_keywords(extract_keywords(job), resume)
    Path(args.output).write_text(report_markdown(result), encoding="utf-8")
    print(f"Matched {len(result['matched'])}, missing {len(result['missing'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
