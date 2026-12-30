"""The residents inside a decision's own record, as it is served (#5610). Every person here is made up."""

from __future__ import annotations

import asyncio
import copy
import json
import threading

import pytest

from api import privacy_redaction as pr
from api.decision_voices import hide_residents, shorten_ref
from api.routes.decisions import DecisionDetail

PLACE = "tuscaloosa_0177256"


def story(person_id, detail, headline="A neighbor speaks", why="It was discussed."):
    return {
        "person_id": person_id,
        "story_headline": headline,
        "story_detail": detail,
        "why_it_mattered_to_the_decision": why,
    }


def record(
    *stories, held_by=(), against=(), headline="Rezoning approved", statement="The council approved it.", **more
):
    return {
        "headline": headline,
        "decision_statement": statement,
        "human_element": {"personal_stories": list(stories), "humor_and_light_moments": []},
        "competing_views": {
            "dominant_view": {"view_label": "For", "held_by": list(held_by)},
            "counter_views": [{"view_label": "Against", "held_by": list(against)}],
        },
        "smart_brevity": {},
        **more,
    }


def served(data, *, school=False, officials=frozenset(), place="Tuscaloosa", filtered=True):
    """What the endpoint does: the site's filter, then ``hide_residents``."""
    data = copy.deepcopy(data)
    if filtered:
        pr.redact_payload(
            data, pr.SNIPPET_FIELDS, ("AL", place, school), deep_fields=pr.DECISION_JSON_FIELDS, _officials=({}, {})
        )
    return hide_residents(data, place=place, school_board=school, officials=officials)


def only(data, **how):
    """``hide_residents`` alone, on a text the site's filter is taken to have left as it is."""
    return served(data, filtered=False, **how)


def details(data):
    return [s["story_detail"] for s in data["human_element"]["personal_stories"]]


KAREN = f"karen_whitfield_resident_{PLACE}"


# ---- ids


def test_a_residents_id_keeps_the_first_name_and_an_initial_and_an_officials_stays():
    councilor = f"dana_kowalski_councilor_{PLACE}"
    out = served(record(
        story(f"whitfield_karen_resident_{PLACE}", "Asked for a delay."), story(councilor, "Thanked everyone."),
        held_by=[councilor], against=[KAREN, f"qwzx_vbnmq_resident_{PLACE}", "sam_student_tuscaloosa"],
    ))  # fmt: skip
    assert [s["person_id"] for s in out["human_element"]["personal_stories"]] == ["karen_w_resident", councilor]
    assert out["competing_views"]["dominant_view"]["held_by"] == [councilor]
    # When the words don't say which is the first name, only the role is left. A student's id goes.
    assert out["competing_views"]["counter_views"][0]["held_by"] == ["karen_w_resident", "resident"]


def test_ids_are_shortened_under_every_key_and_at_any_depth():
    data = record(against=[{"speaker_id": KAREN, "note": {"person_ids": [KAREN]}}])
    data["competing_views"]["speaker_ids"] = [KAREN]
    data["human_element"]["humor_and_light_moments"] = [{"speaker_id": KAREN, "summary": "A joke."}]
    assert "whitfield" not in json.dumps(served(data)).lower()


@pytest.mark.parametrize(
    "title",
    ["alder", "alderperson", "councilperson", "supervisor", "selectperson", "selectmen", "trustee", "commissioner"],
)
def test_elected_titles_are_officials(title):
    slug = f"dana_kowalski_{title}_{PLACE}"
    out = only(record(story(slug, "Dana Kowalski, who had surgery, thanked everyone.")))
    assert out["human_element"]["personal_stories"][0]["person_id"] == slug
    assert details(out) == ["Dana Kowalski, who had surgery, thanked everyone."]


def test_no_resident_is_named_at_a_school_board():
    out = served(
        record(story(KAREN, "Karen Whitfield asked."), held_by=[f"dana_kowalski_trustee_{PLACE}"], against=[KAREN]),
        school=True,
    )
    assert out["human_element"]["personal_stories"][0]["person_id"] is None
    assert out["competing_views"]["counter_views"][0]["held_by"] == []
    assert out["competing_views"]["dominant_view"]["held_by"] == [f"dana_kowalski_trustee_{PLACE}"]


