"""Offline tests for the Pass 2 review page (#3042): private names cut to "First L.", real topic names."""

import json

import pytest
from llm.gemini import pass2_review as pr


@pytest.mark.parametrize(
    ("quote", "expected"),
    [
        (
            "Hi, my name is Jane Doe and I live here.",
            "Hi, my name is Jane D. and I live here.",
        ),
        ("My name's Jane Doe.", "My name's Jane D."),
        ("my name is Jane Doe and", "my name is Jane D. and"),
        ("name is Bob Smith-Jones and I object", "name is Bob S. and I object"),
        ("I am Tracy Etter, a retired engineer", "I am Tracy E., a retired engineer"),
        ("I'm Jane O'Brien and I oppose this", "I'm Jane O. and I oppose this"),
        ("I’m Jane Doe", "I’m Jane D."),
        ("This is Mary Ann McDonald speaking", "This is Mary M. speaking"),
        ("MY NAME IS Jane Doe", "MY NAME IS Jane D."),
        ("Jane Doe, 123 Oak Hill, and I object", "Jane D., 123 Oak Hill, and I object"),
        ("I am Tracy Etter.", "I am Tracy E."),
    ],
)
def test_self_introduced_names_are_cut_to_first_initial(quote, expected):
    assert pr.shorten_names(quote) == expected


@pytest.mark.parametrize(
    "quote",
    [
        "I am against this data center because of the noise",  # lower case: not a name
        "I'm Jane and I live here",  # a first name alone is allowed
        "this is Tuscaloosa County, not Atlanta",  # a place, not a person
        "We moved here from Jane Doe Road last year",  # no introduction
    ],
)
def test_text_that_is_not_a_self_introduction_is_left_alone(quote):
    assert pr.shorten_names(quote) == quote


def test_the_turns_heard_name_is_cut_wherever_it_appears():
    assert pr.shorten_names(
        "Tracy Etter here. Ms. Etter has lived here 20 years.", "Tracy Etter"
    ) == ("Tracy E. here. Ms. E. has lived here 20 years.")
    assert pr.shorten_names("Thank you, Etter.", "Etter") == "Thank you, E."
    assert pr.shorten_names("no name heard", "-") == "no name heard"


@pytest.mark.parametrize(
    ("quote", "expected"),
    [
        # names with a capital inside, and non-ASCII names (review refutation, 12-10)
        ("My name is LaShonda Jones.", "My name is LaShonda J."),
        ("My name is DeShawn Williams, I live in District 3.", "My name is DeShawn W., I live in District 3."),
        ("My name is Jane DeLuca.", "My name is Jane D."),
        ("My name is José Núñez.", "My name is José N."),
        ("I'm Ángela Pérez.", "I'm Ángela P."),
        # a name beside an address anywhere in the quote, not only at its start
        ("Good evening, Jane Doe, 1234 Elm Street.", "Good evening, Jane D., [address removed]."),
        ("For the record, Jane Doe, 1234 Elm Street.", "For the record, Jane D., [address removed]."),
        # other introductions
        ("Name's Jane Doe", "Name's Jane D."),
        ("Jane Doe here, from Cottondale.", "Jane D. here, from Cottondale."),
        ("Jane Doe, resident of Tuscaloosa.", "Jane D., resident of Tuscaloosa."),
        ("Hi, I'm Jane, Jane Doe, and I oppose this.", "Hi, I'm Jane, Jane D., and I oppose this."),
        ("My name is Dr. Jane Doe.", "My name is Dr. Jane D."),
        ("My name is jane doe.", "My name is jane d."),
        ("My name is Jane Q. Doe.", "My name is Jane D."),
        # addresses the old pattern missed
        ("I live at 12 Oak Hill Circle", "I live at [address removed]"),
        ("out at 1234 Highway 69 South", "out at [address removed]"),
        ("at 1234 County Road 45 now", "at [address removed] now"),
    ],
)
def test_names_the_first_rule_leaked_are_cut(quote, expected):
    assert pr.private_quote(quote, "public", None) == expected


