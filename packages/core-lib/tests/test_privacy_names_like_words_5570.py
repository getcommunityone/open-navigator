"""Names that look like ordinary words, and applicants after a case number (#5570). Every person here is made up."""

from __future__ import annotations

import pytest
from core_lib.privacy.names import (
    _NAMES_THAT_ARE_WORDS,
    _NOT_A_PERSON,
    default_redactor,
    official_keys,
)
from core_lib.privacy.ordinary_words import (
    SURNAMES_TOO,
    check_local,
    choose,
    count_words,
    is_ordinary,
    ordinary_words,
    render,
)

REDACT = default_redactor().redact


@pytest.mark.parametrize(
    ("text", "served"),
    [
        # A first name on our list that ends like an ordinary word.
        ("Kelly Quenby spoke against the item.", "Kelly Q. spoke against the item."),
        ("Emily Quenby, Jared Quenby and Fred Quenby asked.", "Emily Q., Jared Q. and Fred Q. asked."),
        ("Public comment from Ahmed Quenby", "Public comment from Ahmed Q."),
        ("my name is kelly quenby and i live here", "my name is Kelly Q. and i live here"),
        # A surname that does.
        ("Marlo Fleming spoke against the item.", "Marlo F. spoke against the item."),
        ("Marlo Reilly and Marlo Harkness asked.", "Marlo R. and Marlo H. asked."),
        ("my name is marlo fleming and i live here", "my name is Marlo F. and i live here"),
        ("Mr. Fleming and Ms. Reed asked.", "Mr. F. and Ms. R. asked."),
        ("Marlo Quenby-Reed spoke.", "Marlo Q. spoke."),
        ("Marlo Early asked about the fence.", "Marlo E. asked about the fence."),
        # A first name that is a word as well.
        ("Mark Quenby asked about parking.", "Mark Q. asked about parking."),
        ("Bill Quenby asked about parking.", "Bill Q. asked about parking."),
        ("Testimony - **Joy Quenby** (resident)", "Testimony - **Joy Q.** (resident)"),
        ("Resolution honoring Rose Quenby", "Resolution honoring Rose Q."),
        ("Director Bill Quenby presented the plan.", "Director Bill Quenby presented the plan."),  # in a public role
        ("Architect Grant Quenby presented the plan.", "Architect Grant Q. presented the plan."),
        ("Homeowner Bill Quenby asked.", "Homeowner Bill Q. asked."),
        ("Ed Quenby and Ally Quenby asked.", "Ed Q. and Ally Q. asked."),
        ("MARK QUENBY asked about parking.", "MARK Q. asked about parking."),
        ("Mark St. Quenby asked and Emily St. Quenby agreed.", "Mark Q. asked and Emily Q. agreed."),
        # A month that is a first name.
        ("April Quenby asked and June Quenby agreed.", "April Q. asked and June Q. agreed."),
        ("my name is april quenby and i live here", "my name is April Q. and i live here"),
        # A surname that ends a place's name.
        ("Marlo Hills, Emily Falls and Maria Plaza asked.", "Marlo H., Emily F. and Maria P. asked."),
        ("my name is John Springs", "my name is John S."),
        ("Testimony - **Mary Shores** (resident)", "Testimony - **Mary S.** (resident)"),
        ("Mr. Heights and Ms. Holly Hill asked.", "Mr. H. and Ms. Holly H. asked."),
        ("My name is Holly Hill and I live here.", "My name is Holly H. and I live here."),
        # Four words, in bold or in a list.
        ("**Maria Elena Rosa Quenby** (resident)", "**Maria Q.** (resident)"),
        ("- Maria Elena Rosa Quenby", "- Maria Q."),
        # Two or three first names, with or without a middle initial.
        ("Beverly Ann Q. Quenby spoke.", "Beverly Q. spoke."),
        ("Student Emily Ann Marie Quenby won.", "Student Emily Q. won."),
        # "Grant" as a verb, and a name inside a longer phrase.
        ("Motion to Grant Maria A. Quenby a variance", "Motion to Grant Maria Q. a variance"),
        ("Grant Maria Quenby Permit", "Grant Maria Q. Permit"),
        # A town's name that the text says is a person's.
        ("Testimony - **Holly Springs** (resident)", "Testimony - **Holly S.** (resident)"),
        ("Applicant Holly Hill asked.", "Applicant Holly H. asked."),
        # The speaker, not Martin Luther King.
        ("My name is Dr. King and I live here.", "My name is Dr. K. and I live here."),
    ],
)
def test_a_name_that_looks_like_a_word_is_shortened(text: str, served: str) -> None:
    assert REDACT(text) == served


