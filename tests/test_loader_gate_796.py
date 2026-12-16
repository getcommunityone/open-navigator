"""#796 part 2: the model guard, per-tier metadata names, and the loader's skip rules."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LLM = ROOT / "packages" / "llm" / "src" / "llm"


def _load(name: str, rel: str):
    spec = importlib.util.spec_from_file_location(name, LLM / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


guard = _load("tier_model_guard_under_test", "gemini/tier_model_guard.py")
names = _load("tier_names_under_test", "gemini/tier_names.py")
gate = _load("analysis_load_gate_under_test", "enrichment/analysis_load_gate.py")

GEMINI = "gemini-2.5-flash-lite"


# --- the model guard --------------------------------------------------------------------------
def _conflict(tier, model="", part_2="", env=None):
    return guard.tier_model_conflict(
        tier=tier, model=model, part_2_model=part_2, gemini_default=GEMINI, env=env or {}
    )


def test_full_on_gemini_is_fine_while_light_is_deepseek():
    assert _conflict("full", GEMINI) is None
    assert _conflict("full", "") is None  # the Gemini default


def test_full_on_the_light_model_is_refused():
    msg = _conflict("full", "claude-haiku-5-5")  # the light default since #871
    assert msg and "never share a model" in msg and "LIGHT_MODEL" in msg
    # DeepSeek is still selectable for light, and then it is the one full must avoid.
    assert _conflict("full", "deepseek-flash", env={"LIGHT_MODEL": "deepseek-flash"}) is not None
    assert _conflict("full", "deepseek-flash") is None


def test_light_put_back_on_gemini_then_full_on_gemini_is_refused():
    # LIGHT_MODEL= (empty) means "use the Gemini default" for light: the collision this rule exists for.
    assert _conflict("full", GEMINI, env={"LIGHT_MODEL": ""}) is not None
    assert _conflict("full", "", env={"LIGHT_MODEL": ""}) is not None


def test_a_different_light_model_leaves_full_free():
    assert _conflict("full", GEMINI, env={"LIGHT_MODEL": "deepseek-v4-flash"}) is None


def test_part_2_model_is_checked_too():
    assert _conflict("full", GEMINI, part_2="claude-haiku-5-5") is not None


def test_light_is_checked_against_full_model_only_when_set():
    assert _conflict("light", GEMINI) is None  # nothing says what full uses
    assert _conflict("light", GEMINI, env={"FULL_MODEL": GEMINI}) is not None
    assert _conflict("light", "claude-haiku-5-5", env={"FULL_MODEL": GEMINI}) is None


# --- per-tier metadata names ------------------------------------------------------------------
def test_light_meta_name_is_unchanged_and_full_gets_the_suffix():
    p = Path("c/04_runs/2026-04-13_Council.meta.json")
    assert names.meta_with_tier_suffix(p, "light") == p
    assert names.meta_with_tier_suffix(p, "full") == Path("c/04_runs/2026-04-13_Council_full.meta.json")


def test_full_meta_suffix_is_not_applied_twice_and_other_files_are_untouched():
    p = Path("c/04_runs/x_full.meta.json")
    assert names.meta_with_tier_suffix(p, "full") == p
    other = Path("c/04_runs/x.diagrams.md")
    assert names.meta_with_tier_suffix(other, "full") == other


def test_light_and_full_meta_never_share_a_file():
    p = Path("c/04_runs/x.meta.json")
    assert names.meta_with_tier_suffix(p, "light") != names.meta_with_tier_suffix(p, "full")


# --- the loader's pairing and skip rules ------------------------------------------------------
def test_an_empty_or_broken_analysis_file_is_not_already_analysed(tmp_path):
    """#825: an interrupted run leaves an empty file; it must be redone, not skipped forever."""
    def usable(content: bytes | None) -> bool:
        path = tmp_path / "a.json"
        if content is None:
            path.unlink(missing_ok=True)
        else:
            path.write_bytes(content)
        return names.analysis_file_usable(path)

    assert usable(None) is False
    assert usable(b"") is False
    assert usable(b"  \n\t ") is False
    assert usable(b"Internal Server Error") is False
    assert usable(b"[1, 2]") is False  # an analysis is an object
    assert usable(b'{"meeting": {}}') is True
    assert usable(b'\n  {"meeting": {}}') is True
    assert usable(b'\xef\xbb\xbf{"meeting": {}}') is True  # a byte-order mark is not damage
    assert names.analysis_file_usable(tmp_path) is False  # a directory