@pytest.mark.parametrize(
    "quote",
    [
        "I am Very Concerned",
        "This is Black Warrior River water.",
        "I'm Alabama Power's customer.",
        "I'm Not Sure.",
        "my name is not important.",
    ],
)
def test_ordinary_capitalised_text_is_not_cut(quote):
    assert pr.private_quote(quote, "public", None) == quote


def test_a_heard_role_word_is_not_cut_and_a_street_keeps_the_surname():
    assert pr.shorten_names("Thank you, Chairman. Go on.", "Chairman") == "Thank you, Chairman. Go on."
    assert pr.shorten_names("John Smith lives on Smith Street. Mr. Smith.", "John Smith") == (
        "John S. lives on Smith Street. Mr. S."
    )
    assert pr.shorten_names("LaShonda Jones speaking", "LaShonda Jones") == "LaShonda J. speaking"


def test_only_officials_and_staff_keep_names_in_their_quotes():
    quote = "My name is Jane Doe, call me at 205-555-1234"
    assert (
        pr.private_quote(quote, "official", None)
        == "My name is Jane Doe, call me at [phone removed]"
    )
    assert (
        pr.private_quote(quote, "staff", None)
        == "My name is Jane Doe, call me at [phone removed]"
    )
    for role in ("public", "unknown", None):
        assert (
            pr.private_quote(quote, role, None)
            == "My name is Jane D., call me at [phone removed]"
        )


def test_topic_names_come_from_the_curated_topic_seed():
    assert pr.topic_of("water-fluoridation.p1-fluoridate") == "Water fluoridation"
    assert pr.topic_of("local-taxation.abatement") == "Local taxation"
    assert (
        pr.topic_of("access-to-health-care.crisis-response") == "Access to health care"
    )
    assert pr.topic_of("jobs-and-workforce.clawbacks") == "Jobs and workforce"
    assert pr.topic_of("not-a-topic.x") is None
    assert pr.topic_of(None) is None


def test_collect_shortens_a_public_speakers_name_and_keeps_an_officials(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(
        "llm.gemini.audio_extract.tier1_subquestions",
        lambda: [("data-centers", "data-centers.p1-allow", "allow a data center")],
    )
    transcript = tmp_path / "t.txt"
    transcript.write_text(
        "5 | s1:S1 | official | Mayor Ann Marks | I am Ann Marks, your mayor, and I support the data center plan.\n"
        "120 | s1:S2 | public | Tracy Etter | My name is Tracy Etter and I am against this data center plan.\n"
        "200 | s1:S3 | public | - | I am a student and I am against the data center plan here."
    )
    folder = tmp_path / "v1"
    folder.mkdir()
    side = {"proposition_slug": "data-centers.p1-allow"}
    report = {
        "transcript": str(transcript),
        "sides_kept": [
            {
                **side,
                "side": "for",
                "turn_id": "T1",
                "role": "official",
                "t0_sec": 5,
                "quote": "I am Ann Marks, your mayor, and I support",
            },
            {
                **side,
                "side": "against",
                "turn_id": "T2",
                "role": "public",
                "t0_sec": 120,
                "quote": "My name is Tracy Etter and I am against this",
            },
            {
                **side,
                "side": "against",
                "turn_id": "T3",
                "role": "public",
                "t0_sec": 200,
                "flagged": "student",
                "quote": "I am a student and I am against",
            },
        ],
    }
    (folder / "pass2-v1-20261210T000000Z-report.json").write_text(json.dumps(report))
    [rec] = pr.collect(
        tmp_path, [{"video_id": "v1", "place": "Athens", "date": "2026-04-27"}]
    )
    assert [s["quote"] for s in rec["sides"]] == [
        "I am Ann Marks, your mayor, and I support",
        "My name is Tracy E. and I am against this",
    ]
    assert all(s["topic"] == "Data centers" for s in rec["sides"])
