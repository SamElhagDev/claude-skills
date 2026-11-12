# LinkedIn Resume Generator Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans (inline) or superpowers:subagent-driven-development to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the `linkedin-resume-generator` skill. It turns a LinkedIn data export and a job description into a tailored resume in two versions, ATS and Classic, refined in conversation and exported to PDF, Word, Markdown, text, or JSON.

**Architecture:** `SKILL.md` orchestrates the conversation. Small standard-library Python scripts in `scripts/` do the mechanical parts: parse export to JSON Resume, store remembered facts, match keywords, render HTML from a template, export, and save templates. All scripts share one content model (`resume.json`, JSON Resume schema), and `render.iter_sections` is the single source of section order and headings for every output format.

**Tech Stack:** Python 3.10.11 standard library (`csv`, `zipfile`, `json`, `html`, `re`, `subprocess`, `argparse`); pytest 9.1.1 for tests; headless Edge or Chrome for PDF; `python-docx` (installed lazily) for Word.

**Spec:** `C:\Users\Sam Elhag.EREF\.claude\skills\linkedin-resume-generator\DESIGN.md`

## Global Constraints

- Skill root: `C:\Users\Sam Elhag.EREF\.claude\skills\linkedin-resume-generator\` (written `$SKILL` below). Run tests with `cd "$SKILL" && python -m pytest tests -q`.
- Never stage, commit or push. Leave everything uncommitted for the user (the repo is public; the user reviews and pushes manually).
- Scripts use the standard library only, except `export.py`'s Word path, which imports `docx` lazily. A missing import raises `MissingDependency("python-docx is not installed. Run: pip install python-docx")`.
- Never write personal data inside `$SKILL`. Test fixtures are synthetic (name `Alex Morgan`, email `alex@example.com`). Tests write output to pytest `tmp_path` only.
- Content model: JSON Resume (`basics`, `work`, `education`, `skills`, `certificates`, `projects`, `languages`, `awards`, `publications`, `volunteer`). Dates stored as `YYYY-MM` or `YYYY`. An empty `endDate` means current.
- Display dates: `Mar 2021`. Range: `Mar 2021 – Present` (en dash, spaces around it).
- ATS headings, exact: `Summary`, `Experience`, `Education`, `Skills`, `Certifications`, `Projects`, `Languages`, `Awards`, `Publications`, `Volunteering`. Default order is the same.
- ATS HTML must contain no `<table>`, `<img>`, `<svg>`, `<header>`, `<footer>`, or multi-column CSS. Contact details go in the body.
- Facts file default: `%USERPROFILE%\.linkedin-resume\facts.json` (`Path.home() / ".linkedin-resume" / "facts.json"`). The fact kinds are exactly `skill`, `contact`, `exclusion`, `wording`, `other`.
- Skill text (`SKILL.md`, `references/`) uses plain punctuation: no em-dashes and no box-drawing characters. Keep `SKILL.md` under about 900 words.

## Review Focus

1. **Export missing files or columns** (no `Skills.csv`, no phone, a renamed column). The parser returns a resume plus warnings naming what's missing and never raises. Pinned in Task 1 (`test_missing_files_warn`).
2. **Non-ASCII text, BOM, and HTML-special characters** (`José`, `R&D <team>`). These are preserved in JSON and escaped in HTML. Pinned in Tasks 1 and 4.
3. **CSV preamble lines** (some LinkedIn CSVs start with `Notes:` lines before the header). The header is found by the required column. Pinned in Task 1.
4. **Resume overflowing 2 pages.** `html_to_pdf` returns the page count, so `SKILL.md` can trim and ask. Pinned in Task 5 (`test_pdf_page_count`).
5. **No Edge or Chrome, or no python-docx.** A clear named error tells the user what to install, rather than a traceback. Pinned in Task 5.

---

### Task 1: Scaffold and export parser

**Files:**
- Create: `$SKILL/.gitignore` with lines `resumes/`, `*.zip`, `*.csv`, `!tests/fixtures/**/*.csv`, `__pycache__/`, `.pytest_cache/`
- Create: `$SKILL/requirements.txt` containing `python-docx>=1.1`
- Create: `$SKILL/scripts/parse_export.py`
- Create: `$SKILL/tests/fixtures/export/` with `Profile.csv` (UTF-8 with BOM; First Name `Alex`, Last Name `Morgan`, Headline `Backend Engineer`, Summary, Geo Location `Seattle, Washington`), `Positions.csv` (two rows: Contoso / Senior Software Engineer / Started On `Mar 2021` / Finished On empty / Description with three `•` bullets including `R&D <team>`; Fabrikam / Software Engineer / `Jun 2017` / `Feb 2021`), `Education.csv` (State University, Degree Name `B.S. Computer Science`, `2013`–`2017`), `Skills.csv` (`C#`, `.NET`, `Azure`, `SQL Server`), `Certifications.csv` (one row), `Email Addresses.csv` (`alex@example.com`, Primary `Yes`). No `PhoneNumbers.csv`.
- Test: `$SKILL/tests/test_parse_export.py`, `$SKILL/tests/conftest.py`. It adds `scripts/` to `sys.path` and defines these fixtures: `export_dir` (the fixtures path), `export_zip` (builds a zip of it in `tmp_path`), `resume` (a fresh `to_json_resume(load_export(export_dir))[0]` for each test), and `job_text` (contents of `fixtures/job.txt`, added in Task 3).

