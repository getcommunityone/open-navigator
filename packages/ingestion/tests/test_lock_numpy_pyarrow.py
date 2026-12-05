"""The lock must pair pyarrow 26 with NumPy 2 (#1632).

pyarrow 26 refuses to import beside NumPy 1 ("pyarrow requires NumPy 2.0 or newer") but does not declare that
requirement, so no resolver or ``pip check`` reports the mismatch. CI installs from ``requirements.txt`` and never
reads ``uv.lock``, so this test is the only place a lock that pins NumPy 1 shows up before a developer's
``uv sync`` builds a venv that cannot read parquet.
"""

from __future__ import annotations

import re
from pathlib import Path

LOCK = Path(__file__).resolve().parents[3] / "uv.lock"


def locked_versions(name: str) -> list[tuple[int, ...]]:
    """Every version of ``name`` in the lock (uv may lock one per Python version)."""
    found = re.findall(rf'^name = "{re.escape(name)}"\nversion = "(\d+(?:\.\d+)*)', LOCK.read_text(), re.MULTILINE)
    return [tuple(int(part) for part in version.split(".")) for version in found]


def test_the_lock_names_both_packages():
    assert locked_versions("pyarrow"), "pyarrow is not in uv.lock"
    assert locked_versions("numpy"), "numpy is not in uv.lock"


def test_the_lock_pairs_pyarrow_26_with_numpy_2():
    if min(locked_versions("pyarrow")) < (26,):
        return  # an older pyarrow still imports beside NumPy 1
    too_old = [v for v in locked_versions("numpy") if v < (2,)]
    assert not too_old, (
        f"uv.lock pins NumPy {too_old}, but pyarrow 26 needs NumPy 2 at import: "
        "a venv built with `uv sync` could not read parquet"
    )
