"""Regression guard (#1625): no credentialed Postgres DSNs in api/ or packages/ outside tests."""
from __future__ import annotations

import re
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
_CREDENTIALED_DSN_RE = re.compile(r"postgres(?:ql)?://[^:\s/]+:[^@\s]+@")
_SKIP_PARTS = {"__pycache__", ".venv", "node_modules", ".pytest_cache"}


def _iter_checked_files() -> list[Path]:
    files: list[Path] = []
    for root_name in ("api", "packages"):
        root = _REPO_ROOT / root_name
        if not root.exists():
            continue
        for path in sorted(root.rglob("*")):
            if not path.is_file():
                continue
            rel = path.relative_to(_REPO_ROOT)
            if any(part in _SKIP_PARTS for part in rel.parts):
                continue
            if "tests" in rel.parts or path.name.startswith("test_"):
                continue
            files.append(path)
    return files


def test_no_credentialed_postgres_dsn_outside_tests() -> None:
    hits: list[str] = []
    for path in _iter_checked_files():
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        for lineno, line in enumerate(text.splitlines(), start=1):
            if _CREDENTIALED_DSN_RE.search(line):
                hits.append(f"{path.relative_to(_REPO_ROOT)}:{lineno}")
    assert not hits, (
        "Found credentialed Postgres DSNs outside tests (#1625): " + ", ".join(hits)
    )