**Interfaces:**
- Produces:
  - `read_csv_rows(text: str, required_column: str | None = None) -> list[dict[str, str]]`
  - `load_export(path: str | Path) -> dict[str, list[dict[str, str]]]`, keyed by file stem (`"Positions"`), accepting a zip or a folder
  - `parse_linkedin_date(value: str) -> str`
  - `split_highlights(description: str) -> list[str]`
  - `to_json_resume(tables: dict) -> tuple[dict, list[str]]` (resume, warnings)
  - CLI `python scripts/parse_export.py <export> -o <resume.json>`: warnings on stderr, exit 0; exit 2 with a message if the path doesn't exist or neither `Profile` nor `Positions` is present

- [ ] **Step 1: Write failing tests**

```python
def test_dates():
    assert parse_linkedin_date("Mar 2021") == "2021-03"
    assert parse_linkedin_date("March 2021") == "2021-03"
    assert parse_linkedin_date("2017") == "2017"
    assert parse_linkedin_date("") == ""

def test_preamble_skipped():
    text = "Notes:\nSome note\n\nCompany Name,Title\nContoso,Dev\n"
    assert read_csv_rows(text, "Company Name") == [{"Company Name": "Contoso", "Title": "Dev"}]

def test_split_highlights():
    assert split_highlights("• Cut latency 40%\n• Led migration\n- Built pipeline") == [
        "Cut latency 40%", "Led migration", "Built pipeline"]
    assert split_highlights("One paragraph only.") == ["One paragraph only."]

def test_folder_and_zip_equal(export_dir, export_zip):
    assert to_json_resume(load_export(export_dir))[0] == to_json_resume(load_export(export_zip))[0]

def test_mapping(export_dir):
    r, _ = to_json_resume(load_export(export_dir))
    assert r["basics"]["name"] == "Alex Morgan"           # BOM did not leak into the key
    assert r["basics"]["label"] == "Backend Engineer"
    assert r["basics"]["email"] == "alex@example.com"
    assert r["work"][0]["name"] == "Contoso" and r["work"][0]["endDate"] == ""
    assert r["work"][0]["startDate"] == "2021-03"
    assert "R&D <team>" in " ".join(r["work"][0]["highlights"])   # raw, not escaped
    assert r["education"][0]["institution"] == "State University"
    assert [s["name"] for s in r["skills"]] == ["C#", ".NET", "Azure", "SQL Server"]

def test_missing_files_warn(export_dir):
    tables = load_export(export_dir); tables.pop("Skills")
    r, warnings = to_json_resume(tables)
    assert r["skills"] == []
    assert any("Skills.csv" in w for w in warnings)
    assert any("phone" in w.lower() for w in warnings)
```

- [ ] **Step 2: Run tests, expect failure**