@pytest.mark.parametrize(
    ("text", "served"),
    [
        ("ZBA 12-26, Urban Quenby: variance for a wall", "ZBA 12-26, Urban Q.: variance for a wall"),
        ("ZBA-12-26 Sterling Quenby Jr.: short-term rental", "ZBA-12-26 Sterling Q. Jr.: short-term rental"),
        ("BZA 12-26 Will Quenby special exception", "BZA 12-26 Will Q. special exception"),
        ("ZBA 12-26 Quenby daycare driveway variance", "ZBA 12-26 Q. daycare driveway variance"),
        ("BZA 12-26 Quenby setbacks approved separately", "BZA 12-26 Q. setbacks approved separately"),
        ("ZBA 12-26 Marlo nonconforming structure variance", "ZBA 12-26 M. nonconforming structure variance"),
        ("ZBA 12-26 Marlo and Emily Quenby: home office", "ZBA 12-26 Marlo and Emily Q.: home office"),
        ("ZBA 12-26, Michael Long: variance for a wall", "ZBA 12-26, Michael L.: variance for a wall"),
        ("ZBA Case No. 12-26, Urban Quenby: wall", "ZBA Case No. 12-26, Urban Q.: wall"),
        ("BZA 12-26 - Quenby driveway", "BZA 12-26 - Q. driveway"),
        ("ZBA 12-26, Michael J. Long: variance for a wall", "ZBA 12-26, Michael L.: variance for a wall"),
        ("ZBA 12-26, Holly Hill: variance for a wall", "ZBA 12-26, Holly H.: variance for a wall"),
        ("BZA 12-26A Urban Quenby", "BZA 12-26A Urban Q."),
        ("BZA-13-26 Doe fence", "BZA-13-26 D. fence"),
        ("ZBA 12-26 O'Quenby driveway", "ZBA 12-26 O. driveway"),
    ],
)
def test_the_applicant_after_a_case_number_is_shortened(text: str, served: str) -> None:
    assert REDACT(text) == served


@pytest.mark.parametrize(
    "text",
    [
        "ZBA 12-26 Fence variance at the corner lot",
        "ZBA 12-26 Short-term rental special exception",
        "ZBA 12-26 Quenby Homes LLC: sign variance",
        "BZA 12-26 Quenby tree service: business use approved",
        "Case 12-0164: Well-being Check Complaint",
        "ZBA 12-26 continued to January",
        "BZA 12-26 Special Exception", "BZA 12-26 Home Occupation", "BZA 12-26 Front Yard Reduction",
    ],
)
def test_a_company_or_a_matter_after_a_case_number_stays(text: str) -> None:
    assert REDACT(text) == text


@pytest.mark.parametrize(
    "text",
    [
        # Places whose first word is a first name.
        "Holly Springs approved the budget", "Beverly Hills adopted the plan", "Sandy Springs adopted the plan",
        "Ruby Hill residents asked", "Home occupation at Kelly Ridge",
        # A place's name before an ordinary word in capitals.
        "Austin Planning Commission met", "Austin Zoning Approved", "Charlotte Approved the budget",
        "Madison Housing Plan", "Jackson Parking Update", "Austin Monthly report",
        # Words that are first names too.
        "Grant Agreement Approved", "House Bill Tabled", "House Bill Quenby", "The Bill Passed", "Farm Bill Reauthorization",
        "Public Art Tacoma", "Art Deco post office", "Rose Garden at Main Street", "Hope Hammock Phase II",
        "Red Wing rail crossing", "the Ally Connect program", "Pierce St. paving", "Emily St. in the east", "at Pierce St. - Beach Water", "St. Paul Lutheran", "Sally Beauty store", "Fred Meyer store", "Holly Hill Mall reopens",
        "HOPE VI program funds", "City to Mark Juneteenth", "BILL HB 1234", "Grant Thornton presented the audit",
        "Faith Baptist food pantry", "Lake Ray Hubbard",
        # Months.
        "April Ramadan dinner",
        "In April Tacoma voted", "since June Tacoma has", "Council May Approve Budget", "The April Budget Hearing", "June Hearing Set",
        # Captions: a lone first name, then an ordinary word.
        "my name is kelly speaking tonight", "my name is mark and i am a planning student",
        # Martin Luther King.
        "Martin Luther King Jr. Day", "Dr. King's dream",
    ],
)
def test_what_only_looks_like_such_a_name_is_left_alone(text: str) -> None:
    assert REDACT(text) == text


def test_an_official_keeps_such_a_name_in_the_possessive_too() -> None:
    keys = official_keys(["Kelly Fleming", "Mark Quenby"])
    for text in ("Kelly Fleming moved to approve.", "Mark Quenby's motion passed."):
        assert REDACT(text, official_names=keys) == text


