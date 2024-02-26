from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FORBIDDEN_NAMES = {"STATE.md", "TODO.md", "PLAN.md", "NOTES.md", "SCRATCH.md", ".env"}
FORBIDDEN_SUFFIXES = (".db", ".log", ".pyc")


def tracked_files() -> list[str]:
    result = subprocess.run(
        ["git", "ls-files"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    )
    return [line for line in result.stdout.splitlines() if line]


def test_no_internal_notes_or_secrets_tracked() -> None:
    for name in tracked_files():
        path = Path(name)
        assert path.name not in FORBIDDEN_NAMES, name
        assert not name.endswith(FORBIDDEN_SUFFIXES), name
        assert "__pycache__" not in path.parts, name
        assert ".venv" not in path.parts, name


def test_gitignore_covers_required_patterns() -> None:
    ignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for pattern in (
        ".env",
        "*.log",
        "__pycache__/",
        ".pytest_cache/",
        ".ruff_cache/",
        ".mypy_cache/",
        ".coverage",
        "htmlcov/",
        "dist/",
        "build/",
        "*.egg-info/",
        ".venv/",
        "node_modules/",
        ".DS_Store",
    ):
        assert pattern in ignore, pattern


def test_version_single_source() -> None:
    import spanmark

    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert f'version = "{spanmark.__version__}"' in pyproject
