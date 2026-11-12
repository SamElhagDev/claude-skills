"""Save a user template into the skill's templates/user/ folder, refusing personal data."""
import argparse
import json
import re
import sys
from pathlib import Path

from render import TEMPLATES

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE = re.compile(r"\+?\(?\d[\d ()\-.]{5,}\d")
FONT_FAMILY = re.compile(r"font-family\s*:[^;}]*", re.I)
LINKEDIN = re.compile(r"linkedin\.com/in/", re.I)


class PersonalDataError(ValueError):
    pass


def _resume_strings(resume):
    basics = resume.get("basics") or {}
    name = (basics.get("name") or "").strip()
    words = [name, *name.split()]
    words += [w.get("name") for w in resume.get("work") or []]
    words += [e.get("institution") for e in resume.get("education") or []]
    exact = [basics.get("email"), basics.get("phone")]

    def clean(items):
        return {s.strip() for s in items if isinstance(s, str) and len(s.strip()) >= 3}
    return clean(words), clean(exact)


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
    words, exact = _resume_strings(resume)
    plain = FONT_FAMILY.sub("", text)  # font names are not personal data
    for s in sorted(words):
        if re.search(r"(?<!\w)" + re.escape(s) + r"(?!\w)", plain, re.I):
            found.append(f"resume text: {s}")
    for s in sorted(exact):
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
    if not re.sub(r"[^a-z0-9]+", "-", a.name.lower()).strip("-"):
        print("Error: template name needs at least one letter or digit", file=sys.stderr)
        return 2
    try:
        css = (src / "style.css").read_text(encoding="utf-8")
        sfile = src / "settings.json"
        settings = json.loads(sfile.read_text(encoding="utf-8")) if sfile.exists() else {}
        resume = json.loads(Path(a.resume).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as e:
        print(f"Error: cannot read inputs: {e}", file=sys.stderr)
        return 1
    try:
        dest = save_user_template(a.name, css, settings, resume, root=Path(a.root))
    except PersonalDataError as e:
        print(str(e), file=sys.stderr)
        return 1
    print(dest)
    return 0


if __name__ == "__main__":
    sys.exit(main())