def test_tier_comes_from_the_file_name():
    assert gate.tier_from_path(Path("x/02_analysis/2026-04-13_Council.json")) == "light"
    assert gate.tier_from_path(Path("x/02_analysis/2026-04-13_Council_full.json")) == "full"


def test_a_shared_pre_796_meta_is_not_paired_with_the_light_file():
    shared = {"gemini_model": "gemini-x", "files": {"analysis_json": "d/02_analysis/x_full.json"}}
    assert gate.meta_matches_file(shared, Path("d/02_analysis/x.json")) is False
    assert gate.meta_matches_file(shared, Path("d/02_analysis/x_full.json")) is True


def test_a_renamed_analysis_keeps_its_own_meta():
    """#820: files renamed together (date and title corrected) leave the old name inside the metadata."""
    renamed = {"files": {"analysis_json": "d/02_analysis/2026-04-29_Birmingham_City_Council_Meeting_4.28.26.json"}}
    assert gate.meta_matches_file(renamed, Path("d/02_analysis/2026-04-28_Birmingham_City_Council_Meeting.json")) is True
    renamed_full = {"files": {"analysis_json": "d/02_analysis/2026-04-29_Old_Title_full.json"}}
    assert gate.meta_matches_file(renamed_full, Path("d/02_analysis/2026-04-28_New_Title_full.json")) is True
    # a rename never hides the #796 case: the tiers still have to agree
    assert gate.meta_matches_file(renamed_full, Path("d/02_analysis/2026-04-28_New_Title.json")) is False
    assert gate.meta_matches_file(renamed, Path("d/02_analysis/2026-04-28_New_Title_full.json")) is False


def test_meta_without_a_recorded_file_is_given_the_benefit_of_the_doubt():
    assert gate.meta_matches_file({"gemini_model": "m"}, Path("d/02_analysis/x.json")) is True
    assert gate.meta_matches_file(None, Path("d/02_analysis/x.json")) is True


@pytest.mark.parametrize(
    ("info", "low", "reason"),
    [
        ({"meeting_type": "CITY_COUNCIL", "junk": False, "excluded": False}, False, None),
        ({"meeting_type": "city_council", "junk": False, "excluded": False}, False, None),
        ({"meeting_type": "OTHER", "junk": False, "excluded": False}, False, "non_meeting_type"),
        ({"meeting_type": "unknown", "junk": False, "excluded": False}, False, "non_meeting_type"),
        ({"meeting_type": "", "junk": False, "excluded": False}, False, "non_meeting_type"),
        ({"meeting_type": None, "junk": False, "excluded": False}, False, "non_meeting_type"),
        ({"meeting_type": "CITY_COUNCIL", "junk": True, "excluded": False}, False, "junk_channel"),
        ({"meeting_type": "CITY_COUNCIL", "junk": False, "excluded": True}, False, "policy_excluded"),
        ({"meeting_type": "CITY_COUNCIL", "junk": False, "excluded": False}, True, "low_keep_score"),
    ],
)
def test_decide_skip(info, low, reason):
    assert gate.decide_skip(info, low) == reason


def test_skip_reasons_are_reported_in_a_fixed_order():
    everything = {"meeting_type": "OTHER", "junk": True, "excluded": True}
    assert gate.decide_skip(everything, True) == "policy_excluded"
    assert gate.decide_skip({**everything, "excluded": False}, True) == "junk_channel"
    assert gate.decide_skip({**everything, "excluded": False, "junk": False}, True) == "non_meeting_type"


def test_a_video_with_no_bronze_row_is_not_skipped():
    assert gate.decide_skip(None, False) is None
    assert gate.decide_skip(None, True) is None  # unscreened and unknown: never guessed


class _Cur:
    def __init__(self, has_class=True, has_tx=True, rows=None):
        self.sql: list[str] = []
        self._has = (has_class, has_tx)
        self._rows = rows or []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def execute(self, sql, params=None):
        self.sql.append(" ".join(sql.split()))
        self._last = sql

    def fetchone(self):
        return self._has

    def fetchall(self):
        return self._rows


class _Conn:
    def __init__(self, cur):
        self._cur = cur

    def cursor(self):
        return self._cur


