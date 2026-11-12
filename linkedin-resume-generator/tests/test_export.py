import copy
import importlib.util
import sys
from pathlib import Path

import pytest

from export import (BrowserNotFound, MissingDependency, find_browser, html_to_pdf,
                    resume_to_docx, resume_to_markdown, resume_to_text)
from render import render_html, resolve_template


def _has_browser():
    try:
        find_browser()
        return True
    except BrowserNotFound:
        return False


def test_markdown(resume):
    md = resume_to_markdown(resume)
    assert md.startswith("# Alex Morgan") and "## Experience" in md and "Mar 2021 – Present" in md


def test_text_has_no_markup(resume):
    assert "#" not in resume_to_text(resume).replace("C#", "")


def test_browser_not_found():
    with pytest.raises(BrowserNotFound):
        find_browser(candidates=[Path("Z:/nope.exe")], use_path=False)


@pytest.mark.skipif(not _has_browser(), reason="no Edge/Chrome")
def test_pdf_page_count(resume, tmp_path):
    html = tmp_path / "r.html"
    html.write_text(render_html(resume, resolve_template("ats")), "utf-8")
    assert html_to_pdf(html, tmp_path / "r.pdf") == 1
    long = copy.deepcopy(resume)
    long["work"] = long["work"] * 15
    html.write_text(render_html(long, resolve_template("ats")), "utf-8")
    assert html_to_pdf(html, tmp_path / "r2.pdf") >= 2


def test_docx_missing_dependency(resume, tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "docx", None)
    with pytest.raises(MissingDependency, match="pip install python-docx"):
        resume_to_docx(resume, tmp_path / "r.docx")


@pytest.mark.skipif(importlib.util.find_spec("docx") is None, reason="python-docx not installed")
def test_docx_ats(resume, tmp_path):
    import docx
    resume_to_docx(resume, tmp_path / "r.docx")
    d = docx.Document(tmp_path / "r.docx")
    assert d.tables == [] and d.paragraphs[0].text == "Alex Morgan"


@pytest.mark.skipif(importlib.util.find_spec("docx") is None, reason="python-docx not installed")
def test_docx_classic(resume, tmp_path):
    import docx
    resume_to_docx(resume, tmp_path / "c.docx", style="classic")
    d = docx.Document(tmp_path / "c.docx")
    assert d.paragraphs[0].text == "ALEX MORGAN"


def _write_resume(resume, tmp_path):
    import json
    p = tmp_path / "resume.json"
    p.write_text(json.dumps(resume), "utf-8")
    return p


@pytest.mark.skipif(not _has_browser(), reason="no Edge/Chrome")
def test_cli_pdf_preserves_existing_html(resume, tmp_path):
    import export
    src = _write_resume(resume, tmp_path)
    keep = tmp_path / "ats.html"
    keep.write_bytes(b"<html>my working copy</html>")
    assert export.main([str(src), "--format", "pdf", "-o", str(tmp_path / "ats.pdf")]) == 0
    assert (tmp_path / "ats.pdf").is_file()
    assert keep.read_bytes() == b"<html>my working copy</html>"


def test_cli_missing_resume_exits_1(tmp_path, capsys):
    import export
    assert export.main([str(tmp_path / "nope.json"), "--format", "md",
                        "-o", str(tmp_path / "o.md")]) == 1
    assert "Traceback" not in capsys.readouterr().err


def test_cli_bad_json_exits_1(tmp_path, capsys):
    import export
    bad = tmp_path / "bad.json"
    bad.write_text("{nope", "utf-8")
    assert export.main([str(bad), "--format", "md", "-o", str(tmp_path / "o.md")]) == 1
    assert "Traceback" not in capsys.readouterr().err


def test_cli_pdf_runtime_error_exits_4(resume, tmp_path, monkeypatch, capsys):
    import export

    def boom(*a, **k):
        raise RuntimeError("PDF export failed (exit 1): boom")
    monkeypatch.setattr(export, "html_to_pdf", boom)
    src = _write_resume(resume, tmp_path)
    assert export.main([str(src), "--format", "pdf", "-o", str(tmp_path / "o.pdf")]) == 4
    assert "boom" in capsys.readouterr().err


def test_cli_refuses_repo_output(resume, tmp_path, capsys):
    import export
    from _paths import REPO_ROOT
    src = _write_resume(resume, tmp_path)
    assert export.main([str(src), "--format", "md", "-o", str(REPO_ROOT / "x.md")]) == 2
    assert "skills repo" in capsys.readouterr().err
    assert not (REPO_ROOT / "x.md").exists()


def test_cli_browser_missing_exits_3(resume, tmp_path, monkeypatch, capsys):
    import export

    def nobrowser(*a, **k):
        raise BrowserNotFound("Edge or Chrome is needed for PDF export")
    monkeypatch.setattr(export, "html_to_pdf", nobrowser)
    src = _write_resume(resume, tmp_path)
    assert export.main([str(src), "--format", "pdf", "-o", str(tmp_path / "o.pdf")]) == 3


def test_cli_write_permission_error_exits_1(resume, tmp_path, monkeypatch, capsys):
    import export

    def denied(*a, **k):
        raise PermissionError(13, "Permission denied", "o.md")
    src = _write_resume(resume, tmp_path)
    monkeypatch.setattr(Path, "write_text", denied)
    assert export.main([str(src), "--format", "md", "-o", str(tmp_path / "o.md")]) == 1
    err = capsys.readouterr().err
    assert "cannot write" in err and "close it if it is open" in err