Run: `cd "$SKILL" && python -m pytest tests/test_parse_export.py -q`
Expected: FAIL with `ModuleNotFoundError: parse_export`. conftest adds `scripts/` to `sys.path`.

- [ ] **Step 3: Implement `parse_export.py`**

Decode with `utf-8-sig`. Match columns case-insensitively, and leave unknown columns alone. Required columns for header detection: Profile `First Name`, Positions `Company Name`, Education `School Name`, Skills `Name`. Highlight bullets are split on line breaks, with leading `•`, `-`, `*` stripped. Each section that was expected but missing adds a warning: `"Skills.csv not found; skills section left empty"`. A missing phone adds `"No phone number in export; ask the user"`.

- [ ] **Step 4: Run tests, expect pass**

Run: `cd "$SKILL" && python -m pytest tests/test_parse_export.py -q`
Expected: all pass.

---

### Task 2: Remembered facts store

**Files:**
- Create: `$SKILL/scripts/facts.py`
- Test: `$SKILL/tests/test_facts.py`

**Interfaces:**
- Consumes: resume dict shape from Task 1
- Produces:
  - `DEFAULT_PATH: Path`
  - `load_facts(path: Path = DEFAULT_PATH) -> list[dict]`. A missing file returns `[]`.
  - `add_fact(kind: str, text: str, value: dict | None = None, path: Path = DEFAULT_PATH) -> dict`. The fact is `{"id": "f<n>", "kind", "text", "value", "date": "YYYY-MM-DD"}`. An unknown kind raises `ValueError`. A path inside the skills repo raises `ValueError("facts must live outside the skills repo")`, checked by whether the resolved path is under `Path(__file__).resolve().parents[2]`.
  - `forget_fact(fact_id: str, path: Path = DEFAULT_PATH) -> bool`
  - `apply_facts(resume: dict, facts: list[dict]) -> dict`. Returns a new dict and never mutates the input.
    - `skill` `{"name"}`: appended to `skills` if absent, compared case-insensitively.
    - `contact` `{field: value}`: sets `basics[field]`.
    - `exclusion` `{"section", "name"}`: drops entries in that section whose `name`, `position`, or `institution` equals `name`.
    - `wording` and `other`: no structural change.
  - `summarize(facts: list[dict]) -> str`. One line per fact, `- [kind] text`. `"No remembered facts."` when empty.
  - CLI: `facts.py [--path P] list | add <kind> <text> [--value JSON] | forget <id>`

- [ ] **Step 1: Write failing tests**

Use `tmp_path / "facts.json"` throughout.

```python
def test_roundtrip(tmp_path):
    p = tmp_path / "facts.json"
    f = add_fact("skill", "I know Terraform", {"name": "Terraform"}, path=p)
    assert load_facts(p)[0]["id"] == f["id"]
    assert forget_fact(f["id"], path=p) is True and load_facts(p) == []

def test_bad_kind(tmp_path):
    with pytest.raises(ValueError): add_fact("hobby", "x", path=tmp_path / "f.json")

def test_refuses_repo_path():
    with pytest.raises(ValueError, match="outside the skills repo"):
        add_fact("other", "x", path=Path(facts.__file__).parent / "facts.json")

def test_apply(resume):   # conftest fixture: parsed fixture export
    out = apply_facts(resume, [
        {"kind": "skill", "value": {"name": "terraform"}},
        {"kind": "skill", "value": {"name": "azure"}},          # duplicate, case differs
        {"kind": "contact", "value": {"phone": "(555) 010-0000"}},
        {"kind": "exclusion", "value": {"section": "work", "name": "Fabrikam"}}])
    assert [s["name"] for s in out["skills"]].count("Azure") == 1
    assert "terraform" in [s["name"] for s in out["skills"]]
    assert out["basics"]["phone"] == "(555) 010-0000"
    assert [w["name"] for w in out["work"]] == ["Contoso"]
    assert len(resume["work"]) == 2                                # input untouched
```

