"""Shared path guard: output files must never land inside the skills repo."""
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def inside_skills_repo(path) -> bool:
    try:
        Path(path).resolve().relative_to(REPO_ROOT)
        return True
    except ValueError:
        return False


def refuse_repo_output(path) -> bool:
    """Print a message and return True when `path` is inside the skills repo."""
    if inside_skills_repo(path):
        print(f"Refusing to write {path}: it is inside the skills repo ({REPO_ROOT}). "
              "Choose a folder outside it, e.g. ~/Documents/resumes.", file=sys.stderr)
        return True
    return False
