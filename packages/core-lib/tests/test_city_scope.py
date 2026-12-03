"""``exact_name_pattern``: a city scope matches the government's name exactly, not as a substring (#1171)."""

from core_lib.text import exact_name_pattern


def test_no_wildcards_around_the_name():
    # "%Tuscaloosa%" also matched "Tuscaloosa County"; the bare name, used with ILIKE, is a case-insensitive equality.
    assert exact_name_pattern("Tuscaloosa") == "Tuscaloosa"
    assert exact_name_pattern("  Lancaster ") == "Lancaster"


def test_like_metacharacters_in_a_name_are_literal():
    assert exact_name_pattern("50%_off\\x") == "50\\%\\_off\\\\x"


def test_blank_is_none():
    assert exact_name_pattern(None) is None
    assert exact_name_pattern("   ") is None