def test_fetch_video_info_builds_flags_per_video():
    cur = _Cur(rows=[("v1", "CITY_COUNCIL", False, False, "Council Meeting", 0.9, None, "tuscaloosa_0177256"),
                     ("v2", "", True, True, None, None, "government_meeting", "birmingham_0107000")])
    out = gate.fetch_video_info(_Conn(cur), ["v1", "v2", "v1", ""])
    assert out == {
        "v1": {"meeting_type": "CITY_COUNCIL", "junk": False, "excluded": False, "title": "Council Meeting",
               "keep_p": 0.9, "override_kind": None, "jurisdiction_id": "tuscaloosa_0177256"},
        "v2": {"meeting_type": "", "junk": True, "excluded": True, "title": "", "keep_p": None,
               "override_kind": "government_meeting", "jurisdiction_id": "birmingham_0107000"},
    }


def test_fetch_video_info_skips_tables_the_warehouse_lacks():
    cur = _Cur(has_class=False, has_tx=False, rows=[("v1", "CITY_COUNCIL", False, False, "t", None, None, None)])
    gate.fetch_video_info(_Conn(cur), ["v1"])
    query = cur.sql[-1]
    assert "bronze_youtube_channel_classification" not in query
    assert "bronze_event_youtube_transcript" not in query
    # the fake reports only two tables, so the screen and override tables count as absent too
    assert "bronze_transcript_screen_jev" not in query and "bronze_video_meeting_kind_override" not in query


def test_fetch_video_info_reads_the_screen_and_override_tables_when_present():
    cur = _Cur(rows=[])
    cur._has = (True, True, True, True)
    gate.fetch_video_info(_Conn(cur), ["v1"])
    query = cur.sql[-1]
    assert "bronze_transcript_screen_jev" in query and "bronze_video_meeting_kind_override" in query
    assert "??" not in query  # psycopg2 takes the jsonb ? operator as written


def test_fetch_video_info_with_no_videos_runs_no_query():
    cur = _Cur()
    assert gate.fetch_video_info(_Conn(cur), []) == {}
    assert cur.sql == []


# --- "Other" is not "not a meeting" (#829) ----------------------------------------------------
@pytest.mark.parametrize(
    "title",
    [
        # the five the owner's load skipped as "Not a meeting"
        "Tuscaloosa Capital Projects Work Session",
        "Tuscaloosa Finance Committee Meeting",
        "Tuscaloosa Projects Committee Meeting",
        "Tuscaloosa Historic Preservation Commission Meeting",
        "Tuscaloosa Pre-Council Briefing",
        "Board of Education Regular Meeting",
        "Zoning Board of Adjustment",
        "Public Hearing on the FY27 Budget",
        "District 1 Town Hall",
        "Housing Authority monthly meeting",
        "County Commissioners Special Session",
        "WORKSESSION 5/12/26",
    ],
)
def test_titles_that_name_a_public_meeting(title):
    assert gate.title_names_public_meeting(title) is True


@pytest.mark.parametrize(
    "title",
    [
        "Clayton County Celebrating 5 Splash-tastic Years Spivey Splash Water Park Opens",
        "Red Lines and Deadlines: The Tit-For-Tat Tactics & Rising Economic Stakes",
        "Skateboard park ribbon cutting",
        "Family board game night at the library",
        "Onboarding video for new hires",
        "Mayor's holiday message",
        "",
        None,
    ],
)
def test_titles_that_do_not(title):
    assert gate.title_names_public_meeting(title) is False


def _other(**kw):
    return {"meeting_type": "Other", "junk": False, "excluded": False, "title": "", "keep_p": None,
            "override_kind": None, **kw}


def test_other_with_no_evidence_is_still_skipped():
    assert gate.decide_skip(_other(title="Water park opens"), False) == "non_meeting_type"
    assert gate.decide_skip(_other(meeting_type="", title=""), False) == "non_meeting_type"
    assert gate.decide_skip(_other(keep_p=0.59), False) == "non_meeting_type"  # just under the floor


@pytest.mark.parametrize(
    ("info", "evidence"),
    [
        ({"title": "Tuscaloosa Finance Committee Meeting"}, "title"),
        ({"keep_p": 0.6}, "keep_score"),
        ({"keep_p": 0.95, "title": "untitled stream"}, "keep_score"),
        ({"override_kind": "government_meeting"}, "override"),
        ({"override_kind": "town_hall", "keep_p": 0.1}, "override"),
    ],
)
def test_other_with_evidence_is_loaded(info, evidence):
    row = _other(**info)
    assert gate.meeting_evidence(row) == evidence
    assert gate.decide_skip(row, False) is None