def test_the_ids_written_from_what_an_item_is_about_lose_the_name_too():
    data = record(
        story(KAREN, "Asked for a delay."), subject_id="lien_karen_whitfield_77", legislation_refs=["appeal_whitfield_karen"],
        place_refs=["place_karen_whitfield_lot", "place_whitfield_street"],
    )  # fmt: skip
    data["competing_views"]["dominant_view"]["held_by_organizations"] = [
        "karen_whitfield",
        "tuscaloosa_housing_authority_0177256",
    ]
    out = served(data)
    assert (out["subject_id"], out["legislation_refs"]) == ("lien_karen_w_77", ["appeal_karen_w"])
    assert out["place_refs"] == ["place_karen_w_lot", "place_whitfield_street"]
    assert out["competing_views"]["dominant_view"]["held_by_organizations"] == ["tuscaloosa_housing_authority_0177256"]
    assert shorten_ref("lien_karen_whitfield_77", [KAREN], "Tuscaloosa") == "lien_karen_w_77"
    assert shorten_ref(None, [KAREN], None) is None


def test_those_ids_hide_the_whole_name_at_a_school_board_and_for_a_child():
    data = record(story(KAREN, "Asked for a delay."), subject_id="appeal_karen_whitfield")
    assert served(data, school=True)["subject_id"] == "appeal_resident"
    assert shorten_ref("appeal_karen_whitfield", [KAREN], "Tuscaloosa", school_board=True) == "appeal_resident"
    child = "maya_whitfield_student_tuscaloosa"
    assert served(record(story(child, "Asked."), subject_id="award_maya_whitfield"))["subject_id"] == "award_resident"
    assert shorten_ref("award_maya_whitfield", [child], "Tuscaloosa") == "award_resident"


# ---- text: as the site's filter leaves it, and "[name]" where a full name is still there


@pytest.mark.parametrize(
    "name", ["Karen Whitfield", "Karen Q. Whitfield", "Whitfield, Karen", "Whitfield Karen", "KAREN WHITFIELD"]
)
def test_a_full_name_the_filter_left_is_masked_in_either_order(name):
    out = only(
        record(
            story(KAREN, f"{name}'s letter was read."),
            headline=f"Delay asked by {name}",
            statement=f"The council heard {name}.",
        )
    )
    assert details(out) == ["[name]'s letter was read."]
    assert (out["headline"], out["decision_statement"]) == ("Delay asked by [name]", "The council heard [name].")


def test_the_text_the_filter_shortened_stays_as_it_is():
    data = record(
        story(KAREN, "Karen Whitfield asked for a delay. James Hollis agreed."),
        statement="Karen Whitfield asked for a delay.",
    )
    filtered = copy.deepcopy(data)
    pr.redact_payload(
        filtered,
        pr.SNIPPET_FIELDS,
        ("AL", "Tuscaloosa", False),
        deep_fields=pr.DECISION_JSON_FIELDS,
        _officials=({}, {}),
    )
    out = served(data)
    assert details(out) == details(filtered)
    assert out["decision_statement"] == filtered["decision_statement"] == "Karen W. asked for a delay."
    assert "a resident" not in json.dumps(out)


def test_an_adult_at_a_school_board_is_not_called_a_student():
    out = served(record(story(KAREN, "Karen Whitfield asked for a delay.")), school=True)
    assert details(out) == ["[name] asked for a delay."]


@pytest.mark.parametrize("text", [
    "Whitfield said the town of Whitfield is growing.",  # a last name alone, and a town
    "Karen said she would come back.",
    "KW and WHITFIELD are the project's short names.",  # an acronym
    "Whitfield Farms and Karen's Diner were named.",
    "Karen Whitfield Realty LLC and the Karen Whitfield Trail were named.",  # a business and a place
    "Anna Karen Whitfieldson spoke.",
])  # fmt: skip
def test_a_single_word_a_business_and_a_place_are_never_touched(text):
    assert details(only(record(story(KAREN, text)))) == [text]


def test_a_word_that_says_how_somebody_is_addressed_is_not_part_of_the_name():
    text = "Bishop Tom L. Whitfield Jr. Day was proclaimed. Coach Whitfield and Pastor Tom Whitfield spoke."
    for slug in (f"bishop_tom_l_whitfield_jr_{PLACE}", f"whitfield_coach_{PLACE}"):
        assert "[name] Whitfield" not in details(only(record(story(slug, text))))[0]
    assert details(only(record(story(f"whitfield_coach_{PLACE}", text)))) == [text]
    assert "Pastor [name] spoke" in details(only(record(story(f"pastor_tom_whitfield_{PLACE}", text))))[0]


def test_a_name_an_organization_or_a_place_of_the_decision_carries_is_left_alone():
    text = "Karen Whitfield won the contract."
    data = record(story(KAREN, text))
    data["competing_views"]["dominant_view"]["held_by_organizations"] = ["karen_whitfield_realty_llc"]
    assert details(only(data)) == [text]
    assert details(only(record(story(KAREN, text), place_refs=["place_karen_whitfield_park"]))) == [text]
    grant = record(story(f"grant_park_resident_{PLACE}", "The swings at Grant Park are old."))
    assert details(only(grant)) == ["The swings at Grant Park are old."]


