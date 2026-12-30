"""Server-side redaction of raw private resident speaker slugs (#4744)."""

import pytest

from api.routes.decision_people import redact_speaker_slug, redact_speaker_slugs


def test_shortens_private_resident_slugs_without_surname():
    assert redact_speaker_slug("rodry_rushing_resident_tuscaloosa_01125") == "rodry_r_resident"
    assert redact_speaker_slug("chuck_tracy_resident_baldwin_01003") == "chuck_t_resident"
    assert redact_speaker_slug("john_q_smith_resident_tuscaloosa_01125") == "john_s_resident"


def test_drops_single_name_leaving_role_only():
    assert redact_speaker_slug("donna_resident_baldwin_01003") == "resident"
    assert redact_speaker_slug("unknown_unknown_unknown_pickens_13227") is None


def test_shortens_unknown_role_slugs():
    assert redact_speaker_slug("kyle_dotson_tuscaloosa_01125") == "kyle_d"
    assert redact_speaker_slug("kyle_dotson") == "kyle_d"


def test_keeps_official_slugs_unchanged():
    assert redact_speaker_slug("john_faile_councilor_tuscaloosa") == "john_faile_councilor_tuscaloosa"
    assert redact_speaker_slug("mayor_walt_maddox_tuscaloosa") == "mayor_walt_maddox_tuscaloosa"
    assert redact_speaker_slug("jane_doe_city_attorney_tuscaloosa") == "jane_doe_city_attorney_tuscaloosa"


def test_drops_minors_and_honorific_only():
    assert redact_speaker_slug("jake_miller_student_tuscaloosa") is None
    assert redact_speaker_slug("mrs_gonzalez_resident_tuscaloosa") is None
    assert redact_speaker_slug("mr_smith_tuscaloosa") is None


def test_redact_speaker_slugs_filters_none():
    raw = [
        "rodry_rushing_resident_tuscaloosa_01125",
        "jake_miller_student_tuscaloosa",
        "john_faile_councilor_tuscaloosa",
        "mrs_gonzalez_resident_tuscaloosa",
    ]
    assert redact_speaker_slugs(raw) == [
        "rodry_r_resident",
        "john_faile_councilor_tuscaloosa",
    ]


def test_a_slug_written_last_name_first_keeps_the_first_name_only():
    # #5610. Made-up people.
    assert redact_speaker_slug("whitfield_karen_resident_tuscaloosa_01125") == "karen_w_resident"
    assert redact_speaker_slug("whitfield_karen_tuscaloosa_01125") == "karen_w"
    assert redact_speaker_slug("whitfield_karen") == "karen_w"


def test_a_slug_whose_name_order_is_unknown_gives_no_name():
    assert redact_speaker_slug("qwzx_vbnmq_resident_tuscaloosa") == "resident"
    assert redact_speaker_slug("qwzx_vbnmq_tuscaloosa") is None
    assert redact_speaker_slug("whitfield_karen_councilor_tuscaloosa") == "whitfield_karen_councilor_tuscaloosa"


@pytest.mark.parametrize(
    "slug",
    ["dana_kowalski_alder_madison_5548000", "kowalski_alder_madison", "alder_kowalski_madison", "dana_kowalski_councilperson_x",
     "dana_kowalski_selectmen_dover", "dana_kowalski_select_member_dover", "dana_kowalski_selectboard_member_dover",
     "dana_kowalski_assemblywoman_reno", "dana_kowalski_senator_reno", "dana_kowalski_supervisor_x"],
)  # fmt: skip
def test_elected_titles_are_officials(slug):
    assert redact_speaker_slug(slug) == slug


def test_a_title_that_is_somebodys_last_name_is_not_an_office():
    assert redact_speaker_slug("karen_alder_resident_tuscaloosa") == "karen_a_resident"
    assert redact_speaker_slug("karen_alder_tuscaloosa") == "karen_a"
    assert redact_speaker_slug("karen_judge_resident_tuscaloosa") == "karen_j_resident"
    # A resident, whatever the place's name brings after it.
    assert redact_speaker_slug("karen_whitfield_resident_police_jury_ward") == "karen_w_resident"


def test_a_school_boards_cards_and_search_name_no_resident():
    from api.routes.lenses import _speaker_slugs
    from api.routes.search_postgres import _parse_speaker_slugs

    ids = '["karen_whitfield_resident_dover", "dana_kowalski_trustee_dover", 5]'
    both, officials = ["karen_w_resident", "dana_kowalski_trustee_dover"], ["dana_kowalski_trustee_dover"]
    assert _speaker_slugs({"speaker_ids": ids, "jurisdiction_name": "Dover", "title": "Budget approved"}) == both
    assert _speaker_slugs({"speaker_ids": ids, "jurisdiction_name": "Dover School District", "title": "Budget approved"}) == officials
    # The town's own name doesn't say so; the body's does.
    assert _speaker_slugs({"speaker_ids": ids, "jurisdiction_name": "Dover", "body_name": "Dover School Committee"}) == officials
    assert _parse_speaker_slugs(ids) == both
    assert _parse_speaker_slugs(ids, school_board=True) == officials
    assert _parse_speaker_slugs(None) == _parse_speaker_slugs("not json") == []
