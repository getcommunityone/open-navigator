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


@pytest.mark.parametrize(
    ("quote", "expected"),
    [
        # privacy refutation (12-10): greetings and openings before a name, with no heard name for the turn
        ("Good evening, Jane Doe from Cottondale.", "Good evening, Jane D. from Cottondale."),
        ("Jane Doe from District 4.", "Jane D. from District 4."),
        ("Hi everybody, Jane Doe, I've lived in Northport 30 years.",
         "Hi everybody, Jane D., I've lived in Northport 30 years."),
        ("Mr. Chairman, Jane Doe, I oppose this.", "Mr. Chairman, Jane D., I oppose this."),
        ("Good evening. Jane Doe. I oppose the rezoning.", "Good evening. Jane D. I oppose the rezoning."),
        ("Name: Jane Doe.", "Name: Jane D."),
        ("Name, Jane Doe. Address, 12 Elm Street.", "Name, Jane D. Address, [address removed]."),
        ("Hello Jane Doe from Northport.", "Hello Jane D. from Northport."),
        # other introductions
        ("Hi, Jane Doe speaking.", "Hi, Jane D. speaking."),
        ("I go by Jane Doe.", "I go by Jane D."),
        ("They call me Jane Doe.", "They call me Jane D."),
        ("Jane Doe is my name.", "Jane D. is my name."),
        ("My name is Jane, and my last name is Doe.", "My name is Jane, and my last name is D."),
        # a name before an address joined by more than a comma
        ("Jane Doe. 1234 Elm Street.", "Jane D. [address removed]."),
        ("Jane Doe; 1234 Elm Street.", "Jane D.; [address removed]."),
        ("Jane Doe of 1234 Elm Street.", "Jane D. of [address removed]."),
        ("Jane Doe at 1234 Elm Street.", "Jane D. at [address removed]."),
        ("Jane Doe - 1234 Elm Street.", "Jane D. - [address removed]."),
        # a surname repeated after the cut name
        ("I'm Jane Doe, J. Doe.", "I'm Jane D., J. D."),
        ("I'm Jane Doe and Ms. Doe is me.", "I'm Jane D. and Ms. D. is me."),
        # other private people a speaker names; a child's full name goes whole
        ("My neighbor Jane Doe agrees.", "My neighbor Jane D. agrees."),
        ("My husband John Doe and I oppose it.", "My husband John D. and I oppose it."),
        ("My son John Doe goes to Central.", "My son [name removed] goes to Central."),
        # contact details
        ("I live at 1234 Elm.", "I live at [address removed]."),
        ("I live at 45 Riverside.", "I live at [address removed]."),
        ("call me at 555-1234", "call me at [phone removed]"),
        ("J-A-N-E D-O-E", "[spelled name removed]"),
    ],
)
def test_names_and_contacts_the_second_rule_leaked_are_cut(quote, expected):
    assert pr.private_quote(quote, "public", None) == expected


@pytest.mark.parametrize(
    "quote",
    [
        "I go to Holy Spirit Catholic Church every week.",
        "This is Holy Spirit Catholic Church",
        "This is Public Comment time",
        "I'm Pro Life",
        "I am Black Lives Matter.",
        "This is Christmas Eve.",
        "I'm with Catholic Charities.",
        "This is Wednesday Night Bible study.",
        "Last year 300 Main Street businesses closed",
        "Section 12 Main Street plan",
        "Resolution 123-2024 passed.",
        "Thank you, Mayor Marks.",
        "Good evening, Commissioners. I oppose this.",
        "Good evening, Tuscaloosa County.",
        "Hi, I'm with the Sierra Club.",
        "I live on Elm Street.",
    ],
)
def test_ordinary_text_the_wider_rules_must_leave_alone(quote):
    assert pr.private_quote(quote, "public", None) == quote


# --- review round 4 (12-10): a name opening the quote with none heard, and a one-word heard name as a first name ---


@pytest.mark.parametrize(
    ("quote", "expected"),
    [
        ("Jane Doe, I'm against this.", "Jane D., I'm against this."),
        ("Jane Doe. I live here.", "Jane D. I live here."),
        ("Jane Q. Doe: we object to the rezoning.", "Jane D.: we object to the rezoning."),
        ('"Jane Doe, I oppose this."', '"Jane D., I oppose this."'),
        ("Yes, Jane Doe, I'm against this.", "Yes, Jane D., I'm against this."),
        ("Um, okay. Jane Doe. I live here.", "Um, okay. Jane D. I live here."),
        ("LaShonda Núñez, I've lived here 30 years. Núñez is my name.", "LaShonda N., I've lived here 30 years. N. is my name."),
    ],
)
def test_a_full_name_opening_the_quote_is_cut_with_no_name_heard(quote, expected):
    assert pr.shorten_names(quote) == expected
    assert pr.private_quote(quote, "public", None) == expected
    assert pr.private_quote(quote, "official", None) == quote  # an official's own words keep the name
    assert pr.private_quote(quote, "staff", "-") == quote


@pytest.mark.parametrize(
    "quote",
    [
        "City Council, please vote no.",
        "Tuscaloosa County. That is our home.",
        "Good evening, I oppose this.",
        "Mr. Chairman, I oppose this.",
        "Madam Chair, members of the council.",
        "Thank you. I oppose this.",
        "Black Warrior River. It matters.",
        "Data Centers, they are loud.",
        "Public Works, please fix the road.",
        "Alabama Power, you have to answer.",
        "Right now, nobody is listening.",
        "Okay, Tuscaloosa County, listen.",
        "Yes, Mr. Chairman, I do.",
        "Jane, I mean it.",  # one word: a first name alone is allowed
        "I oppose this, Jane Doe.",  # not the opening: no introduction here
    ],
)
def test_capitalised_openings_that_are_not_people_are_left_alone(quote):
    assert pr.shorten_names(quote) == quote


