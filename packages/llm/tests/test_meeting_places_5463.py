"""Places a meeting mentions (#5463). Every name and address here is made up."""

import json
from types import SimpleNamespace

import pytest
from llm.mentions.referenced import lines, places, prompt, run

HOME = "412 Zzyzx Street"


def line(text, number=1, start=30):
    return lines.Line(number, start, None, text)


def privatize(answer, meeting_lines, tract="01125010100"):
    asked = []

    def tract_of(addresses):
        asked.extend(addresses)
        return [tract for _ in addresses]

    return places.privatize(answer, meeting_lines, tract_of), asked


def test_a_private_home_keeps_its_tract_and_nothing_of_its_address():
    said = [line(f"Next is the variance for {HOME}, the Quill house."), line("Zzyzx Street floods at number 412.", 2, 40)]
    answer = [{"k": "place", "n": 1, "heard": HOME, "type": "address", "home": True, "item": f"variance at {HOME}"}]
    safe, asked = privatize(answer, said)
    assert asked == [HOME]
    assert "zzyzx" not in json.dumps(safe).lower() and "412" not in json.dumps(safe)
    home = next(x for x in safe if x["k"] == "home")
    assert (home["tract"], home["n"]) == ("01125010100", 1)
    assert "q" not in home and "Quill" not in json.dumps(safe)  # no words from the home's line, so no resident's name
    assert next(x for x in safe if x["k"] == "hidden")["lines"] == [1, 2]


def test_a_house_number_is_a_home_even_when_the_model_does_not_say_so():
    safe, _ = privatize([{"k": "place", "n": 1, "heard": HOME, "type": "address"}], [line(f"About {HOME} tonight.")])
    assert [x["k"] for x in safe] == ["home", "hidden"]


def test_a_business_at_a_numbered_address_is_not_a_home():
    row = {"k": "place", "n": 1, "heard": "400 Elm Road", "type": "business"}
    safe, asked = privatize([row], [line("The bakery at 400 Elm Road asked for a sign.")])
    assert safe == [row] and asked == []


def test_a_road_named_like_the_home_is_dropped_too():
    said = [line(f"The house at {HOME}."), line("Traffic on Zzyzx Street.", 2)]
    answer = [
        {"k": "place", "n": 1, "heard": HOME, "type": "address", "home": True},
        {"k": "place", "n": 2, "heard": "Zzyzx Street", "type": "road"},
    ]
    safe, _ = privatize(answer, said)
    assert "zzyzx" not in json.dumps(safe).lower()


def test_a_home_the_lines_do_not_carry_is_dropped_whole():
    answer = [{"k": "place", "n": 1, "heard": "9 Nowhere Lane", "type": "address", "home": True}]
    safe, asked = privatize(answer, [line("Thank you.")])
    assert safe == [] and asked == []


def test_a_spoken_house_number_is_masked():
    assert places.has_house_number("twelve hundred Zzyzx Street")
    assert "Zzyzx" not in places.mask("He lives at twelve hundred Zzyzx Street now.")


def place_check(row, text, place="Testville", decisions=()):
    return places.check([row], [line(text)], place, decisions)


def test_a_place_is_kept_only_when_the_line_says_it():
    row = {"k": "place", "n": 1, "heard": "Elm Park", "type": "park", "d": 1}
    kept, refused = place_check(row, "We will fix Elm Park.", decisions=[("dec1", "Repair a park")])
    assert [(p.name, p.event_decision_id, p.quote, p.start, p.geocode_query) for p in kept] == [
        ("Elm Park", "dec1", "We will fix Elm Park.", 30, "Elm Park")
    ]
    assert place_check(row, "We will fix the roof.")[0] == [] and refused == {}


def test_a_kept_home_row_carries_no_name_query_or_address():
    answer = [{"k": "home", "n": 1, "tract": "01125010100", "type": "address", "item": "a variance", "q": None}]
    (home,), _ = places.check(answer, [line(f"For {HOME}.")], "Testville", ())
    assert (home.name, home.heard, home.geocode_query, home.quote, home.start, home.tract_geoid, home.is_private_home) == (
        None, None, None, None, None, "01125010100", True)  # fmt: skip
    assert home.norm == "home:1"


def test_a_home_never_gets_a_quote_or_a_start_second_even_from_an_older_answer():
    # The clip would play the address, and the line often says the resident's full name.
    answer = [{"k": "home", "n": 1, "tract": "01125010100", "type": "address", "q": "My name is Pat Quill."}]
    (home,), _ = places.check(answer, [line(f"My name is Pat Quill, {HOME}.")], "Testville", ())
    assert (home.quote, home.start) == (None, None)


