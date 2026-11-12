"""Render a JSON Resume dict to a standalone HTML document using a template folder."""
import argparse
import json
import sys
from html import escape
from pathlib import Path

from _paths import refuse_repo_output

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"

HEADINGS = {
    "summary": "Summary",
    "work": "Experience",
    "education": "Education",
    "skills": "Skills",
    "certificates": "Certifications",
    "projects": "Projects",
    "languages": "Languages",
    "awards": "Awards",
    "publications": "Publications",
    "volunteer": "Volunteering",
}
DEFAULT_ORDER = ["work", "education", "skills", "certificates", "projects",
                 "languages", "awards", "publications", "volunteer"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun",
          "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def format_date(iso):
    iso = (iso or "").strip()
    parts = iso.split("-")
    if len(parts) >= 2 and parts[1].isdigit() and 1 <= int(parts[1]) <= 12:
        return f"{MONTHS[int(parts[1]) - 1]} {parts[0]}"
    return parts[0] if iso else ""


def format_range(start, end):
    s, e = format_date(start), format_date(end)
    if not s:
        return e
    return f"{s} – {e or 'Present'}"


def iter_sections(resume, order):
    """Return (key, heading, items) for each non-empty section; summary first."""
    out = []
    summary = ((resume.get("basics") or {}).get("summary") or "").strip()
    if summary:
        out.append(("summary", HEADINGS["summary"], [summary]))
    for key in order:
        items = resume.get(key) or []
        if key in HEADINGS and key != "summary" and items:
            out.append((key, HEADINGS[key], items))
    return out


def resolve_template(name, root=TEMPLATES):
    root = Path(root)
    if name == "mine":
        found = sorted((root / "user").glob("*/settings.json"),
                       key=lambda p: p.stat().st_mtime, reverse=True)
        return found[0].parent if found else root / "classic"
    candidate = Path(name)
    path = candidate if candidate.is_absolute() else root / name
    if not path.is_dir():
        raise FileNotFoundError(f"Template not found: {name}")
    return path


def _e(value):
    return escape(str(value or ""), quote=True)


def _contact(resume):
    b = resume.get("basics") or {}
    loc = b.get("location") or {}
    place = ", ".join(x for x in (loc.get("city"), loc.get("region")) if x)
    profiles = [p.get("url", "") for p in b.get("profiles") or []]
    parts = [b.get("email"), b.get("phone"), place, b.get("url")] + profiles
    return [p for p in parts if p]


def _bullets(items):
    items = [i for i in items or [] if i]
    if not items:
        return ""
    return "<ul>" + "".join(f"<li>{_e(i)}</li>" for i in items) + "</ul>"


def _entry(key, it):
    """Return (main, sub, dates, bullets_html, place) for one item."""
    if key == "work":
        return (it.get("name"), it.get("position"),
                format_range(it.get("startDate"), it.get("endDate")),
                _bullets(it.get("highlights")), it.get("location"))
    if key == "education":
        degree = " ".join(x for x in (it.get("studyType"), it.get("area")) if x)
        return (it.get("institution"), degree,
                format_range(it.get("startDate"), it.get("endDate")), "", "")
    if key == "certificates":
        return (it.get("name"), it.get("issuer"), format_date(it.get("date")), "", "")
    if key == "projects":
        return (it.get("name"), it.get("description"),
                format_range(it.get("startDate"), it.get("endDate")),
                _bullets(it.get("highlights")), "")
    if key == "volunteer":
        return (it.get("organization"), it.get("position"),
                format_range(it.get("startDate"), it.get("endDate")),
                _bullets(it.get("highlights")), "")
    if key == "awards":
        return (it.get("title"), it.get("awarder"), format_date(it.get("date")), "", "")
    if key == "publications":
        return (it.get("name"), it.get("publisher"), format_date(it.get("releaseDate")), "", "")
    return ("", "", "", "", "")


def _flat(key, items, sep):
    """Paragraph text for skills/languages, or None for entry-style sections."""
    if key == "summary":
        return items[0]
    if key == "skills":
        return sep.join(i.get("name", "") for i in items if i.get("name"))
    if key == "languages":
        return sep.join(i["language"] + (f" ({i['fluency']})" if i.get("fluency") else "")
                        for i in items if i.get("language"))
    return None


def _section_ats(key, items):
    flat = _flat(key, items, ", ")
    if flat is not None:
        return f"<p>{_e(flat)}</p>"
    out = []
    for it in items:
        main, sub, dates, bullets, place = _entry(key, it)
        order = (sub, main) if key == "work" else (main, sub)
        head = ", ".join(x for x in order if x)
        line2 = " · ".join(x for x in (dates, place) if x)
        out.append('<div class="entry">'
                   f'<p class="head">{_e(head)}</p>'
                   + (f'<p class="dates">{_e(line2)}</p>' if line2 else "")
                   + bullets + "</div>")
    return "".join(out)


def _section_classic(key, items):
    flat = _flat(key, items, " · ")
    if flat is not None:
        return f"<p>{_e(flat)}</p>"
    out = []
    for it in items:
        main, sub, dates, bullets, place = _entry(key, it)
        sub_line = ", ".join(x for x in (sub, place) if x)
        out.append('<div class="entry">'
                   f'<div class="row"><span class="org">{_e(main)}</span>'
                   f'<span class="dates">{_e(dates)}</span></div>'
                   + (f'<div class="role">{_e(sub_line)}</div>' if sub_line else "")
                   + bullets + "</div>")
    return "".join(out)


def render_html(resume, template_dir):
    template_dir = Path(template_dir)
    settings = json.loads((template_dir / "settings.json").read_text(encoding="utf-8"))
    css = (template_dir / "style.css").read_text(encoding="utf-8")
    layout = settings.get("layout", "ats")
    order = settings.get("section_order") or DEFAULT_ORDER
    css_vars = settings.get("css_vars") or {}
    root = ""
    if css_vars:
        root = ":root{" + ";".join(f"--{k}:{v}" for k, v in css_vars.items()) + "}"
    render_section = _section_classic if layout == "classic" else _section_ats

    b = resume.get("basics") or {}
    body = [f"<h1>{_e(b.get('name'))}</h1>"]
    contact = _contact(resume)
    if contact:
        body.append('<p class="contact">' + " · ".join(_e(c) for c in contact) + "</p>")
    for key, heading, items in iter_sections(resume, order):
        body.append(f"<h2>{_e(heading)}</h2>")
        body.append(render_section(key, items))

    return ('<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            f"<title>{_e(b.get('name'))} - Resume</title>\n"
            f"<style>\n{root}\n{css}\n</style>\n</head>\n<body>\n"
            + "\n".join(body) + "\n</body>\n</html>\n")


def main(argv=None):
    p = argparse.ArgumentParser(description="Render a JSON Resume to HTML.")
    p.add_argument("resume")
    p.add_argument("--template", default="classic")
    p.add_argument("-o", "--output", required=True)
    args = p.parse_args(argv)
    if refuse_repo_output(args.output):
        return 2
    try:
        resume = json.loads(Path(args.resume).read_text(encoding="utf-8-sig"))
    except (OSError, ValueError) as exc:
        print(f"Error: cannot read resume {args.resume}: {exc}", file=sys.stderr)
        return 1
    try:
        tdir = resolve_template(args.template)
    except FileNotFoundError as exc:
        print(str(exc), file=sys.stderr)
        return 1
    Path(args.output).write_text(render_html(resume, tdir), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