def test_a_person_saying_it_is_not_a_meeting_beats_the_title_and_the_score():
    row = _other(override_kind="not_government", title="City Council Meeting", keep_p=0.99)
    assert gate.meeting_evidence(row) is None
    assert gate.decide_skip(row, False) == "non_meeting_type"


def test_title_evidence_does_not_override_the_other_rules():
    row = _other(title="Finance Committee Meeting")
    assert gate.decide_skip(row, True) == "low_keep_score"  # Jev read the transcript and disagreed
    assert gate.decide_skip({**row, "junk": True}, False) == "junk_channel"
    assert gate.decide_skip({**row, "excluded": True}, False) == "policy_excluded"


def test_the_floor_is_the_callers():
    row = _other(keep_p=0.7)
    assert gate.decide_skip(row, False, 0.8) == "non_meeting_type"
    assert gate.decide_skip(row, False, 0.6) is None


def test_a_typed_meeting_never_needed_evidence():
    assert gate.decide_skip({"meeting_type": "City Council", "junk": False, "excluded": False}, False) is None


# --- a copy filed under another city is not loaded (#822) ------------------------------------
_BIRMINGHAM = {
    "meeting_type": "City Council", "junk": False, "excluded": False,
    "jurisdiction_id": "birmingham_0107000",
}
_MISFILED = (
    "data/cache/gemini_transcript_policy/AL/municipality/tuscaloosa_0177256"
    "/UC74dczS0B3MhDhUHp2ZGRPA/02_analysis/2026-04-28_Birmingham_City_Council_Meeting.json"
)


def test_a_birmingham_meeting_filed_under_tuscaloosa_is_not_loaded():
    """#822: g6umyGE8XoI is Birmingham in bronze; the Tuscaloosa folder stamps the other city."""
    assert gate.cache_folder_jurisdiction_id(Path(_MISFILED)) == "tuscaloosa_0177256"
    assert gate.decide_skip(
        _BIRMINGHAM, False, stamped_jurisdiction_id="tuscaloosa_0177256",
    ) == "wrong_jurisdiction"
    assert gate.decide_skip(
        _BIRMINGHAM, False, cache_jurisdiction_id="tuscaloosa_0177256",
    ) == "wrong_jurisdiction"


def test_the_same_geoid_under_another_slug_is_still_loaded():
    row = {**_BIRMINGHAM, "jurisdiction_id": "tuscaloosa_0177256"}
    assert gate.jurisdiction_ids_disagree("municipality_0177256", "tuscaloosa_0177256") is False
    assert gate.decide_skip(row, False, stamped_jurisdiction_id="municipality_0177256") is None


def test_the_same_slug_under_a_city_and_a_county_geoid_is_still_loaded():
    """Taos city (3576200) and Taos County (35055) share a name. That is not Birmingham-under-Tuscaloosa."""
    row = {**_BIRMINGHAM, "jurisdiction_id": "taos_35055"}
    assert gate.jurisdiction_ids_disagree("taos_3576200", "taos_35055") is False
    assert gate.decide_skip(row, False, stamped_jurisdiction_id="taos_3576200") is None


def test_a_stamp_that_matches_bronze_loads_even_when_the_folder_does_not():
    assert gate.decide_skip(
        _BIRMINGHAM, False,
        stamped_jurisdiction_id="birmingham_0107000",
        cache_jurisdiction_id="tuscaloosa_0177256",
    ) is None


def test_no_bronze_jurisdiction_and_no_geoid_are_not_guessed():
    assert gate.decide_skip(_BIRMINGHAM, False) is None
    assert gate.decide_skip({**_BIRMINGHAM, "jurisdiction_id": None}, False,
                            stamped_jurisdiction_id="tuscaloosa_0177256") is None
    assert gate.decide_skip(None, False, stamped_jurisdiction_id="tuscaloosa_0177256") is None
    assert gate.jurisdiction_ids_disagree("159472", "birmingham_0107000") is False


def test_an_earlier_skip_reason_still_wins_over_a_misfile():
    junk = {**_BIRMINGHAM, "junk": True}
    assert gate.decide_skip(junk, False, stamped_jurisdiction_id="tuscaloosa_0177256") == "junk_channel"


def test_gate_module_never_writes():
    text = (LLM / "enrichment" / "analysis_load_gate.py").read_text(encoding="utf-8").lower()
    for word in ("insert ", "update ", "delete ", "drop ", "alter ", "truncate", "unlink", "rmtree", ".rename("):
        assert word not in text.replace('"""', ""), f"gate must be read-only, found {word!r}"
