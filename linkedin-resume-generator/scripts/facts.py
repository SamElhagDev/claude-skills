"""Remembered facts store: user-stated facts kept outside the skills repo."""
import argparse
import copy
import json
import os
import sys
import tempfile
from datetime import date
from pathlib import Path

from _paths import inside_skills_repo, refuse_repo_output

DEFAULT_PATH = Path.home() / ".linkedin-resume" / "facts.json"
KINDS = ("skill", "contact", "exclusion", "wording", "other")


def load_facts(path: Path = DEFAULT_PATH) -> list:
    path = Path(path)
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, list):
        raise ValueError("facts file is not a JSON list")
    return data


def _save(facts: list, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".facts-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(json.dumps(facts, indent=2, ensure_ascii=False))
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


_inside_repo = inside_skills_repo


def _check_value(value) -> None:
    if value is not None and not isinstance(value, dict):
        raise ValueError("value must be a JSON object, for example '{\"name\": \"X\"}'")


def add_fact(kind: str, text: str, value: dict | None = None,
             path: Path = DEFAULT_PATH) -> dict:
    if kind not in KINDS:
        raise ValueError(f"unknown kind {kind!r}; expected one of {', '.join(KINDS)}")
    _check_value(value)
    path = Path(path)
    if _inside_repo(path):
        raise ValueError("facts must live outside the skills repo")
    facts = load_facts(path)
    nums = [int(f["id"][1:]) for f in facts
            if str(f.get("id", "")).startswith("f") and str(f["id"])[1:].isdigit()]
    fact = {"id": f"f{max(nums, default=0) + 1}", "kind": kind, "text": text,
            "value": value, "date": date.today().isoformat()}
    facts.append(fact)
    _save(facts, path)
    return fact


def update_fact(fact_id: str, text: str | None = None, value: dict | None = None,
                path: Path = DEFAULT_PATH) -> dict | None:
    _check_value(value)
    path = Path(path)
    if _inside_repo(path):
        raise ValueError("facts must live outside the skills repo")
    facts = load_facts(path)
    for f in facts:
        if f.get("id") == fact_id:
            if text is not None:
                f["text"] = text
            if value is not None:
                f["value"] = value
            f["date"] = date.today().isoformat()
            _save(facts, path)
            return f
    return None


def forget_fact(fact_id: str, path: Path = DEFAULT_PATH) -> bool:
    path = Path(path)
    facts = load_facts(path)
    kept = [f for f in facts if f.get("id") != fact_id]
    if len(kept) == len(facts):
        return False
    _save(kept, path)
    return True


def apply_facts(resume: dict, facts: list) -> dict:
    out = copy.deepcopy(resume)
    for f in facts:
        if not isinstance(f, dict):
            continue
        kind, value = f.get("kind"), f.get("value") or {}
        if not isinstance(value, dict):
            continue
        if kind == "skill" and value.get("name"):
            skills = out.setdefault("skills", [])
            if value["name"].lower() not in {str(s.get("name", "")).lower() for s in skills}:
                skills.append({"name": value["name"]})
        elif kind == "contact":
            out.setdefault("basics", {}).update(value)
        elif kind == "exclusion" and value.get("section") and value.get("name"):
            section, name = value["section"], value["name"]
            if section in out:
                out[section] = [e for e in out[section]
                                if name not in (e.get("name"), e.get("position"), e.get("institution"))]
    return out


def summarize(facts: list) -> str:
    if not facts:
        return "No remembered facts."
    return "\n".join(f"- [{f.get('kind', '?')}] {f.get('text', '')}" for f in facts)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="facts.py")
    ap.add_argument("--path", type=Path, default=DEFAULT_PATH)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    a = sub.add_parser("add")
    a.add_argument("kind")
    a.add_argument("text")
    a.add_argument("--value")
    u = sub.add_parser("update")
    u.add_argument("id")
    u.add_argument("--text")
    u.add_argument("--value")
    r = sub.add_parser("forget")
    r.add_argument("id")
    ap_ = sub.add_parser("apply")
    ap_.add_argument("resume")
    ap_.add_argument("-o", "--output", required=True)
    args = ap.parse_args(argv)
    try:
        if args.cmd == "list":
            facts = load_facts(args.path)
            if not facts:
                print(summarize(facts))
            for f in facts:
                print(f"{f.get('id', '?')}  [{f.get('kind', '?')}] {f.get('text', '')}")
        elif args.cmd == "add":
            value = json.loads(args.value) if args.value else None
            fact = add_fact(args.kind, args.text, value, args.path)
            print(f"Remembered {fact['id']}: [{fact['kind']}] {fact['text']}")
        elif args.cmd == "apply":
            if refuse_repo_output(args.output):
                return 2
            try:
                resume = json.loads(Path(args.resume).read_text(encoding="utf-8-sig"))
            except (OSError, json.JSONDecodeError) as e:
                print(f"Error: cannot read resume {args.resume}: {e}", file=sys.stderr)
                return 1
            facts = load_facts(args.path)
            out = apply_facts(resume, facts)
            Path(args.output).write_text(
                json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(summarize(facts))
        elif args.cmd == "update":
            value = json.loads(args.value) if args.value else None
            fact = update_fact(args.id, args.text, value, args.path)
            if fact is None:
                print(f"No fact with id {args.id}", file=sys.stderr)
                return 1
            print(f"Updated {fact['id']}: [{fact['kind']}] {fact['text']}")
        else:
            if not forget_fact(args.id, args.path):
                print(f"No fact with id {args.id}", file=sys.stderr)
                return 1
            print(f"Forgot {args.id}")
    except (ValueError, json.JSONDecodeError) as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