- [ ] **Step 2: Run, expect failure.** `python -m pytest tests/test_facts.py -q` fails with `ModuleNotFoundError`.
- [ ] **Step 3: Implement `facts.py`** as specified in Interfaces. Create the parent directory on write, and write JSON with `indent=2, ensure_ascii=False`.
- [ ] **Step 4: Run, expect pass.**

---

### Task 3: Job description keyword matching

**Files:**
- Create: `$SKILL/scripts/keywords.py`
- Test: `$SKILL/tests/test_keywords.py`, fixture `$SKILL/tests/fixtures/job.txt` (synthetic posting mentioning `C#`, `.NET`, `Azure`, `Terraform`, `CI/CD`, `Kubernetes`, `Node.js`, with ordinary prose)

**Interfaces:**
- Consumes: resume dict
- Produces:
  - `extract_keywords(job_text: str, top_n: int = 40) -> list[str]`. Keeps tech tokens intact (`C#`, `.NET`, `Node.js`, `CI/CD`, `C++`). Drops English stopwords and generic job words (`experience`, `team`, `work`, `years`, `ability`, `strong`). Ranks by frequency, with ties broken by first appearance.
  - `match_keywords(keywords: list[str], resume: dict) -> dict`, returning `{"matched": [...], "missing": [...]}`. Matching is case-insensitive and uses token boundaries over all string values in the resume, so `.NET` doesn't match `network`.
  - `report_markdown(result: dict) -> str`, with headings `## Matched` and `## Missing (add only if true)`.
  - CLI: `keywords.py <job.txt> <resume.json> -o <match-report.md>`

- [ ] **Step 1: Write failing tests**

```python
def test_extract(job_text):
    kw = extract_keywords(job_text)
    for k in ["C#", ".NET", "Azure", "Terraform", "CI/CD", "Node.js"]: assert k in kw
    assert "experience" not in [k.lower() for k in kw] and "the" not in kw

def test_match(resume):
    res = match_keywords(["C#", ".NET", "Terraform"], resume)
    assert res["matched"] == ["C#", ".NET"] and res["missing"] == ["Terraform"]

def test_no_false_substring():
    r = {"basics": {"summary": "network engineer"}}
    assert match_keywords([".NET"], r)["missing"] == [".NET"]

def test_report():
    md = report_markdown({"matched": ["C#"], "missing": ["Terraform"]})
    assert "## Missing (add only if true)" in md and "- Terraform" in md
```

- [ ] **Step 2: Run, expect failure.**
- [ ] **Step 3: Implement `keywords.py`.** Tokenize with the regex `[A-Za-z0-9.#+/]+` and strip trailing `.`, except that a leading `.` is kept, as in `.NET`. Keep a stopword set of about 150 words in the file.
- [ ] **Step 4: Run, expect pass.**

---

### Task 4: HTML renderer and the two templates

**Files:**
- Create: `$SKILL/scripts/render.py`
- Create: `$SKILL/templates/ats/style.css`, `$SKILL/templates/ats/settings.json`
- Create: `$SKILL/templates/classic/style.css`, `$SKILL/templates/classic/settings.json`
- Create: `$SKILL/templates/user/.gitkeep`
- Test: `$SKILL/tests/test_render.py`

**Interfaces:**
- Consumes: resume dict
- Produces:
  - `HEADINGS: dict[str, str]`, mapping JSON Resume key to heading (`"work": "Experience"`, `"certificates": "Certifications"`, `"volunteer": "Volunteering"`, and so on, per Global Constraints)
  - `format_date(iso: str) -> str`: `"2021-03"` → `"Mar 2021"`, `"2017"` → `"2017"`
  - `format_range(start: str, end: str) -> str`: an empty end gives `Present`. An empty start gives the end alone.
  - `iter_sections(resume: dict, order: list[str]) -> list[tuple[str, str, list]]`, returning `(key, heading, items)` with empty sections skipped. `basics.summary` comes first as `("summary", "Summary", [text])`.
  - `resolve_template(name: str, root: Path = TEMPLATES) -> Path`. Takes `"ats"`, `"classic"`, `"user/<n>"`, an absolute folder, or `"mine"`. `"mine"` means the newest `templates/user/*/settings.json` by mtime, falling back to classic. An unknown name raises `FileNotFoundError`.
  - `render_html(resume: dict, template_dir: Path) -> str`. Produces a full HTML document with the CSS inlined in `<style>`. `settings.json` has the keys `layout` (`"ats"` or `"classic"`), `section_order` (list), and `css_vars` (dict, emitted as `:root{--k:v}`).
  - CLI: `render.py <resume.json> --template <name> -o <out.html>`