@pytest.mark.parametrize("slug", [
    f"karen_whitfield_board_member_{PLACE}", f"karen_whitfield_planning_committee_{PLACE}", f"karen_whitfield_city_council_{PLACE}",
    f"karen_whitfield_firefighter_{PLACE}", f"karen_whitfield_clerk_{PLACE}", f"karen_whitfield_staff_{PLACE}",
])  # fmt: skip
def test_board_council_and_staff_members_keep_their_name_in_the_text(slug):
    text = "Karen Whitfield explained the plan."
    assert details(only(record(story(slug, text)))) == [text]


def test_a_title_in_any_text_or_the_places_list_or_another_id_makes_an_official():
    text = "Karen Whitfield explained the plan after her surgery."
    titled = record(story(f"karen_whitfield_{PLACE}", text), statement="Alder Karen Whitfield moved to approve.")
    assert details(only(titled)) == [text]
    assert only(titled)["decision_statement"] == "Alder Karen Whitfield moved to approve."
    listed = only(record(story(f"karen_whitfield_{PLACE}", text)), officials=frozenset({"karen whitfield"}))
    assert details(listed) == [text]
    assert listed["human_element"]["personal_stories"][0]["person_id"] == f"karen_whitfield_{PLACE}"
    assert details(only(record(story(KAREN, text), held_by=[f"karen_whitfield_mayor_{PLACE}"]))) == [text]


@pytest.mark.parametrize(
    "headline", ["Karen Whitfield Appointed to the Library Board", "Council votes to reappoint Karen Whitfield"]
)
def test_somebody_who_takes_a_public_seat_keeps_the_name(headline):
    out = only(record(story(f"karen_whitfield_{PLACE}", "Karen Whitfield thanked the council."), headline=headline))
    assert (out["headline"], details(out)) == (headline, ["Karen Whitfield thanked the council."])


# ---- sensitive stories and children


@pytest.mark.parametrize("detail", [
    "{} said the heart condition is worse.", "{} is a deacon at a church.", "{}, a Black resident, was stopped twice.",
    "{} was convicted in 2019.", "{} survived domestic violence.", "{}, 91 years old, asked for a bench.",
])  # fmt: skip
def test_a_story_about_something_sensitive_loses_the_id_and_the_name(detail):
    out = served(record(
        story(KAREN, detail.format("Karen Whitfield"), headline="Karen Whitfield's Story of Trust"), against=[KAREN], statement="Karen Whitfield spoke.",
    ))  # fmt: skip
    told = out["human_element"]["personal_stories"][0]
    assert told["person_id"] is None
    assert told["story_headline"].startswith("[name]") and "Karen" not in told["story_headline"]
    assert told["story_detail"] == detail.format("[name]")
    # The rest of the record, which says nothing sensitive, stays as it was.
    assert out["competing_views"]["counter_views"][0]["held_by"] == ["karen_w_resident"]
    assert out["decision_statement"] == "Karen W. spoke."


def test_the_same_detail_elsewhere_in_the_record_doesnt_bring_the_name_back():
    data = record(
        story(KAREN, "Karen Whitfield has asthma."), statement="Karen Whitfield, who has asthma, asked for trees."
    )
    assert served(data)["decision_statement"] == "[name], who has asthma, asked for trees."


def test_the_bodys_name_in_an_id_doesnt_make_a_sensitive_story_public():
    out = served(record(story("karen_whitfield_yakima_city_council", "Karen Whitfield has asthma.")), place="Yakima")
    assert (out["human_element"]["personal_stories"][0]["person_id"], details(out)) == (None, ["[name] has asthma."])
    member = served(record(story("karen_whitfield_board_member_yakima", "Karen Whitfield has asthma.")), place="Yakima")
    assert member["human_element"]["personal_stories"][0]["person_id"] is not None


def test_a_clubs_president_keeps_the_name_but_not_beside_an_illness():
    text = "President Karen Whitfield thanked the council."
    assert details(only(record(story(f"karen_whitfield_{PLACE}", text)))) == [text]
    ill = only(record(story(f"karen_whitfield_{PLACE}", "President Karen Whitfield spoke after her surgery.")))
    assert (ill["human_element"]["personal_stories"][0]["person_id"], details(ill)) == (
        None,
        ["President [name] spoke after her surgery."],
    )


