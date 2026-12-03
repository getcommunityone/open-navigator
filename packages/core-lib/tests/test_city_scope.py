"""A city scope compares whole, normalized place names, never substrings (#946, #1171)."""

from core_lib.text import normalize_place_name, place_name_sql


def test_city_forms_are_one_place():
    assert normalize_place_name("Tuscaloosa") == "tuscaloosa"
    assert normalize_place_name("  City of  Tuscaloosa ") == "tuscaloosa"
    assert normalize_place_name("Jefferson city") == "jefferson"


def test_a_county_or_school_district_stays_its_own_place():
    assert normalize_place_name("Tuscaloosa County") != normalize_place_name("Tuscaloosa")
    assert normalize_place_name("Tuscaloosa City School District") != normalize_place_name("Tuscaloosa")


def test_sql_is_an_equality_on_the_bound_parameter():
    sql = place_name_sql("p.jurisdiction_name", "$3::text")
    assert sql.endswith("= $3::text") and "lower(btrim(p.jurisdiction_name))" in sql
    assert "LIKE" not in sql.upper()