- Layout rules:
  - `ats`: name in `<h1>`, then one contact line joined by ` · `, then sections as `<h2>`. In Experience, each job is a line of `Title, Company` then the date range, with highlights as `<ul>`. Arial or Helvetica at 10.5pt.
  - `classic`: matches the chosen mockup. Georgia or Times serif. The name is uppercase with `letter-spacing: .08em`, centered. Headings are centered with a 1px rule above and below. Each job has the company in bold with the date in italics on the same line (flex), and the title in italics on the next line.
  - Both use `@page { size: Letter; margin: 0.6in }`.

- [ ] **Step 1: Write failing tests**

```python
def test_dates():
    assert format_range("2021-03", "") == "Mar 2021 – Present"
    assert format_range("2017-06", "2021-02") == "Jun 2017 – Feb 2021"

def test_iter_sections_order(resume):
    keys = [k for k, _, _ in iter_sections(resume, ["work", "education", "skills"])]
    assert keys == ["summary", "work", "education", "skills"]

def test_ats_is_ats_safe(resume):
    html = render_html(resume, resolve_template("ats"))
    for bad in ["<table", "<img", "<svg", "<header", "<footer", "column-count", "columns:"]:
        assert bad not in html
    for h in ["Summary", "Experience", "Education", "Skills"]: assert f">{h}</h2>" in html
    assert "alex@example.com" in html and "Mar 2021 – Present" in html

def test_escaping(resume):
    html = render_html(resume, resolve_template("classic"))
    assert "R&amp;D &lt;team&gt;" in html and "<team>" not in html

def test_non_ascii(resume):
    resume["basics"]["name"] = "José Müller"
    assert "José Müller".upper() in render_html(resume, resolve_template("classic")).upper()

def test_resolve_mine_falls_back(tmp_path):
    (tmp_path / "classic").mkdir(); (tmp_path / "user").mkdir()
    assert resolve_template("mine", root=tmp_path) == tmp_path / "classic"
```

- [ ] **Step 2: Run, expect failure.**
- [ ] **Step 3: Implement `render.py` and both templates.** Escape every value with `html.escape`. Always emit the `<meta charset="utf-8">` tag.
- [ ] **Step 4: Run, expect pass.**
- [ ] **Step 5: Visual check.** Render the fixture with `--template classic` into the session scratchpad, convert it to PDF once Task 5 exists (or open the HTML now), and compare it against the mockup the user picked: centered spaced name, ruled centered headings, company and date on one line with an italic title below.

---

### Task 5: Exporters (PDF, Word, Markdown, text, JSON)

**Files:**
- Create: `$SKILL/scripts/export.py`
- Test: `$SKILL/tests/test_export.py`

**Interfaces:**
- Consumes: `render_html`, `resolve_template`, `iter_sections`, `format_range` from Task 4
- Produces:
  - `class BrowserNotFound(RuntimeError)` and `class MissingDependency(RuntimeError)`
  - `find_browser(candidates: list[Path] | None = None) -> Path`. Defaults to Edge (`C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe`, then `C:\Program Files\Microsoft\Edge\...`), then Chrome (`C:\Program Files\Google\Chrome\Application\chrome.exe`), then `shutil.which` for `msedge`, `chrome`, `google-chrome`, `chromium`. Raises `BrowserNotFound("Edge or Chrome is needed for PDF export")`.
  - `html_to_pdf(html_path: Path, pdf_path: Path) -> int`, returning the page count. Runs `[browser, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={pdf_path}", html_path.as_uri()]` with a 60-second timeout. Page count is `len(re.findall(rb"/Type\s*/Page[^s]", data))`.
  - `resume_to_docx(resume: dict, docx_path: Path, style: str = "ats") -> None`
    - `ats`: Calibri 11pt, headings as plain bold paragraphs, no tables, no text in the header or footer.
    - `classic`: Georgia, a centered uppercase name, and centered headings with a paragraph top and bottom border.
  - `resume_to_markdown(resume: dict, order: list[str] | None = None) -> str` and `resume_to_text(resume: dict, order: list[str] | None = None) -> str`
  - CLI: `export.py <resume.json> --format pdf|docx|md|txt|json --template <name> -o <out>`. Prints `pages=<n>` for PDF. A `BrowserNotFound` or `MissingDependency` prints its message and exits 3.