def test_a_light_moment_about_an_illness_is_read_the_same_way():
    data = record()
    data["human_element"]["humor_and_light_moments"] = [
        {"speaker_id": KAREN, "summary": "Karen Whitfield joked about her surgery.", "tone": "dry"}
    ]
    assert served(data)["human_element"]["humor_and_light_moments"][0] == {
        "speaker_id": None, "summary": "[name] joked about her surgery.", "tone": "dry",
    }  # fmt: skip


@pytest.mark.parametrize("detail", [
    "Maya Whitfield, an 8-year-old, asked for a slide.", "8-year-old Maya Whitfield asked for a slide.",
    "Fourth-grader Maya Whitfield asked for a slide.", "Maya Whitfield, 12 years old, asked for a slide.",
])  # fmt: skip
def test_a_child_of_any_age_loses_the_name_and_the_id_everywhere(detail):
    slug = f"maya_whitfield_resident_{PLACE}"
    out = served(record(story(slug, detail), against=[slug], headline="Slide approved after Maya Whitfield asks"))
    text = json.dumps(out)
    assert "Maya" not in text and "maya" not in text and "hitfield" not in text
    assert out["competing_views"]["counter_views"][0]["held_by"] == []


def test_a_student_by_the_id_is_never_named_and_the_grown_ups_around_one_are():
    out = served(record(story("maya_ann_whitfield_student_tuscaloosa", "Maya Ann Whitfield asked for a slide.")))
    assert details(out) == ["[name] asked for a slide."]
    parent = record(story(KAREN, "Karen Whitfield, 8-year-old Maya's mother, asked for a slide."), against=[KAREN])
    assert served(parent)["competing_views"]["counter_views"][0]["held_by"] == ["karen_w_resident"]
    teacher = only(record(story(f"karen_whitfield_{PLACE}", "Fourth-grade teacher Karen Whitfield asked.")))
    assert teacher["human_element"]["personal_stories"][0]["person_id"] == "karen_w"
    pastor = only(record(story("karen_whitfield_youth_pastor_tuscaloosa", "Karen Whitfield asked for a delay.")))
    assert pastor["human_element"]["personal_stories"][0]["person_id"] is None


# ---- shapes


def test_a_record_without_people_or_with_odd_shapes_is_left_alone():
    for value in (
        None,
        {},
        "text",
        [],
        7,
        {"personal_stories": None},
        {"personal_stories": ["x", None, 3, {"person_id": None}]},
    ):
        data = {"headline": "Budget approved", "human_element": value, "competing_views": None}
        assert hide_residents(copy.deepcopy(data), place=None, school_board=False) == data


def test_odd_values_beside_a_real_id_do_no_harm():
    data = record(
        {"person_id": KAREN, "story_headline": None, "story_detail": 5},
        against=[None, 3, "", KAREN],
        place_refs="place_x",
        subject_id=9,
    )
    out = only(data)
    assert out["human_element"]["personal_stories"][0] == {
        "person_id": "karen_w_resident",
        "story_headline": None,
        "story_detail": 5,
    }
    assert out["competing_views"]["counter_views"][0]["held_by"] == [3, "karen_w_resident"]
    assert (out["place_refs"], out["subject_id"]) == ("place_x", 9)


def test_it_works_on_the_endpoints_own_model():
    detail = DecisionDetail(
        event_decision_id="d1", **record(story(KAREN, "Karen Whitfield asked."), statement="Karen Whitfield asked.")
    )
    out = hide_residents(detail, place="Tuscaloosa", school_board=False)
    assert out is detail
    sent = out.model_dump_json()
    assert "hitfield" not in sent and "karen_w_resident" in sent
    assert out.decision_statement == "[name] asked."


def test_it_runs_after_the_sites_filter_in_the_filters_own_thread(monkeypatch):
    seen = []

    async def ready():
        return None

    def last(detail):
        seen.append((detail.decision_statement, threading.current_thread() is threading.main_thread()))
        return hide_residents(detail, place="Tuscaloosa", school_board=False)

    monkeypatch.setattr(pr, "ensure_officials", ready)
    detail = DecisionDetail(
        event_decision_id="d1", **record(story(KAREN, "She asked."), statement="Resident Karen Whitfield asked.")
    )
    out = asyncio.run(pr.redact_response(detail, pr.SNIPPET_FIELDS, deep_fields=pr.DECISION_JSON_FIELDS, then=last))
    assert seen == [("Resident Karen W. asked.", False)]
    assert out.decision_statement == "Resident Karen W. asked."
    assert out.human_element["personal_stories"][0]["person_id"] == "karen_w_resident"