def test_an_official_is_known_by_the_short_name_and_a_short_title() -> None:
    keys = official_keys(["Edward Quenby", "William Fleming"])
    for text in ("Ed Quenby moved to approve.", "Bill Fleming seconded.", "Gov. Jared Fleming spoke", "Sen. Mark Doe spoke"):
        assert REDACT(text, official_names=keys) == text
    assert REDACT("Mark Quenby asked.", official_names=keys) == "Mark Q. asked."


@pytest.mark.parametrize("school", [False, True])
@pytest.mark.parametrize("first", ["Kelly", "Emily", "Jared", "Mark", "Rose", "Grant", "April", "Ed", "Maria"])
def test_the_surname_never_shows(first: str, school: bool) -> None:
    names = [
        f"{first} {{s}}", f"{first} Ann {{s}}", f"{first} Q. {{s}}", f"{first} Ann Q. {{s}}", f"{first} Ann Marie {{s}}", f"{first} {{s}} Jr.",
    ]
    places = [
        "{n} asked about parking.", "Student {n} won the contest.", "**{n}** (resident)", "my name is {n} and I live here",
        "Thank you, {n}.", "ZBA 12-26, {n}: variance", "ZBA 12-26 {n} fence variance", "Honoring {n}", "- {n}",
        "{n}, 12 Oak Street, objected", "The appeal of {n} was denied",
    ]
    for name in names:
        for surname in ("Quenby", "Fleming", "Hills"):
            for place in places:
                text = place.format(n=name.format(s=surname))
                if first.lower() in _NAMES_THAT_ARE_WORDS and surname == "Hills":
                    continue  # "Mark Hills": a word, then a word (#5574)
                assert surname not in (REDACT(text, school=school) or ""), text


def test_a_home_address_goes_when_the_surname_is_a_place_word() -> None:
    assert REDACT("Ed Church, 45 Elm Street") == "Ed Church, (address removed)"
    assert "45 Elm" not in (REDACT("Bill Plant at 45 Elm Street asked.") or "")


def test_a_school_board_masks_such_a_name_whole() -> None:
    assert REDACT("Emily Fleming asked.", school=True) == "[name] asked."
    assert REDACT("ZBA 12-26 Quenby driveway", school=True) == "ZBA 12-26 [name] driveway"
    for name in ("Emily Hills", "Marlo Falls", "Holly Hill", "Ed Quenby", "Maria Plaza"):
        assert REDACT(f"{name} won the spelling bee.", school=True) == "[name] won the spelling bee."


@pytest.mark.parametrize("first", sorted(_NAMES_THAT_ARE_WORDS))
def test_each_name_that_is_a_word_starts_a_name(first: str) -> None:
    assert REDACT(f"{first.title()} Quenby asked about parking.") == f"{first.title()} Q. asked about parking."


def test_an_alley_is_a_street_only_in_an_address() -> None:
    assert REDACT("Demolition of structure at 41 19th Alley") == "Demolition of structure at (address removed)"
    assert REDACT("(resident near 41 Quenby Alley)") == "(resident near (address removed))"
    for text in (
        "Ordinance vacating 20 feet of an alley between Oak and Elm", "Vacate a 16-foot wide public alley",
        "Vacation of 120 linear feet of unimproved alley", "ALY-12-26 vacating the east 10 feet of alley",
        "2026 Green Alley Program approved", "Ordinance 1234 Vacating Public Alley", "Vacate 10 ft Alley between Oak and Elm",
    ):
        assert REDACT(text) == text


def test_only_whole_town_names_are_kept_and_none_reads_as_a_full_name() -> None:
    assert all(len(pair.split()) == 2 for pair in _NOT_A_PERSON)
    assert not _NOT_A_PERSON & {"james hill", "john hills", "mary falls", "harris hill", "wesley hills"}


def test_the_stored_words_hold_words_and_not_names() -> None:
    words = ordinary_words()
    assert len(words) > 10_000
    assert {"planning", "approved", "monthly", "hearing"} <= words
    assert not words & {"kelly", "emily", "jared", "fred", "fleming", "reilly", "king", "johnson"}
    assert not words & SURNAMES_TOO
    assert not words & {"le", "li", "ho", "vo", "retarded", "gypsy"}
    assert is_ordinary("re-sanding") and is_ordinary("drive-thru") and not is_ordinary("quenby-reed")


def test_a_word_is_kept_when_it_is_a_word_more_often_than_a_surname() -> None:
    seen = count_words(["the planning staff", "planning for a king", "planning, see a.planning@example.gov", "a king", "a king"])
    assert seen["planning"] == 3  # once a text, and not inside an email address
    assert choose(seen, {"king": 40}) == ["planning"]
    assert "planning" in render(["planning"])