def test_the_question_asks_for_places_and_names_the_decisions():
    text = prompt.question("Testville", "AL", "Council", [line("Hi.")], decisions=["Rezone a lot"])
    assert '"k":"place"' in prompt.SYSTEM and "1. Rezone a lot" in text
    assert prompt.PROMPT_VERSION == "meeting_references_v4"


def test_an_all_lowercase_transcript_is_sent_whole():
    said = " ".join(f"we talked about item number {k} for a while and then moved on." for k in range(200))
    assert lines.is_lowercase(said) and not lines.is_lowercase("We talked. Then Mayor Ada Quill spoke.")
    meeting = run.Meeting("abc", "Testville", "AL", "Council", lines.to_lines(lines.from_text(said)), lowercase=True)
    assert run.lines_to_send(meeting, run.Lists({}, {}, {})) == meeting.lines
    sent = "\n".join(r["params"]["messages"][0]["content"] for r in run.requests_for(meeting, run.Lists({}, {}, {})))
    assert "item number 0 " in sent and "item number 199 " in sent


def test_text_without_timing_has_no_start_second():
    got = lines.to_lines(lines.from_text("First we met. " * 40))
    assert got and all(x.start is None for x in got)


def test_lines_with_an_address_are_picked():
    said = [line("and so we will go on with the report for everyone here tonight."), line("the lot at 88 elm road floods.", 2)]
    assert [x.number for x in lines.pick(said)] == [2]


@pytest.mark.parametrize("key", ["openpublica:6a39664434fa5571f1c27950", "Ab_-c--9Xyz", "granicus:town_12"])
def test_a_request_id_is_legal_and_gives_back_its_meeting(key):
    custom = run.request_id(key, 3)
    assert len(custom) <= 64 and all(c.isalnum() or c in "_-" for c in custom)
    assert run.split_id(custom, {custom: [key, 3]}) == (key, 3)


def test_the_night_never_buys_past_its_cap():
    assert run.left_tonight(1.0, [0.4, 0.35]) == pytest.approx(0.25)
    assert run.left_tonight(1.0, [1.2]) == 0


def test_only_officials_named_in_full_are_found():
    found = places.officials_named([line("Commissioner Ada Quill moved it, and Ng seconded.")], ["Ada Quill", "Bo Ng"])
    assert [(r.kind, r.name) for r in found] == [("official", "Ada Quill")]


def test_answers_never_log_their_text(caplog):
    result = SimpleNamespace(
        custom_id="x_0",
        result=SimpleNamespace(type="succeeded", message=SimpleNamespace(
            usage=SimpleNamespace(input_tokens=1, output_tokens=1), stop_reason="max_tokens",
            content=[SimpleNamespace(type="text", text=f'[{{"heard":"{HOME}"')])),
    )  # fmt: skip
    assert run.answer_row(result)["answer"] is None and HOME not in caplog.text


def test_saved_answers_hold_no_private_address_across_parts():
    meeting = run.Meeting("abc", "Testville", "AL", "Council", [line(f"The variance at {HOME}."), line("Zzyzx Street again.", 2)])
    rows = [
        {"meeting_id": "abc", "part": 0, "status": "ok", "answer": [{"k": "place", "n": 1, "heard": HOME, "home": True}]},
        {"meeting_id": "abc", "part": 1, "status": "ok", "answer": [{"k": "place", "n": 2, "heard": "Zzyzx Street", "type": "road"}]},
    ]
    original = run.fetch_meetings
    run.fetch_meetings = lambda _cur, _keys: [meeting]
    try:
        run.scrub(None, rows, tracts=lambda _cur, asked: ["01125010100" for _ in asked])
    finally:
        run.fetch_meetings = original
    assert "zzyzx" not in json.dumps([r["answer"] for r in rows]).lower()
    assert [x["tract"] for x in rows[0]["answer"] if x["k"] == "home"] == ["01125010100"]
    assert "_part" not in json.dumps([r["answer"] for r in rows])


def test_private_homes_are_never_geocoding_targets():
    from ingestion.geocode import backfill_places as b

    sql, params = b.build_mention_targets_query("nominatim", limit=50)
    assert "NOT is_private_home" in sql and params == {"limit": 50}
    assert sql.index("street_address IS NULL") < sql.index("LIMIT")


