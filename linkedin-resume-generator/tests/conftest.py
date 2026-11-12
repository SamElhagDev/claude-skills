import shutil
import sys
from pathlib import Path

import pytest

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))

FIXTURES = Path(__file__).resolve().parent / "fixtures"


@pytest.fixture
def export_dir():
    return FIXTURES / "export"


@pytest.fixture
def export_zip(tmp_path, export_dir):
    base = shutil.make_archive(str(tmp_path / "export"), "zip", export_dir)
    return Path(base)


@pytest.fixture
def resume(export_dir):
    from parse_export import load_export, to_json_resume
    return to_json_resume(load_export(export_dir))[0]


@pytest.fixture
def job_text():
    return (FIXTURES / "job.txt").read_text(encoding="utf-8")
