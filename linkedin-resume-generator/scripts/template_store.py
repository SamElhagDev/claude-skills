"""Save a user template into the skill's templates/user/ folder, refusing personal data."""
import argparse
import json
import re
import sys
from pathlib import Path

from render import TEMPLATES

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"\+?\(?\d[\d ()\-.]{5,}\d")
LINKEDIN = re.compile(r"linkedin\.com/in/", re.I)


class PersonalDataError(ValueError):
    pass


def _resume_strings(resume):
    basics = resume.get("basics") or {}
    name = (basics.get("name") or "").strip()
    out = [name, *name.split(), basics.get("email"), basics.get("phone")]
    out += [w.get("name") for w in resume.get("work") or []]
    out += [e.get("institution") for e in resume.get("education") or []]
    return {s.strip() for s in out if isinstance(s, str) and len(s.strip()) >= 3}


def find_personal_data(text, resume):
    found = []
    for m in EMAIL.findall(text):
        found.append(f"email: {m}")
    for m in PHONE.findall(text):
        if sum(c.isdigit() for c in m) >= 7:
            found.append(f"phone: {m.strip()}")
    if LINKEDIN.search(text):
        found.append("linkedin profile URL")
    low = text.lower()
    for s in sorted(_resume_strings(resume)):
        if s.lower() in low:
            found.append(f"resume text: {s}")
    return found


def save_user_template(name, css, settings, resume, root=TEMPLATES):
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not slug:
        raise ValueError("template name needs at least one letter or digit")
    settings_text = json.dumps(settings, indent=2, ensure_ascii=False)
    found = find_personal_data(css, resume) + find_personal_data(settings_text, resume)
    if found:
        raise PersonalDataError("Personal data found: " + "; ".join(dict.fromkeys(found)))
    dest = Path(root) / "user" / slug
    dest.mkdir(parents=True, exist_ok=True)
    (dest / "style.css").write_text(css, encoding="utf-8")
    (dest / "settings.json").write_text(settings_text, encoding="utf-8")
    return dest


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sv = sub.add_parser("save")
    sv.add_argument("name")
    sv.add_argument("--from", dest="src", required=True)
    sv.add_argument("--resume", required=True)
    sv.add_argument("--root", default=str(TEMPLATES))
    a = ap.parse_args(argv)
    src = Path(a.src)
    css = (src / "style.css").read_text(encoding="utf-8")
    sfile = src / "settings.json"
    settings = json.loads(sfile.read_text(encoding="utf-8")) if sfile.exists() else {}
    resume = json.loads(Path(a.resume).read_text(encoding="utf-8-sig"))
    try:
        dest = save_user_template(a.name, css, settings, resume, root=Path(a.root))
    except PersonalDataError as e:
        print(str(e), file=sys.stderr)
        return 1
    print(dest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