def test_a_slip_or_a_cut_word_is_not_a_word() -> None:
    assert choose({"emily": 40, "mark": 400, "ho": 40, "go": 90}, {"ho": 2, "go": 2}) == ["go", "mark"]
    assert "appr" not in count_words(["the plan was appr…", "the plan was appr...", "the plan " * 30 + "was appr"])
    assert count_words(["the plan was approved"])["approved"] == 1
    assert "quenbyfarm" not in count_words(["see quenbyfarm.example for more"])


@pytest.mark.parametrize("url", ["postgresql://u:p@db.example.com/x", "postgresql://u:p@ep-1.neon.example/x", "postgresql:///x"])
def test_the_list_is_built_only_from_a_database_on_this_machine(url: str) -> None:
    with pytest.raises(SystemExit):
        check_local(url)
    check_local("postgresql://u:p@localhost:5433/x")


@pytest.mark.parametrize(
    ("text", "want"),
    [
        ("Maria Sen asked about parking.", "Maria S. asked about parking."),
        ("Mr. Sen asked about parking.", "Mr. S. asked about parking."),
        ("I thank Maria Sen. John Quenby is next.", "I thank Maria S. John Q. is next."),
        ("The council heard Sen. Maria Quenby speak.", "The council heard Sen. Maria Quenby speak."),
        ("The council heard State Sen. Maria Quenby speak.", "The council heard State Sen. Maria Quenby speak."),
    ],
)
def test_sen_is_a_surname_too_and_a_title_only_before_a_name(text: str, want: str) -> None:
    assert REDACT(text) == want


def test_sen_alone_after_a_cue_is_a_surname_at_a_school_board() -> None:
    assert REDACT("my name is Sen, Ann Sen", school=True) == "my name is [name], [name]"
    assert REDACT("my name is Sen and I live here", school=True) == "my name is [name] and I live here"


@pytest.mark.parametrize("last", ["Fleming", "Harding", "Reilly", "Quenby"])
def test_people_named_one_after_another_are_each_shortened(last: str) -> None:
    initial = f"{last[0]}."
    assert REDACT(f"Speakers\nMaria {last}\nJohn Quenby\n") == f"Speakers\nMaria {initial}\nJohn Q.\n"
    assert REDACT(f"Speakers\nMaria Rose\nJohn Quenby\nAnn {last}\n") == f"Speakers\nMaria R.\nJohn Q.\nAnn {initial}\n"
    assert REDACT(f"Thanks Maria {last} John Q. Quenby is next") == f"Thanks Maria {initial} John Q. is next"
    assert REDACT(f"Thanks Maria {last} John Quenby Ann Delgado spoke") == f"Thanks Maria {initial} John Q. Ann D. spoke"
    assert REDACT(f"Speakers:\nMaria {last}\nJohn Q. Quenby\nwere heard", school=True) == (
        "Speakers:\n[name]\n[name]\nwere heard"
    )


def test_a_surname_that_is_a_word_is_read_after_a_middle_initial_on_its_own_line() -> None:
    assert REDACT("Speakers\nMaria Fleming\nJane A. Hills\n") == "Speakers\nMaria F.\nJane H.\n"


def test_a_name_broken_over_two_lines_is_still_one_name() -> None:
    assert REDACT("The council thanked Maria\nQuenby for her work.") == "The council thanked Maria Q. for her work."
    assert "Delgado" not in (REDACT("The council thanked Maria Elena\nDelgado for her work.") or "")


@pytest.mark.parametrize("lead", ["Petitioner", "Grant", "Appellant"])
def test_a_name_inside_a_kept_phrase_after_a_case_number_is_found(lead: str) -> None:
    assert REDACT(f"ZBA 12-26 {lead} Maria Quenby Fence Variance") == f"ZBA 12-26 {lead} Maria Q. Fence Variance"


@pytest.mark.parametrize(
    ("short", "full"),
    [("billy", "william"), ("bill", "william"), ("ted", "theodore"), ("sally", "sarah"), ("wally", "walter"), ("ed", "edward")],
)
def test_an_official_said_for_short_is_kept(short: str, full: str) -> None:
    text = f"Motion by {short.title()} Quenby to approve."
    assert default_redactor().redact(text, official_names={f"{full} quenby"}) == text


def test_a_full_stop_ends_the_thought() -> None:
    assert REDACT("Paving on Elm St. Mark Quenby objected.") == "Paving on Elm St. Mark Q. objected."
    text = "The plan reaches every resident. Holly Springs approved the budget."
    assert REDACT(text) == text


@pytest.mark.parametrize("school", [False, True])
def test_the_end_of_a_name_never_stays_in_the_next_caption(school: bool) -> None:
    cues = ["next speaker is John", "Quenby of Elm Street", "thank you"]
    out = default_redactor().redact_segments(cues, school=school)
    assert "Quenby" not in " ".join(out)
    assert out[1:] == ["of Elm Street", "thank you"]
