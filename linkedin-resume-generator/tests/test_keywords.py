from keywords import extract_keywords, match_keywords, report_markdown


def test_extract(job_text):
    kw = extract_keywords(job_text)
    for k in ["C#", ".NET", "Azure", "Terraform", "CI/CD", "Node.js"]:
        assert k in kw
    assert "experience" not in [k.lower() for k in kw] and "the" not in kw


def test_match(resume):
    res = match_keywords(["C#", ".NET", "Terraform"], resume)
    assert res["matched"] == ["C#", ".NET"] and res["missing"] == ["Terraform"]


def test_no_false_substring():
    r = {"basics": {"summary": "network engineer"}}
    assert match_keywords([".NET"], r)["missing"] == [".NET"]


def test_nested_and_case():
    r = {"work": [{"highlights": ["built on AZURE", "c# services"]}]}
    assert match_keywords(["Azure", "C#"], r)["matched"] == ["Azure", "C#"]


def test_report():
    md = report_markdown({"matched": ["C#"], "missing": ["Terraform"]})
    assert "## Missing (add only if true)" in md and "- Terraform" in md
    assert "## Matched" in md