def test_a_one_word_heard_name_is_a_first_name():
    assert pr.shorten_names("Hi, Jane Doe is my neighbour and Doe agrees.", "Jane") == (
        "Hi, Jane D. is my neighbour and D. agrees."
    )
    assert pr.shorten_names("Like I said, jane Q. Doe was there.", "Jane") == "Like I said, jane D. was there."
    # already cut by the opening rule: the heard first name is left whole later in the quote
    assert pr.shorten_names("Jane Doe. Jane has lived here.", "Jane") == "Jane D. Jane has lived here."
    # a place after the first name is not a surname
    assert pr.shorten_names("We live off Jane Street.", "Jane") == "We live off Jane Street."
    # heard after a title, the one word is a surname, as before
    assert pr.shorten_names("Mr. Etter spoke. Etter agreed.", "Mr. Etter") == "Mr. E. spoke. E. agreed."


# --- #3082: rarer opening shapes, heard-name normalisation, and title/stock-phrase false positives ---


@pytest.mark.parametrize(
    ("quote", "expected"),
    [
        ("Jane Doe I'm against this.", "Jane D. I'm against this."),
        ("Jane Doe", "Jane D."),
        ("Jane Doe - I oppose this.", "Jane D. - I oppose this."),
        ("Jane Doe — I oppose this.", "Jane D. — I oppose this."),
        ("Jane Doe; I oppose this.", "Jane D.; I oppose this."),
        ("Jane Mary Doe, I oppose this.", "Jane D., I oppose this."),
        ("Jane Doe Jr., I oppose this.", "Jane D. Jr., I oppose this."),
        ("Dr. Jane Doe, I oppose this.", "Dr. Jane D., I oppose this."),
        ("Again, Jane Doe, I oppose this.", "Again, Jane D., I oppose this."),
        ("Sure. Jane Doe, I oppose this.", "Sure. Jane D., I oppose this."),
        ("Yes, ma'am. Jane Doe, I oppose this.", "Yes, ma'am. Jane D., I oppose this."),
        ("... Jane Doe, I oppose this.", "... Jane D., I oppose this."),
        ("[inaudible] Jane Doe, I oppose this.", "[inaudible] Jane D., I oppose this."),
    ],
)
@pytest.mark.parametrize("role", ["public", "resident", "unknown", None])
def test_rarer_opening_shapes_are_cut_for_non_officials_3082(quote, expected, role):
    assert pr.private_quote(quote, role, None) == expected
    assert pr.private_quote(quote, "official", None) == quote
    assert pr.private_quote(quote, "staff", None) == quote


@pytest.mark.parametrize(
    ("quote", "heard", "expected"),
    [
        ("Jane Doe's family lives here.", "Jane", "Jane D.'s family lives here."),
        ("The speaker Jane Doe opposed this.", "jane", "The speaker Jane D. opposed this."),
        ("The speaker Jane Doe opposed this.", "Jane:", "The speaker Jane D. opposed this."),
        ("The speaker Jane Doe opposed this.", "Jane (resident)", "The speaker Jane D. opposed this."),
        ("The speaker Jane Doe opposed this.", "Jane D.", "The speaker Jane D. opposed this."),
        ("The speaker Jane Doe opposed this.", "Ms. Jane", "The speaker Jane D. opposed this."),
        ("We heard Jane Doe speak. Doe agreed.", "jane doe", "We heard Jane D. speak. D. agreed."),
        ("Thank you, Doe.", "doe", "Thank you, D."),
        ("Mr. O'Brien spoke. O'Brien agreed.", "Mr. O'Brien", "Mr. O. spoke. O. agreed."),
        ("We heard Mary-Anne Doe speak.", "Mary-Anne", "We heard Mary-Anne D. speak."),
    ],
)
@pytest.mark.parametrize("role", ["public", "resident", "unknown", None])
def test_heard_name_normalisation_and_possessive_3082(quote, heard, expected, role):
    # Control: without a heard name, none of these mid-sentence quotes would be cut.
    assert pr.private_quote(quote, "public", None) == quote
    assert pr.private_quote(quote, role, heard) == expected


@pytest.mark.parametrize(
    "quote",
    [
        "Councilman Jones, please vote no.",
        "Councilwoman Smith, please listen.",
        "Councilmember Davis, we disagree.",
        "Pastor Smith, thank you for coming.",
        "Sister Mary, thank you.",
        "Brother Thomas, thank you.",
        "Miss Jones, please wait.",
        "Excuse Me, I was speaking.",
        "Roll Tide, and Tide fans agree.",
        "Great Question, thank you.",
        "Real Estate, that is the issue.",
        "Fellow Citizens, stand up.",
        "Item Five: we oppose the rezoning.",
        "Section Four: read the ordinance.",
        "God Bless, thank you all.",
        "Los Angeles, they did this too.",
        "Mercedes Benz, they built a plant.",
    ],
)
def test_titles_and_stock_phrases_are_not_cut_3082(quote):
    assert pr.private_quote(quote, "public", None) == quote
