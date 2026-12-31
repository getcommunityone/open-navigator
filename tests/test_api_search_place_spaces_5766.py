"""#5766: a place is found when its name is typed without its space ("mountainbrook"), or with one too many.

SQL is only built here; the comparison is worked out from the same tables. No warehouse figures.
"""

from __future__ import annotations

import pytest

from api.routes import search_postgres as sp

NO_FILTERS = (None, None, ["city", "town", "county"], None, None, None, None, False)


@pytest.mark.parametrize("typed,joined", [
    ("mountainbrook", "mountainbrook"), ("Mountain Brook", "mountainbrook"), ("El Paso", "elpaso"),
    ("newt", None), ("new t", None), ("", None), (None, None),
])
def test_only_a_name_long_enough_is_compared_without_its_spaces(typed, joined) -> None:
    assert sp.run_together(typed) == joined


@pytest.mark.parametrize("typed,first_word", [
    ("mountainbrook", "mountain"), ("elpaso", "el"), ("newyork", "new"), ("south field", "southfield"),
])
def test_the_text_index_is_asked_for_the_first_word_of_the_listed_name(typed: str, first_word: str) -> None:
    asked = sp.run_together_prefixes(sp.run_together(typed)).split(" | ")
    assert any(first_word.startswith(a[:-2]) if a.endswith(":*") else first_word == a for a in asked)


@pytest.mark.parametrize("typing", [False, True])
def test_a_place_matches_without_its_space_in_the_list_and_while_typing(typing: bool) -> None:
    (place,), params = sp._jurisdiction_branches("mountainbrook", *NO_FILTERS, name_starts=typing)
    where = place.split("WHERE", 1)[1]
    assert sp._run_together_sql("$1", starts=typing) in where
    assert any("moun:*" in str(p) for p in params)


def test_the_state_typed_after_it_still_counts() -> None:
    (place,), params = sp._jurisdiction_branches("mountainbrook al", *NO_FILTERS)
    assert params[1:3] == ["mountainbrook", "AL"]
    assert "state_code = $3 AND (replace(" in place


def test_an_exact_name_ranks_before_one_that_matches_without_its_spaces() -> None:
    assert sp.WHOLE_NAME_SCORE > sp.RUN_TOGETHER_SCORE > sp.NAME_START_SCORE
    (place,), _ = sp._jurisdiction_branches("mountainbrook", *NO_FILTERS)
    assert place.index(f"THEN {sp.WHOLE_NAME_SCORE} ") < place.index(f"THEN {sp.RUN_TOGETHER_SCORE} ")


def test_a_short_name_is_compared_as_before() -> None:
    (place,), _ = sp._jurisdiction_branches("newt", *NO_FILTERS, name_starts=True)
    assert f"THEN {sp.RUN_TOGETHER_SCORE} " not in place
