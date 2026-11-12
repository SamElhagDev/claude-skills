"""Export a JSON Resume dict to PDF, Word, Markdown, plain text or JSON."""
import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from _paths import refuse_repo_output
from render import (_contact, _entry, _flat, iter_sections, render_html,
                    resolve_template)


class BrowserNotFound(RuntimeError):
    pass


class MissingDependency(RuntimeError):
    pass


_BROWSERS = [
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
]


def find_browser(candidates=None, use_path=True):
    for c in (_BROWSERS if candidates is None else candidates):
        if Path(c).is_file():
            return Path(c)
    if use_path:
        for name in ("msedge", "chrome", "google-chrome", "chromium"):
            found = shutil.which(name)
            if found:
                return Path(found)
    raise BrowserNotFound("Edge or Chrome is needed for PDF export")


def html_to_pdf(html_path, pdf_path):
    html_path, pdf_path = Path(html_path), Path(pdf_path)
    browser = find_browser()
    if pdf_path.exists():
        pdf_path.unlink()
    cmd = [str(browser), "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
           f"--print-to-pdf={pdf_path}", html_path.resolve().as_uri()]
    try:
        proc = subprocess.run(cmd, capture_output=True, timeout=60)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"PDF export timed out after 60s: {exc}") from exc
    stderr = proc.stderr.decode("utf-8", "replace")
    if proc.returncode != 0 or not pdf_path.is_file():
        raise RuntimeError(f"PDF export failed (exit {proc.returncode}): {stderr}")
    return len(re.findall(rb"/Type\s*/Page[^s]", pdf_path.read_bytes()))


def _default_order():
    settings = json.loads((resolve_template("ats") / "settings.json").read_text("utf-8"))
    return settings["section_order"]


def _lines(resume, order, sep):
    """Yield (kind, text) tuples: heading, para, entry, meta, bullet."""
    for key, heading, items in iter_sections(resume, order or _default_order()):
        yield ("heading", heading)
        flat = _flat(key, items, sep)
        if flat is not None:
            yield ("para", flat)
            continue
        for it in items:
            main, sub, dates, _b, place = _entry(key, it)
            pair = (sub, main) if key == "work" else (main, sub)
            yield ("entry", ", ".join(x for x in pair if x))
            meta = " · ".join(x for x in (dates, place) if x)
            if meta:
                yield ("meta", meta)
            for h in it.get("highlights") or []:
                if h:
                    yield ("bullet", h)


def _render(resume, order, md):
    b = resume.get("basics") or {}
    out = [("# " if md else "") + (b.get("name") or "")]
    if b.get("label"):
        out.append(b["label"])
    contact = _contact(resume)
    if contact:
        out.append(" · ".join(contact))
    for kind, text in _lines(resume, order, ", "):
        if kind == "heading":
            out += ["", f"## {text}" if md else text.upper()]
        elif kind == "entry":
            out.append(f"**{text}**" if md else text)
        elif kind == "meta":
            out.append(f"*{text}*" if md else text)
        elif kind == "bullet":
            out.append(f"- {text}")
        else:
            out.append(text)
    return "\n".join(out) + "\n"


def resume_to_markdown(resume, order=None):
    return _render(resume, order, True)


def resume_to_text(resume, order=None):
    return _render(resume, order, False)


def _require_docx():
    try:
        import docx
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        from docx.shared import Pt
    except ImportError as exc:
        raise MissingDependency(
            "python-docx is not installed. Run: pip install python-docx") from exc
    return docx, WD_ALIGN_PARAGRAPH, OxmlElement, qn, Pt


def _border(paragraph, OxmlElement, qn, sides):
    pPr = paragraph._p.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    for side in sides:
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "6")
        el.set(qn("w:space"), "1")
        el.set(qn("w:color"), "444444")
        borders.append(el)
    pPr.append(borders)


def resume_to_docx(resume, docx_path, style="ats", order=None):
    docx, ALIGN, OxmlElement, qn, Pt = _require_docx()
    classic = style == "classic"
    font = "Georgia" if classic else "Calibri"
    doc = docx.Document()
    normal = doc.styles["Normal"]
    normal.font.name = font
    normal.font.size = Pt(11)
    normal.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), font)

    def para(text="", bold=False, italic=False, center=False, size=None, bullet=False):
        p = doc.add_paragraph(style="List Bullet" if bullet else None)
        run = p.add_run(text)
        run.bold, run.italic = bold, italic
        run.font.name = font
        if size:
            run.font.size = Pt(size)
        if center:
            p.alignment = ALIGN.CENTER
        p.paragraph_format.space_after = Pt(2)
        return p

    b = resume.get("basics") or {}
    name = b.get("name") or ""
    para(name.upper() if classic else name, bold=True, center=classic,
         size=20 if classic else 16)
    if b.get("label"):
        para(b["label"], center=classic)
    contact = _contact(resume)
    if contact:
        para(" · ".join(contact), center=classic)
    for kind, text in _lines(resume, order, ", "):
        if kind == "heading":
            p = para(text.upper() if classic else text, bold=True, center=classic)
            p.paragraph_format.space_before = Pt(10)
            if classic:
                _border(p, OxmlElement, qn, ("top", "bottom"))
        elif kind == "entry":
            para(text, bold=True)
        elif kind == "meta":
            para(text, italic=True)
        elif kind == "bullet":
            para(text, bullet=True)
        else:
            para(text)
    doc.save(str(docx_path))


def main(argv=None):
    p = argparse.ArgumentParser(description="Export a JSON Resume.")
    p.add_argument("resume")
    p.add_argument("--format", required=True, choices=["pdf", "docx", "md", "txt", "json"])
    p.add_argument("--template", default="ats")
    p.add_argument("-o", "--output", required=True)
    args = p.parse_args(argv)
    out = Path(args.output)
    if refuse_repo_output(out):
        return 2
    try:
        resume = json.loads(Path(args.resume).read_text(encoding="utf-8"))
        tdir = resolve_template(args.template)
        settings = json.loads((tdir / "settings.json").read_text("utf-8"))
        order = settings.get("section_order")
        if args.format == "pdf":
            with tempfile.TemporaryDirectory() as tmp:
                html = Path(tmp) / "resume.html"
                html.write_text(render_html(resume, tdir), encoding="utf-8")
                pages = html_to_pdf(html, out)
            print(f"pages={pages}")
        elif args.format == "docx":
            style = "classic" if settings.get("layout") == "classic" else "ats"
            resume_to_docx(resume, out, style=style, order=order)
        elif args.format == "md":
            out.write_text(resume_to_markdown(resume, order), encoding="utf-8")
        elif args.format == "txt":
            out.write_text(resume_to_text(resume, order), encoding="utf-8")
        else:
            out.write_text(json.dumps(resume, indent=2, ensure_ascii=False),
                           encoding="utf-8")
    except (BrowserNotFound, MissingDependency) as exc:
        print(str(exc), file=sys.stderr)
        return 3
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 4
    except FileNotFoundError as exc:
        if Path(exc.filename or "") == Path(args.resume):
            print(f"File not found: {exc.filename}", file=sys.stderr)
        else:
            print(f"cannot write {out}; close it if it is open in another program ({exc})",
                  file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"cannot write {out}; close it if it is open in another program ({exc})",
              file=sys.stderr)
        return 1
    except ValueError as exc:
        print(f"Invalid resume JSON: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
