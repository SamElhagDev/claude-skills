import json
from pathlib import Path

import pytest

import facts
from facts import add_fact, apply_facts, forget_fact, load_facts, summarize, update_fact


def test_roundtrip(tmp_path):
    p = tmp_path / "facts.json"
    f = add_fact("skill", "I know Terraform", {"name": "Terraform"}, path=p)
    assert load_facts(p)[0]["id"] == f["id"]
    assert forget_fact(f["id"], path=p) is True and load_facts(p) == []


def test_missing_file_and_forget_unknown(tmp_path):
    p = tmp_path / "nope" / "facts.json"
    assert load_facts(p) == []
    assert forget_fact("f1", path=p) is False


def test_ids_not_reused(tmp_path):
    p = tmp_path / "facts.json"
    a = add_fact("other", "a", path=p)
    b = add_fact("other", "b", path=p)
    forget_fact(a["id"], path=p)
    c = add_fact("other", "c", path=p)
    assert len({a["id"], b["id"], c["id"]}) == 3


def test_fact_shape_and_unicode(tmp_path):
    p = tmp_path / "sub" / "facts.json"
    f = add_fact("wording", "Prefer José", path=p)
    assert set(f) == {"id", "kind", "text", "value", "date"}
    assert f["value"] is None and len(f["date"]) == 10
    assert "José" in p.read_text(encoding="utf-8")


def test_bad_kind(tmp_path):
    with pytest.raises(ValueError):
        add_fact("hobby", "x", path=tmp_path / "f.json")


def test_refuses_repo_path():
    with pytest.raises(ValueError, match="outside the skills repo"):
        add_fact("other", "x", path=Path(facts.__file__).parent / "facts.json")


def test_apply(resume):
    out = apply_facts(resume, [
        {"kind": "skill", "value": {"name": "terraform"}},
        {"kind": "skill", "value": {"name": "azure"}},
        {"kind": "contact", "value": {"phone": "(555) 010-0000"}},
        {"kind": "exclusion", "value": {"section": "work", "name": "Fabrikam"}}])
    assert [s["name"] for s in out["skills"]].count("Azure") == 1
    assert "terraform" in [s["name"] for s in out["skills"]]
    assert out["basics"]["phone"] == "(555) 010-0000"
    assert [w["name"] for w in out["work"]] == ["Contoso"]
    assert len(resume["work"]) == 2


def test_apply_exclusion_position_and_noop(resume):
    pos = resume["work"][0]["position"]
    out = apply_facts(resume, [
        {"kind": "exclusion", "value": {"section": "work", "name": pos}},
        {"kind": "wording", "value": None},
        {"kind": "other", "value": None}])
    assert all(w["position"] != pos for w in out["work"])
    assert out["education"] == resume["education"]


def test_summarize():
    assert summarize([]) == "No remembered facts."
    assert summarize([{"kind": "skill", "text": "I know Terraform"}]) == "- [skill] I know Terraform"


def test_cli(tmp_path, capsys):
    p = str(tmp_path / "facts.json")
    assert facts.main(["--path", p, "add", "skill", "Knows Go", "--value", '{"name": "Go"}']) == 0
    assert facts.main(["--path", p, "list"]) == 0
    assert "f1  [skill] Knows Go" in capsys.readouterr().out
    assert facts.main(["--path", p, "update", "f1", "--text", "Knows Rust"]) == 0
    assert facts.main(["--path", p, "update", "f9", "--text", "x"]) == 1
    assert facts.main(["--path", p, "forget", "f1"]) == 0
    assert json.loads(Path(p).read_text(encoding="utf-8")) == []


@pytest.mark.parametrize("content", ['{"a": 1}', "{not json", '"str"'])
def test_bad_file_not_overwritten(tmp_path, content):
    p = tmp_path / "facts.json"
    p.write_text(content, encoding="utf-8")
    before = p.read_bytes()
    with pytest.raises(ValueError):
        load_facts(p)
    with pytest.raises(ValueError):
        add_fact("other", "x", path=p)
    with pytest.raises(ValueError):
        update_fact("f1", text="x", path=p)
    with pytest.raises(ValueError):
        forget_fact("f1", path=p)
    assert p.read_bytes() == before


def test_non_list_message(tmp_path):
    p = tmp_path / "facts.json"
    p.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="not a JSON list"):
        load_facts(p)


def test_update(tmp_path):
    p = tmp_path / "facts.json"
    f = add_fact("skill", "old", {"name": "A"}, path=p)
    u = update_fact(f["id"], text="new", path=p)
    assert u["id"] == f["id"] and u["text"] == "new" and u["value"] == {"name": "A"}
    u = update_fact(f["id"], value={"name": "B"}, path=p)
    assert u["text"] == "new" and load_facts(p)[0]["value"] == {"name": "B"}
    assert update_fact("f99", text="x", path=p) is None
    assert list(tmp_path.glob(".facts-*")) == []


def test_update_refuses_repo_path():
    with pytest.raises(ValueError, match="outside the skills repo"):
        update_fact("f1", text="x", path=Path(facts.__file__).parent / "facts.json")


def test_summarize_tolerates_missing_keys():
    assert summarize([{}]) == "- [?] "