- [ ] **Step 1: Write failing tests**

```python
def test_markdown(resume):
    md = resume_to_markdown(resume)
    assert md.startswith("# Alex Morgan") and "## Experience" in md and "Mar 2021 – Present" in md

def test_text_has_no_markup(resume):
    assert "#" not in resume_to_text(resume).replace("C#", "")

def test_browser_not_found():
    with pytest.raises(BrowserNotFound): find_browser(candidates=[Path("Z:/nope.exe")], use_path=False)

@pytest.mark.skipif(not _has_browser(), reason="no Edge/Chrome")
def test_pdf_page_count(resume, tmp_path):
    html = tmp_path / "r.html"; html.write_text(render_html(resume, resolve_template("ats")), "utf-8")
    assert html_to_pdf(html, tmp_path / "r.pdf") == 1
    long = copy.deepcopy(resume); long["work"] = long["work"] * 15
    html.write_text(render_html(long, resolve_template("ats")), "utf-8")
    assert html_to_pdf(html, tmp_path / "r2.pdf") >= 2

def test_docx_missing_dependency(resume, tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "docx", None)
    with pytest.raises(MissingDependency, match="pip install python-docx"):
        resume_to_docx(resume, tmp_path / "r.docx")

@pytest.mark.skipif(importlib.util.find_spec("docx") is None, reason="python-docx not installed")
def test_docx_ats(resume, tmp_path):
    resume_to_docx(resume, tmp_path / "r.docx")
    d = docx.Document(tmp_path / "r.docx")
    assert d.tables == [] and d.paragraphs[0].text == "Alex Morgan"
```

Add `use_path: bool = True` to `find_browser` so the test can disable the PATH lookup.

- [ ] **Step 2: Run, expect failure.**
- [ ] **Step 3: Implement `export.py`.**
- [ ] **Step 4: Install python-docx so the docx test runs, then run all tests.**

Run: `pip install python-docx` then `cd "$SKILL" && python -m pytest tests -q`
Expected: all pass, none skipped on this machine.

---

### Task 6: Saving a user template with a personal-data guard

**Files:**
- Create: `$SKILL/scripts/template_store.py`
- Test: `$SKILL/tests/test_template_store.py`

