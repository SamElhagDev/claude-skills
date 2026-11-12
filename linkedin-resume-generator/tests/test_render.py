import json
import os

import pytest

from render import (HEADINGS, TEMPLATES, format_date, format_range, iter_sections,
                    render_html, resolve_template)


def test_dates():
    assert format_range("2021-03", "") == "Mar 2021 – Present"
    assert format_range("2017-06", "2021-02") == "Jun 2017 – Feb 2021"
    assert format_range("", "2020") == "2020"
    assert format_date("2017") == "2017"
    assert format_date("2021-03") == "Mar 2021"


def test_headings():
    assert HEADINGS["certificates"] == "Certifications"
    assert HEADINGS["volunteer"] == "Volunteering"
    assert HEADINGS["work"] == "Experience"


def test_iter_sections_order(resume):
    keys = [k for k, _, _ in iter_sections(resume, ["work", "education", "skills"])]
    assert keys == ["summary", "work", "education", "skills"]


def test_iter_sections_skips_empty(resume):
    keys = [k for k, _, _ in iter_sections(resume, ["publications", "work"])]
    assert keys == ["summary", "work"]


def test_ats_is_ats_safe(resume):
    html = render_html(resume, resolve_template("ats"))
    for bad in ["<table", "<img", "<svg", "<header", "<footer", "column-count", "columns:"]:
        assert bad not in html
    for h in ["Summary", "Experience", "Education", "Skills"]:
        assert f">{h}</h2>" in html
    assert "alex@example.com" in html and "Mar 2021 – Present" in html
    assert '<meta charset="utf-8">' in html


def test_escaping(resume):
    html = render_html(resume, resolve_template("classic"))
    assert "R&amp;D &lt;team&gt;" in html and "<team>" not in html


def test_non_ascii(resume):
    resume["basics"]["name"] = "José Müller"
    assert "José Müller".upper() in render_html(resume, resolve_template("classic")).upper()


def test_resolve_mine_falls_back(tmp_path):
    (tmp_path / "classic").mkdir()
    (tmp_path / "user").mkdir()
    assert resolve_template("mine", root=tmp_path) == tmp_path / "classic"


def test_resolve_mine_newest(tmp_path):
    (tmp_path / "classic").mkdir()
    for n, t in (("a", 1000), ("b", 2000)):
        d = tmp_path / "user" / n
        d.mkdir(parents=True)
        s = d / "settings.json"
        s.write_text("{}")
        os.utime(s, (t, t))
    assert resolve_template("mine", root=tmp_path) == tmp_path / "user" / "b"


def test_resolve_unknown_and_absolute(tmp_path):
    with pytest.raises(FileNotFoundError):
        resolve_template("nope")
    assert resolve_template(str(tmp_path)) == tmp_path
    assert TEMPLATES.name == "templates"


def test_classic_layout_and_css_vars(resume):
    html = render_html(resume, resolve_template("classic"))
    assert "letter-spacing" in html and "Georgia" in html
    assert "@page" in html and "Letter" in html


def test_css_vars_emitted(resume, tmp_path):
    (tmp_path / "style.css").write_text("body{}")
    (tmp_path / "settings.json").write_text(json.dumps(
        {"layout": "ats", "section_order": ["work"], "css_vars": {"accent": "#123"}}))
    html = render_html(resume, tmp_path)
    assert ":root{--accent:#123}" in html


def test_cli_missing_resume_and_repo_output(tmp_path, capsys):
    import render
    from _paths import REPO_ROOT
    assert render.main([str(tmp_path / "none.json"), "-o", str(tmp_path / "o.html")]) == 1
    assert render.main([str(tmp_path / "none.json"), "-o", str(REPO_ROOT / "o.html")]) == 2
