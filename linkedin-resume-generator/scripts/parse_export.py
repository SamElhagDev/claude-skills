"""Parse a LinkedIn data export (folder or zip) into JSON Resume format."""
import argparse
import csv
import io
import json
import re
import sys
import zipfile
from pathlib import Path

from _paths import refuse_repo_output

REQUIRED_COLUMN = {
    "Profile": "First Name",
    "Positions": "Company Name",
    "Education": "School Name",
    "Skills": "Name",
}

MONTHS = {m: i for i, m in enumerate(
    ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"], 1)}

BULLET_PREFIX = re.compile(r"^\s*(?:•\s*|[-*]\s+)")


def read_csv_rows(text, required_column=None):
    """Parse CSV text into dicts. Lines before the header (notes) are skipped.

    The header is the first row containing `required_column` (case-insensitive);
    without one, the first row is the header. If `required_column` is nowhere to
    be found, the first row is used as the header so callers can detect the gap.
    """
    rows = list(csv.reader(io.StringIO(text.lstrip("\ufeff"))))
    wanted = required_column.strip().lower() if required_column else None
    for i, row in enumerate(rows):
        header = [c.strip() for c in row]
        if (any(header) if wanted is None else wanted in [c.lower() for c in header]):
            return [
                dict(zip(header, (c.strip() for c in r)))
                for r in rows[i + 1:] if any(c.strip() for c in r)
            ]
    if wanted is None or not rows:
        return []
    header = [c.strip() for c in rows[0]]
    return [dict(zip(header, (c.strip() for c in r))) for r in rows[1:] if any(c.strip() for c in r)]


def load_export(path):
    """Load every CSV in a LinkedIn export zip or folder, keyed by file stem."""
    path = Path(path)
    texts = {}
    if path.is_dir():
        for f in sorted(path.rglob("*.csv")):
            texts[f.stem] = f.read_bytes().decode("utf-8-sig", errors="replace")
    else:
        with zipfile.ZipFile(path) as z:
            for name in sorted(z.namelist()):
                if name.lower().endswith(".csv"):
                    texts[Path(name).stem] = z.read(name).decode("utf-8-sig", errors="replace")
    return {stem: read_csv_rows(text, REQUIRED_COLUMN.get(stem)) for stem, text in texts.items()}


def parse_linkedin_date(value):
    """'Mar 2021' or 'March 2021' -> '2021-03'; '2017' -> '2017'; '' -> ''."""
    value = (value or "").strip()
    year = re.search(r"\b(\d{4})\b", value)
    if not year:
        return value
    month = re.search(r"[A-Za-z]{3,}", value)
    number = MONTHS.get(month.group(0)[:3].lower()) if month else None
    return f"{year.group(1)}-{number:02d}" if number else year.group(1)


def split_highlights(description):
    """Split a description into bullet lines, stripping leading bullet marks."""
    lines = (BULLET_PREFIX.sub("", line).strip() for line in (description or "").splitlines())
    return [line for line in lines if line]


def _get(row, column):
    for key, value in row.items():
        if key.strip().lower() == column.lower():
            return value
    return ""


def to_json_resume(tables):
    """Map parsed tables to a JSON Resume dict. Returns (resume, warnings)."""
    warnings = []

    def table(stem, section):
        if stem not in tables:
            warnings.append(f"{stem}.csv not found; {section} section left empty")
        rows = tables.get(stem, [])
        column = REQUIRED_COLUMN.get(stem)
        if rows and column and not any(k.strip().lower() == column.lower() for k in rows[0]):
            warnings.append(f"{stem}.csv has no '{column}' column; {section} section may be empty")
        return rows

    profile = (table("Profile", "profile") or [{}])[0]
    emails = table("Email Addresses", "email")
    primary = [e for e in emails if _get(e, "Primary").lower() == "yes"]
    email = _get((primary or emails or [{}])[0], "Email Address")

    phones = tables.get("PhoneNumbers", [])
    phone = _get(phones[0], "Number") if phones else ""
    if not phone:
        warnings.append("No phone number in export; ask the user")

    location = {}
    parts = [p.strip() for p in _get(profile, "Geo Location").split(",") if p.strip()]
    if parts:
        location["city"] = parts[0]
    if len(parts) > 1:
        location["region"] = ", ".join(parts[1:])

    name = f"{_get(profile, 'First Name')} {_get(profile, 'Last Name')}".strip()
    resume = {
        "basics": {
            "name": name,
            "label": _get(profile, "Headline"),
            "email": email,
            "phone": phone,
            "summary": _get(profile, "Summary"),
            "location": location,
        },
        "work": [
            {
                "name": _get(r, "Company Name"),
                "position": _get(r, "Title"),
                "location": _get(r, "Location"),
                "startDate": parse_linkedin_date(_get(r, "Started On")),
                "endDate": parse_linkedin_date(_get(r, "Finished On")),
                "highlights": split_highlights(_get(r, "Description")),
            }
            for r in table("Positions", "experience")
        ],
        "education": [
            {
                "institution": _get(r, "School Name"),
                "studyType": _get(r, "Degree Name"),
                "startDate": parse_linkedin_date(_get(r, "Start Date")),
                "endDate": parse_linkedin_date(_get(r, "End Date")),
            }
            for r in table("Education", "education")
        ],
        "skills": [{"name": _get(r, "Name")} for r in table("Skills", "skills") if _get(r, "Name")],
        "certificates": [
            {
                "name": _get(r, "Name"),
                "issuer": _get(r, "Authority"),
                "date": parse_linkedin_date(_get(r, "Started On")),
                "url": _get(r, "Url"),
            }
            for r in table("Certifications", "certifications")
        ],
        "projects": [
            {
                "name": _get(r, "Title"),
                "description": _get(r, "Description"),
                "startDate": parse_linkedin_date(_get(r, "Started On")),
                "endDate": parse_linkedin_date(_get(r, "Finished On")),
                "url": _get(r, "Url"),
            }
            for r in tables.get("Projects", []) if _get(r, "Title")
        ],
        "languages": [
            {"language": _get(r, "Name"), "fluency": _get(r, "Proficiency")}
            for r in tables.get("Languages", []) if _get(r, "Name")
        ],
        "awards": [
            {
                "title": _get(r, "Title"),
                "summary": _get(r, "Description"),
                "awarder": _get(r, "Issuer"),
                "date": parse_linkedin_date(_get(r, "Issued On")),
            }
            for r in tables.get("Honors", []) if _get(r, "Title")
        ],
        "publications": [],
        "volunteer": [],
    }
    for stem in ("Publications", "Volunteering"):
        if tables.get(stem):
            warnings.append(f"{stem}.csv present but not imported; ask the user what to include")
    return resume, warnings


def main(argv=None):
    parser = argparse.ArgumentParser(description="Convert a LinkedIn export to JSON Resume.")
    parser.add_argument("export", help="export .zip or extracted folder")
    parser.add_argument("-o", "--output", help="resume.json to write (default: stdout)")
    args = parser.parse_args(argv)

    if args.output and refuse_repo_output(args.output):
        return 2
    if not Path(args.export).exists():
        print(f"error: {args.export} does not exist", file=sys.stderr)
        return 2
    try:
        tables = load_export(args.export)
    except (zipfile.BadZipFile, OSError) as exc:
        print(f"error: cannot read {args.export}: {exc}", file=sys.stderr)
        return 2
    if "Profile" not in tables and "Positions" not in tables:
        print("error: neither Profile.csv nor Positions.csv found; "
              "is this a LinkedIn data export?", file=sys.stderr)
        return 2

    resume, warnings = to_json_resume(tables)
    for w in warnings:
        print(f"warning: {w}", file=sys.stderr)
    out = json.dumps(resume, indent=2, ensure_ascii=False)
    if args.output:
        Path(args.output).write_text(out + "\n", encoding="utf-8")
    else:
        print(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
