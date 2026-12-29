"""The people inside a decision's own record are shortened before it is served (#5610). Every person here is made up."""
from __future__ import annotations

import copy
import json

from api import privacy_redaction as pr
from api.decision_voices import shorten_voices

RECORD = {
    "headline": "Rezoning approved over Karen Whitfield's objection",
    "decision_statement": "The council approved it. Whitfield asked for a delay.",
    "human_element": {
        "personal_stories": [
            {"person_id": "whitfield_karen_resident_tuscaloosa_0177256", "story_headline": "A neighbor of 20 years",
             "story_detail": "Whitfield said traffic is worse. Karen Whitfield asked for a delay near Whitfield Farms.",
             "why_it_mattered_to_the_decision": "Ms. Whitfield's request was discussed."},
            {"person_id": "tom_abernathy_resident_tuscaloosa_0177256", "story_headline": "Tom Abernathy on noise",
             "story_detail": "Abernathy, 91 years old, said his heart condition is worse.",
             "why_it_mattered_to_the_decision": "It put a face on the noise."},
            {"person_id": "dana_kowalski_councilor_tuscaloosa_0177256", "story_headline": "Dana Kowalski",
             "story_detail": "Councilor Dana Kowalski spoke of her surgery.", "why_it_mattered_to_the_decision": "-"},
        ],
        "humor_and_light_moments": [{"speaker_id": "whitfield_karen_resident_tuscaloosa_0177256", "summary": "A joke by Whitfield."}],
    },
    "competing_views": {
        "dominant_view": {"view_label": "For", "held_by": ["dana_kowalski_councilor_tuscaloosa_0177256"],
                          "held_by_organizations": ["tuscaloosa_housing_authority_0177256"]},
        "counter_views": [{"view_label": "Against", "held_by": ["whitfield_karen_resident_tuscaloosa_0177256",
                                                                  "qwzx_vbnmq_resident_tuscaloosa_0177256", "sam_student_tuscaloosa"],
                           "argument": "Qwzx Vbnmq wanted a study."}],
    },
    "smart_brevity": {"lead": "Karen Whitfield asked for a delay."},
}


def served(school: bool = False, officials: frozenset[str] = frozenset()):
    data = copy.deepcopy(RECORD)
    shorten_voices(data, place="Tuscaloosa", school_board=school, officials=officials)
    pr.redact_payload(data, pr.SNIPPET_FIELDS, ("AL", "Tuscaloosa", school), deep_fields=pr.DECISION_JSON_FIELDS, _officials=({}, {}))
    return data


def test_no_residents_last_name_leaves_anywhere():
    text = json.dumps(served()).lower().replace("whitfield farms", "")
    for name in ("whitfield", "abernathy", "vbnmq", "qwzx"):
        assert name not in text


def test_ids_keep_the_first_name_and_an_initial_and_officials_keep_theirs():
    out = served()
    stories = out["human_element"]["personal_stories"]
    assert stories[0]["person_id"] == "karen_w_resident"
    assert stories[2]["person_id"] == "dana_kowalski_councilor_tuscaloosa_0177256"
    assert out["human_element"]["humor_and_light_moments"][0]["speaker_id"] == "karen_w_resident"
    views = out["competing_views"]
    assert views["dominant_view"]["held_by"] == ["dana_kowalski_councilor_tuscaloosa_0177256"]
    assert views["dominant_view"]["held_by_organizations"] == ["tuscaloosa_housing_authority_0177256"]
    assert views["counter_views"][0]["held_by"] == ["karen_w_resident", "resident"]


def test_the_text_still_reads_and_a_business_keeps_its_name():
    out = served()
    first = out["human_element"]["personal_stories"][0]
    assert first["story_detail"] == "Karen W. said traffic is worse. Karen W. asked for a delay near Whitfield Farms."
    assert first["why_it_mattered_to_the_decision"] == "Ms. W.'s request was discussed."
    assert out["decision_statement"] == "The council approved it. Karen W. asked for a delay."
    assert out["competing_views"]["counter_views"][0]["argument"] == "A resident wanted a study."


def test_a_story_about_health_or_age_loses_the_name_and_the_id_but_not_the_words():
    story = served()["human_element"]["personal_stories"][1]
    assert story["person_id"] is None
    assert story["story_headline"] == "A resident on noise"
    assert story["story_detail"] == "A resident, 91 years old, said his heart condition is worse."


def test_an_officials_story_keeps_the_id_and_the_name():
    story = served()["human_element"]["personal_stories"][2]
    assert story["person_id"] == "dana_kowalski_councilor_tuscaloosa_0177256"
    assert story["story_detail"] == "Councilor Dana Kowalski spoke of her surgery."


def test_no_resident_is_named_at_a_school_board():
    out = served(school=True)
    assert out["human_element"]["personal_stories"][0]["person_id"] is None
    assert out["competing_views"]["counter_views"][0]["held_by"] == []
    assert out["competing_views"]["dominant_view"]["held_by"] == ["dana_kowalski_councilor_tuscaloosa_0177256"]


def test_someone_on_the_officials_roster_keeps_the_name_in_the_text():
    data = copy.deepcopy(RECORD)
    data["human_element"]["personal_stories"][0]["person_id"] = "karen_whitfield_tuscaloosa_0177256"
    data["competing_views"]["counter_views"] = []
    data["human_element"]["humor_and_light_moments"] = []
    shorten_voices(data, place="Tuscaloosa", school_board=False, officials=frozenset({"karen whitfield"}))
    assert data["smart_brevity"]["lead"] == "Karen Whitfield asked for a delay."


def test_a_record_without_people_is_left_alone():
    for value in (None, {}, "text", [], {"personal_stories": None}, {"personal_stories": ["x", None]}):
        data = {"headline": "Budget approved", "human_element": value, "competing_views": None}
        before = copy.deepcopy(data)
        shorten_voices(data, place=None, school_board=False)
        assert data == before
