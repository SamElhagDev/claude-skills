"""Remembered facts store: user-stated facts kept outside the skills repo."""
import argparse
import copy
import json
import sys
from datetime import date
from pathlib import Path

DEFAULT_PATH = Path.home() / ".linkedin-resume" / "facts.json"
KINDS = ("skill", "contact", "exclusion", "wording", "other")
REPO_ROOT = Path(__file__).resolve().parents[2]


def load_facts(path: Path = DEFAULT_PATH) -> list:
    path = Path(path)
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    return data if isinstance(data, list) else []


def _save(facts: list, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(facts, indent=2, ensure_ascii=False), encoding="utf-8")


def _inside_repo(path: Path) -> bool:
    try:
        Path(path).resolve().relative_to(REPO_ROOT)
        return True
    except ValueError:
        return False


def add_fact(kind: str, text: str, value: dict | None = None,
             path: Path = DEFAULT_PATH) -> dict:
    if kind not in KINDS:
        raise ValueError(f"unknown kind {kind!r}; expected one of {', '.join(KINDS)}")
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
        kind, value = f.get("kind"), f.get("value") or {}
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
    return "\n".join(f"- [{f['kind']}] {f['text']}" for f in facts)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="facts.py")
    ap.add_argument("--path", type=Path, default=DEFAULT_PATH)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    a = sub.add_parser("add")
    a.add_argument("kind")
    a.add_argument("text")
    a.add_argument("--value")
    r = sub.add_parser("forget")
    r.add_argument("id")
    args = ap.parse_args(argv)
    try:
        if args.cmd == "list":
            print(summarize(load_facts(args.path)))
        elif args.cmd == "add":
            value = json.loads(args.value) if args.value else None
            fact = add_fact(args.kind, args.text, value, args.path)
            print(f"Remembered {fact['id']}: [{fact['kind']}] {fact['text']}")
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
