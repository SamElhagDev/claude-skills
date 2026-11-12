import json
import subprocess
import sys
from pathlib import Path

import pytest

from template_store import PersonalDataError, find_personal_data, save_user_template

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "template_store.py"


def test_save_clean(resume, tmp_path):
    p = save_user_template("My Classic!", "body{font-family:Georgia}", {"layout": "classic"}, resume, root=tmp_path)
    assert p == tmp_path / "user" / "my-classic" and (p / "style.css").exists()
    assert json.loads((p / "settings.json").read_text(encoding="utf-8")) == {"layout": "classic"}


@pytest.mark.parametrize("css", [
    "/* alex@example.com */", "content:'(555) 010-0000'", "/* Alex Morgan */", "/* contoso */"])
def test_blocks_personal_data(resume, tmp_path, css):
    with pytest.raises(PersonalDataError):
        save_user_template("x", css, {}, resume, root=tmp_path)
    assert not (tmp_path / "user" / "x").exists()


def test_blocks_personal_data_in_settings(resume, tmp_path):
    with pytest.raises(PersonalDataError):
        save_user_template("x", "body{}", {"note": "Fabrikam"}, resume, root=tmp_path)
    assert not (tmp_path / "user").exists()


def test_linkedin_url_and_name_part(resume):
    assert find_personal_data("linkedin.com/in/someone", resume)
    assert find_personal_data("/* morgan */", resume)


def test_generic_css_not_flagged(resume):
    css = "h1{color:#1f3a5f;font-size:11pt;margin:0 0 4pt}.a{width:100%;line-height:1.35}"
    assert find_personal_data(css, resume) == []


def test_short_strings_ignored(resume):
    resume = dict(resume, basics={"name": "Al Li", "email": ""})
    assert find_personal_data("al", resume) == []
    assert find_personal_data("a", resume) == []


def test_cli_save(resume, tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "style.css").write_text("body{color:#111}", encoding="utf-8")
    (src / "settings.json").write_text('{"layout": "classic"}', encoding="utf-8")
    rj = tmp_path / "resume.json"
    rj.write_text(json.dumps(resume), encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPT), "save", "Mine", "--from", str(src),
                        "--resume", str(rj), "--root", str(tmp_path / "out")],
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert (tmp_path / "out" / "user" / "mine" / "style.css").exists()


def test_cli_blocks(resume, tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "style.css").write_text("/* alex@example.com */", encoding="utf-8")
    rj = tmp_path / "resume.json"
    rj.write_text(json.dumps(resume), encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPT), "save", "Mine", "--from", str(src),
                        "--resume", str(rj), "--root", str(tmp_path / "out")],
                       capture_output=True, text=True)
    assert r.returncode == 1 and "alex@example.com" in r.stderr
    assert not (tmp_path / "out").exists()


def _names(*n):
    return {"basics": {"name": n[0]}, "work": [], "education": []}


@pytest.mark.parametrize("name", ["Roman Lin", "Tran Wei", "Ali Georgia"])
def test_shipped_templates_pass_word_boundaries(name, tmp_path):
    base = Path(__file__).resolve().parent.parent / "templates" / "classic"
    css = (base / "style.css").read_text(encoding="utf-8")
    settings = json.loads((base / "settings.json").read_text(encoding="utf-8"))
    dest = save_user_template("shipped", css, settings, _names(name), root=tmp_path)
    assert (dest / "style.css").exists()


def test_word_match_case_insensitive_and_company(tmp_path):
    r = _names("Roman Lin")
    r["work"] = [{"name": "Contoso Ltd"}]
    with pytest.raises(PersonalDataError):
        save_user_template("t", "/* Roman Lin */", {}, r, root=tmp_path)
    with pytest.raises(PersonalDataError):
        save_user_template("t", "/* roman */", {}, r, root=tmp_path)
    with pytest.raises(PersonalDataError):
        save_user_template("t", "/* contoso ltd. */", {}, r, root=tmp_path)
    assert find_personal_data("romance linear", r) == []


def test_cli_empty_slug(resume, tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "style.css").write_text("body{}", encoding="utf-8")
    rj = tmp_path / "resume.json"
    rj.write_text(json.dumps(resume), encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPT), "save", "!!!", "--from", str(src),
                        "--resume", str(rj), "--root", str(tmp_path / "out")],
                       capture_output=True, text=True)
    assert r.returncode == 2 and "letter or digit" in r.stderr and "Traceback" not in r.stderr


def test_cli_missing_resume(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "style.css").write_text("body{}", encoding="utf-8")
    r = subprocess.run([sys.executable, str(SCRIPT), "save", "ok", "--from", str(src),
                        "--resume", str(tmp_path / "none.json"), "--root", str(tmp_path / "out")],
                       capture_output=True, text=True)
    assert r.returncode == 1 and "Traceback" not in r.stderr
