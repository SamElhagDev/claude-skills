from parse_export import (load_export, parse_linkedin_date, read_csv_rows,
                          split_highlights, to_json_resume)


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


def test_bullet_prefix_keeps_leading_numbers():
    assert split_highlights("-40% latency\n- Real bullet") == ["-40% latency", "Real bullet"]


def test_renamed_column_warns(export_dir):
    tables = load_export(export_dir)
    tables["Profile"] = read_csv_rows("Given Name,Last Name\nAlex,Morgan\n", "First Name")
    tables["Skills"] = read_csv_rows("Skill\nPython\n", "Name")
    r, warnings = to_json_resume(tables)
    assert any("Profile.csv" in w and "First Name" in w for w in warnings)
    assert any("Skills.csv" in w and "Name" in w for w in warnings)


def test_non_utf8_csv_loads(tmp_path):
    (tmp_path / "Profile.csv").write_bytes(b"First Name,Last Name\nJos\xe9,Morgan\n")
    tables = load_export(tmp_path)
    assert tables["Profile"][0]["Last Name"] == "Morgan"


def test_non_ascii_name_preserved(tmp_path):
    (tmp_path / "Profile.csv").write_bytes(
        b"\xef\xbb\xbf" + "First Name,Last Name\nJosé,Morgan\n".encode("utf-8"))
    r, _ = to_json_resume(load_export(tmp_path))
    assert r["basics"]["name"] == "José Morgan"


def test_projects_languages_honors(export_dir):
    r, w = to_json_resume(load_export(export_dir))
    assert r["projects"] == [{"name": "Inventory Tracker",
                              "description": "Small tool for tracking stock",
                              "startDate": "2020-01", "endDate": "2020-06",
                              "url": "https://example.com/tracker"}]
    assert r["languages"][0] == {"language": "English",
                                 "fluency": "Native or bilingual proficiency"}
    assert r["awards"] == [{"title": "Employee of the Year",
                            "summary": "Recognized for delivery",
                            "awarder": "Contoso", "date": "2021-12"}]
    assert not [x for x in w if "Projects" in x or "Honors" in x]


def test_unimported_files_warn(export_dir):
    tables = load_export(export_dir)
    tables["Publications"] = [{"Name": "Paper"}]
    tables["Volunteering"] = [{"Company Name": "Charity"}]
    _, w = to_json_resume(tables)
    assert "Publications.csv present but not imported; ask the user what to include" in w
    assert "Volunteering.csv present but not imported; ask the user what to include" in w


def test_cli_refuses_repo_output(export_dir, capsys):
    import parse_export
    from _paths import REPO_ROOT
    assert parse_export.main([str(export_dir), "-o", str(REPO_ROOT / "resume.json")]) == 2
    assert "skills repo" in capsys.readouterr().err
    assert not (REPO_ROOT / "resume.json").exists()