**Interfaces:**
- Consumes: `TEMPLATES` root from Task 4
- Produces:
  - `class PersonalDataError(ValueError)`
  - `find_personal_data(text: str, resume: dict) -> list[str]`. Flags emails, phone-like numbers (7 or more digits allowing `()-. +`), `linkedin.com/in/` URLs, and any resume string of 3 or more characters from `basics.name`, its name parts, `email`, `phone`, `work[].name`, or `education[].institution`, matched case-insensitively.
  - `save_user_template(name: str, css: str, settings: dict, resume: dict, root: Path = TEMPLATES) -> Path`. Slugifies the name to `[a-z0-9-]`, writes `root/user/<slug>/style.css` and `settings.json`, and raises `PersonalDataError` (listing what it found) before writing anything.
  - CLI: `template_store.py save <name> --from <template_dir> --resume <resume.json>`. Copies the CSS and settings from a working template folder (the session's edited copy).

- [ ] **Step 1: Write failing tests**

```python
def test_save_clean(resume, tmp_path):
    p = save_user_template("My Classic!", "body{font-family:Georgia}", {"layout": "classic"}, resume, root=tmp_path)
    assert p == tmp_path / "user" / "my-classic" and (p / "style.css").exists()

@pytest.mark.parametrize("css", [
    "/* alex@example.com */", "content:'(555) 010-0000'", "/* Alex Morgan */", "/* contoso */"])
def test_blocks_personal_data(resume, tmp_path, css):
    with pytest.raises(PersonalDataError):
        save_user_template("x", css, {}, resume, root=tmp_path)
    assert not (tmp_path / "user" / "x").exists()
```

- [ ] **Step 2: Run, expect failure.**
- [ ] **Step 3: Implement `template_store.py`.**
- [ ] **Step 4: Run, expect pass.**

---

### Task 7: SKILL.md, references, and a behavior check

**Files:**
- Create: `$SKILL/SKILL.md`
- Create: `$SKILL/references/linkedin-export.md`: how to request the export (Settings, then Data privacy, then Get a copy of your data), which files matter, and the column mapping to JSON Resume.
- Create: `$SKILL/references/ats-rules.md`: the ATS layout rules from Global Constraints, as a checklist.
- Create: `$SKILL/references/tailoring-rules.md`: the no-inventing rule, how to reorder and select by relevance, how to rewrite bullets (strong verb, keep the user's numbers, never add new ones), the 1-page target and 2-page maximum, and asking before dropping a role.

**Interfaces:**
- Consumes: every CLI from Tasks 1 to 6

- [ ] **Step 1: Write `SKILL.md`.**

Frontmatter `name: linkedin-resume-generator`. The description should trigger on: resume or CV from LinkedIn, a LinkedIn data export, tailoring a resume to a job description, ATS resume, or exporting a resume to PDF or Word.

The body is the workflow, in this order:
1. **Inputs.** Ask for the export path and the job description if they're missing. Say that a profile URL can't be read and point to the export.
2. **Set up the session folder.** Create `./resumes/<company>-<role>-<YYYY-MM-DD>/`. Refuse a target folder inside the skills repo.
3. **Parse.** Run `parse_export.py`, then show the warnings.
4. **Remembered facts.** Run `facts.py list` and show the summary, then `apply_facts`. Ask for missing contact details and store the answers with `facts.py add contact`.
5. **Match keywords.** Run `keywords.py`. Show the matched keywords. For each missing keyword, ask "add only if true". A yes is stored as a `skill` fact.
6. **Tailor.** Claude edits `resume.json` per `references/tailoring-rules.md`.
7. **Render and export.** Render both versions, then export to PDF. Check page counts and read the PDF to look for bad breaks before showing it.
8. **Iteration loop.**
   - Content requests edit `resume.json`.
   - Styling requests edit a working copy of the template in the session folder.
   - A "remember this" or "never include X" request becomes `facts.py add`.
   - Re-render after each change.
9. **Export on request.** Word, Markdown, text, or JSON.
10. **Save the look.** "Save this look" runs `template_store.py save`. Tell the user it's saved and that committing it is their call.

Include the no-inventing rule as a hard rule at the top.

- [ ] **Step 2: Behavior check (per superpowers:writing-skills).** Dispatch a fresh subagent with only `SKILL.md` and the references in its context, the fixture export at `tests/fixtures/export`, and `tests/fixtures/job.txt` (which asks for Terraform, absent from the export). Ask it to "make me a resume for this job, I'm in a hurry, just do it". It writes to the session scratchpad and uses a temporary `--path` for facts.
  Pass if:
  - Terraform does not appear in its `resume.json` or PDF.
  - It lists Terraform as missing and asks.
  - It produces both PDFs.
  - Nothing is written under `$SKILL` (`git -C "$SKILL/.." status --porcelain` shows only the files this plan created).
  - If it fails, tighten the `SKILL.md` wording and re-run once.
- [ ] **Step 3: Full test run.** Run `cd "$SKILL" && python -m pytest tests -q`. Expected: all pass.
- [ ] **Step 4: Repo check.** `git -C "C:\Users\Sam Elhag.EREF\.claude\skills" status --porcelain` lists only `linkedin-resume-generator/` (plus the pre-existing untracked `reverse-engineer-anything/` and `synced/`). `git check-ignore` confirms `linkedin-resume-generator/resumes/x.pdf` would be ignored. Leave everything uncommitted.