def test_the_night_reads_only_new_meetings_and_builds_by_name():
    from llm.mentions.referenced import nightly

    assert "d.created_at >= %s" in nightly.NEW_SQL and "NOT EXISTS" in nightly.NEW_SQL
    assert nightly.MAX_USD == 1.0
    assert nightly.build_command()[-8:] == [
        "--select", "meeting_place_tract", "meeting_entity_mention", "event_place_geocoded",
        "stg_places__home_address", "int_census__home_area", "event_place_home", "event_decision_home",
    ]  # fmt: skip
    assert "hosting.dbt_guard" in nightly.build_command()
    cmds = nightly.geocode_commands()
    assert len(cmds) == 5
    assert cmds[0][-2:] == ["--source", "census"]
    assert cmds[1][-4:] == ["--source", "nominatim", "--limit", str(nightly.NOMINATIM_A_NIGHT)]
    assert cmds[2][-3:] == ["--backfill-blocks", "--limit", str(nightly.BLOCK_BACKFILL_A_NIGHT)]
    assert cmds[3][-2:] == ["-m", "ingestion.geocode.home_tracts"]  # older extractions' homes (#5560)
    assert cmds[4][-2:] == ["-m", "ingestion.census.block_streets"]  # the streets around them, after their blocks (#5636)


def test_a_failed_place_lookup_never_logs_the_address(monkeypatch):
    from llm.gemini import enrich_analysis_places as enrich

    def fail(*_args, **_kwargs):  # the error's URL holds the query; this address is made up
        raise OSError("https://example.org/?q=12+Oak+Street")

    monkeypatch.setattr(enrich.urllib.request, "urlopen", fail)
    messages: list[str] = []
    handler = enrich.logger.add(messages.append)
    try:
        assert enrich._nominatim_geocode("12 Oak Street", city="Mobile", state="AL") is None
    finally:
        enrich.logger.remove(handler)
    assert "OSError" in messages[0] and "oak" not in messages[0].lower()


def test_a_short_source_leaves_its_pilot_share_to_the_others():
    from llm.mentions.referenced import pilot

    got = pilot.shares(200, {"localview": 500, "youtube_transcript_api": 500, "openpublica": 10, "other": 0})
    assert sum(got.values()) == 200 and got["openpublica"] == 10 and got["other"] == 0


def test_an_address_in_the_decision_number_or_label_is_not_saved():
    # Seen in the pilot: the model wrote words into "d", and addresses into another place's label.
    said = [line(f"The variance at {HOME}."), line("Elm Road floods.", 2)]
    answer = [
        {"k": "place", "n": 1, "heard": HOME, "home": True, "d": f"variance at {HOME}", "item": "a variance"},
        {"k": "place", "n": 2, "heard": "Elm Road", "type": "road", "item": "drainage by 77 Zzyzx Lane", "d": "2"},
    ]
    safe, _ = privatize(answer, said)
    assert "zzyzx" not in json.dumps(safe).lower() and "77" not in json.dumps(safe)
    assert [x.get("d") for x in safe if x["k"] != "hidden"] == ["2", None]


def test_a_home_saves_its_block_group_and_tract():
    # #5560: the lookup returns the block group; the tract is its first 11 digits. Older answers hold only a tract.
    def row(geoid):
        answer = [{"k": "home", "n": 1, "tract": geoid, "type": "address", "item": "a variance", "q": None}]
        (home,), _ = places.check(answer, [line("x")], "Mobile", ())
        return dict(zip(run.PLACE_COLUMNS, run.place_row(run.Meeting("m", "Mobile", "AL", "Council", []), home, "v")))

    new, old = row("011250101002"), row("01125010100")
    assert (new["tract_geoid"], new["block_group_geoid"]) == ("01125010100", "011250101002")
    assert (old["tract_geoid"], old["block_group_geoid"]) == ("01125010100", None)


def test_the_geocoded_places_are_never_a_table_no_job_rebuilds_5947():
    """``event_place_geocoded`` joins the geocode cache this job fills, and ``event_place_home`` reads it. It is a view, so a
    new geocode shows at once. As a table it would have to be built here first, and its protected_after_drop tag released."""
    from pathlib import Path

    from llm.mentions.referenced import nightly

    model = Path(__file__).resolve().parents[3] / "dbt_project/models/marts/event_place_geocoded.sql"
    if "materialized='view'" not in model.read_text():
        built = nightly.HOME_MODELS
        assert built.index("event_place_geocoded") < built.index("event_place_home")
