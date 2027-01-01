"""The officials' list: each name and place is worked out once, and plain names take a short way to the same key (#6054)."""

from __future__ import annotations

import pytest
from core_lib.privacy import served
from core_lib.privacy.names import official_name_key


@pytest.mark.parametrize(
    ("name", "key"),
    [
        ("Pat Testman", "pat testman"),
        ("  Pat   Q  Testman ", "pat testman"),
        ("PAT TESTMAN JR", "pat testman"),
        ("A.J. Testman", "aj testman"),
        ("Mary-Ann O'Test III", "mary o'test"),
        ("José Testman", "jos testman"),
        ("Testman", None),
        ("", None),
    ],
)
def test_the_key_of_a_name(name, key) -> None:
    assert official_name_key(name) == key


def test_a_place_with_many_officials_is_worked_out_once(monkeypatch) -> None:
    calls: list[tuple] = []
    real = served.place_key
    monkeypatch.setattr(served, "place_key", lambda s, j: calls.append((s, j)) or real(s, j))
    rows = [{"state_code": "ZZ", "jurisdiction": "City of Testville", "full_name": f"Pat Test{c}", "office": "government"} for c in "abc"]
    by_place, by_state = served.build_official_index(rows, rows)
    assert by_place == {"ZZ|testville": frozenset({"pat testa", "pat testb", "pat testc"})} and by_state == {}
    assert calls == [("ZZ", "City of Testville")]
