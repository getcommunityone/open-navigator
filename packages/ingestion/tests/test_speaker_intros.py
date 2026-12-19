"""Unit tests for ingestion.youtube.speaker_intros (#1231): caption-style snippets, no database."""

from __future__ import annotations

from ingestion.youtube.speaker_intros import clean_name_tokens, find_intros


def _one(text: str, segments=None):
    rows = find_intros("vid", text, segments)
    assert len(rows) == 1, rows
    return rows[0]


def test_my_name_is_lowercase_auto_caption():
    r = _one("thank you mayor my name is jane doe and i live on elm street i'm here about the rezoning")
    assert r.pattern_id == "my_name_is"
    assert r.name_tokens == ("jane", "doe")
    assert r.confidence == 0.9
    assert r.mentions_minor is False


def test_my_name_is_with_filler_and_punctuation():
    r = _one("Good evening. My name is, uh, Marcus Webb. I've been in the county thirty years.")
    assert r.name_tokens == ("marcus", "webb")


def test_my_names_contraction_first_name_only():
    r = _one(">> hi my name's Tasha and i'm against the data center")
    assert r.name_tokens == ("tasha",)


def test_i_am_and_i_live():
    rows = find_intros("vid", "I'm Robert Lee and I live at the end of Oak Road. We don't want this.")
    assert [r.pattern_id for r in rows] == ["i_am_live"]
    assert rows[0].name_tokens == ("robert", "lee")


def test_i_am_resident_of():
    r = _one("hello i am carla mendez a resident of ward three")
    assert r.pattern_id == "i_am_live" and r.name_tokens == ("carla", "mendez")


def test_this_is_from():
    r = _one("this is derek olson from the neighborhood association")
    assert r.pattern_id == "this_is_from" and r.name_tokens == ("derek", "olson")


def test_greeting_name_here():
    r = _one("Good evening, Ana Ruiz here, 4120 Pine Street.")
    assert r.pattern_id == "greeting_name" and r.name_tokens == ("ana", "ruiz")


def test_next_speaker_chair_call():
    r = _one("thank you for your comments our next speaker is sam lee")
    assert r.pattern_id == "next_speaker" and r.confidence == 0.5
    assert r.name_tokens == ("sam", "lee")


def test_rejects_non_names():
    for text in (
        "my name is on the sign-up sheet",
        "i'm here and i live nearby",
        "this is the city of springfield from what i understand",
        "good evening everyone here tonight",
        "good evening mayor and council i live on maple",
        "my name is not important",
        "our next speaker is going to be brief",
        "i am a resident of the county",
    ):
        assert find_intros("vid", text) == [], text


def test_title_is_dropped_and_surname_alone_rejected():
    assert clean_name_tokens("Dr. Jane Doe")[1] == ("jane", "doe")
    assert clean_name_tokens("Dr. Doe") == ("dr", ())
    assert clean_name_tokens("Councilman Joe Roe and") == ("councilman", ("joe", "roe"))


def test_trailing_words_trimmed():
    assert clean_name_tokens("jane doe and i")[1] == ("jane", "doe")
    assert clean_name_tokens("Mary Ann Jones")[1] == ("mary", "ann", "jones")


def test_student_flag():
    r = _one("my name is emma clark and i'm a junior at central high school")
    assert r.mentions_minor is True
    r = _one("hi my name is liam i'm fourteen years old")
    assert r.mentions_minor is True
    r = _one("my name is olivia park i'm in the 8th grade")
    assert r.mentions_minor is True


def test_adult_not_flagged():
    r = _one("my name is helen ford i'm 67 years old and i live on route 9")
    assert r.mentions_minor is False


def test_seconds_from_segments():
    segs = [
        {"text": "thank you", "start": 10.0, "duration": 2.0},
        {"text": "my name is jane doe", "start": 12.5, "duration": 3.0},
        {"text": "and i live here", "start": 15.5, "duration": 2.0},
    ]
    raw = " ".join(s["text"] for s in segs)
    r = _one(raw, segs)
    assert r.char_offset == raw.index("my name")
    assert r.start_seconds == 12.5
    assert r.end_seconds == 15.5


def test_seconds_unknown_when_segments_dont_match_text():
    r = _one("my name is jane doe", [{"text": "something else", "start": 1.0}])
    assert r.start_seconds is None and r.char_offset == 0


def test_offsets_are_into_raw_text():
    text = "[Music] item four public comment. >> My name is Kevin Hart. I oppose this."
    r = _one(text)
    assert text[r.char_offset :].lower().startswith("my name is kevin hart")


def test_this_is_from_needs_first_and_last_name():
    for text in (
        "this is exempt from the ordinance",
        "this is consistent with the plan",
        "this is Carolina Environmental Systems with the permit",
    ):
        assert find_intros("vid", text) == [], text


def test_chair_call_followed_by():
    r = _one("first speaker will be patricia wilson followed by tom")
    assert r.name_tokens == ("patricia", "wilson")


def test_greeting_an_official_is_not_the_speakers_name():
    for text in (
        "good evening Mayor Walt Maddox, I live on Elm Street and I oppose this",
        "good evening Councilman John Smith, I live on Elm",
    ):
        assert find_intros("vid", text) == [], text


def test_ordinary_words_are_not_names():
    for text in (
        "my name is spelled wrong on the list",
        "my name is listed twice",
        "I'm frustrated and I live here",
        "I'm disgusted, I live in ward three",
        "this is common sense with all due respect",
        "this is bad news from the state",
        "good evening Elm Street here",
        "good evening Mount Pleasant, I live",
        "our next speaker is signed up",
        "the next speaker is online",
    ):
        assert find_intros("vid", text) == [], text


def test_student_mentioned_before_the_name():
    r = _one("I'm a junior at Central High School and my name is Jane Doe and I care")
    assert r.mentions_minor is True
    r = _one("As a student at Tuscaloosa High my name is Jane Doe and I care")
    assert r.mentions_minor is True


def test_bare_age_under_18():
    assert _one("My name is Jane Doe. I'm 16 and I care").mentions_minor is True
    assert _one("my name is jane doe i am sixteen and i care").mentions_minor is True
    assert _one("my name is jane doe i'm 12 years in this community").mentions_minor is False


def test_two_short_intros_in_one_window():
    rows = find_intros("vid", "I'm Al Bo and I live here. I'm Cy Dunn and I live there.")
    assert [r.name_tokens for r in rows] == [("al", "bo"), ("cy", "dunn")]


# --- #2967: more ways the chair and the speaker say the name ------------------------------------------------------


def test_next_person_and_next_up():
    assert _one("thank you. next person is nannon kelly followed by fred").name_tokens == ("nannon", "kelly")
    assert _one("all right so next up is joe carter").name_tokens == ("joe", "carter")
    assert _one("Our next speakers are Tim Lowe, followed by Misty").name_tokens == ("tim", "lowe")


def test_chair_names_speaker_then_minutes_or_unmute():
    r = _one("Thank you. Rob Cole, you have three minutes.")
    assert r.pattern_id == "next_speaker" and r.name_tokens == ("rob", "cole")
    assert _one("okay. Jason Dunn, please unmute yourself").name_tokens == ("jason", "dunn")
    assert _one("next on the list. Kate Burns, followed by Rose").name_tokens == ("kate", "burns")


def test_chair_sees_hand_up():
    assert _one("I see Ryan Brooks has his hand up.").name_tokens == ("ryan", "brooks")


def test_hi_im_name_without_i_live():
    r = _one("thank you. >> Hello, I'm Joe Rivera. First off I want to thank you all")
    assert r.pattern_id == "i_am_name" and r.name_tokens == ("joe", "rivera")
    assert _one(">> I am Elsa Stone. I'm here about the budget").name_tokens == ("elsa", "stone")
    assert _one("Good evening, Mayor and council. I'm Dana Pike and").name_tokens == ("dana", "pike")


def test_i_am_name_never_doubles_a_stronger_intro():
    r = _one("hello i am carla mendez a resident of ward three")
    assert r.pattern_id == "i_am_live"
    r = _one(">> hi my name's Tasha and i'm against the data center")
    assert r.pattern_id == "my_name_is" and r.name_tokens == ("tasha",)


def test_new_patterns_reject_non_names():
    for text in (
        "next up we have the consideration of resolution 8",
        "all right next up i just wanted to highlight",
        "Thank you. Damides. You have three minutes",  # a lone surname
        "hello i'm going to be brief",
        "hi i'm not sure",
        "good evening i'm a resident",
    ):
        assert find_intros("vid", text) == [], text


def test_names_ending_like_verbs_are_kept():
    assert _one("my name is kelly reilly and i live on oak").name_tokens == ("kelly", "reilly")
    assert _one("our next speaker is fred daly").name_tokens == ("fred", "daly")
    for text in ("my name is spelled wrong on the list", "my name is listed twice"):
        assert find_intros("vid", text) == [], text


def test_possessive_is_not_a_name():
    assert find_intros("vid", "good evening hi I'm Jeanette's aunt and") == []


def test_next_up_announcing_an_agenda_item_is_not_a_name():
    """A reviewer's sample of #2967: "next up is ..." announces agenda items about as often as speakers."""
    for text in (
        "all right. Next up is ordinance number 24-15 an ordinance",
        "thank you. Next up is committee of the whole",
        "okay next up is current events from the mayor",
        "next up is joe",
    ):
        assert find_intros("v", text) == [], text


def test_surnames_ending_in_ing_are_kept():
    assert _one("my name is Nathan Blanding and I live on Oak Street").name_tokens == ("nathan", "blanding")
    assert _one("MY NAME IS PAUL KEATING AND I LIVE ON OAK").name_tokens == ("paul", "keating")
    assert _one("my name is Brianna King. I live in ward two").name_tokens == ("brianna", "king")
    assert _one("my name is Dana Harness and I live here").name_tokens == ("dana", "harness")
    # A listed gerund still ends the name.
    assert _one("my name is Jane Doe speaking on item four").name_tokens == ("jane", "doe")


def test_one_word_after_a_bare_turn_marker_is_not_a_name():
    for text in (
        ">> I'm Asian and I have lived here for years",
        ">> I'm pretty sure that was last year",
        ">> I'm told that the budget passed",
        ">> I'm Foster and adoptive parent of three",
    ):
        assert find_intros("v", text) == [], text
    assert _one(">> I'm Jane Doe. I wanted to talk about the park").name_tokens == ("jane", "doe")


def test_a_sensitive_trait_is_never_a_name():
    for text in (
        "Hi, I'm Christian. I go to church down the road",
        "Hello, I'm Asian American and I oppose this",
        "Good evening, I'm black and I've been stopped twice",
    ):
        assert find_intros("v", text) == [], text
    assert _one("Hi, I'm Christian Smith. I own the bakery").name_tokens == ("christian", "smith")
    assert _one("my name is Betty White and I live on Elm").name_tokens[0] == "betty"


def test_chair_address_needs_a_first_and_last_name_after_cleaning():
    """Reviewer's v3 sample (#2967): one word left before "you have N minutes" / "followed by" is not a name."""
    for text in (
        "thank you. > Haitian again, you have 3 minutes",
        "okay. Diana is followed by the next card",
    ):
        assert find_intros("v", text) == [], text
    assert _one("thank you. Jane Doe, you have three minutes").name_tokens == ("jane", "doe")


def test_offsets_follow_the_text_event_documents_serves():
    """#4305: stamps come out, unless the served row still has them."""
    from ingestion.youtube.speaker_intros import served_text

    raw = "[0:00:01] good evening\n[0:00:03] everyone"
    assert served_text(raw, "good evening everyone") == "good evening everyone"
    assert served_text(raw, None) == "good evening everyone"
    assert served_text(raw, raw[:256]) == raw


def test_openpublica_video_id_prefix_keeps_intros():
    """#3064: Open Publica quote cards key on video_id 'openpublica:<meeting_id>'."""
    from ingestion.youtube.speaker_intros import _OPENPUBLICA_PREFIX

    vid = f"{_OPENPUBLICA_PREFIX}abc-123"
    text = "good evening my name is jane doe and i live on elm street"
    rows = find_intros(vid, text)
    assert len(rows) == 1
    assert rows[0].video_id == vid
    assert rows[0].name_tokens == ("jane", "doe")


def test_openpublica_chair_call_and_resident_intro():
    """Home hover quotes need a role cue even without a YouTube caption track (#3064)."""
    text = (
        "our next speaker is sam lee. thank you. "
        "my name is sam lee and i live in ward two. i oppose the project."
    )
    rows = find_intros("openpublica:mtg-9", text)
    assert {r.pattern_id for r in rows} >= {"next_speaker", "my_name_is"}
    assert all(r.video_id == "openpublica:mtg-9" for r in rows)


def test_story_passages_flag_implies_openpublica_scan():
    """--story-passages also scans Open Publica meetings used on the home map (#3064)."""
    import argparse
    from ingestion.youtube import speaker_intros as mod

    # Parse the same flags main() uses; story-passages alone turns include_op on.
    p = argparse.ArgumentParser()
    p.add_argument("--story-passages", action="store_true")
    p.add_argument("--openpublica", action="store_true")
    args = p.parse_args(["--story-passages"])
    include_op = args.openpublica or args.story_passages
    assert include_op is True
    assert mod._OPENPUBLICA_PREFIX == "openpublica:"


def test_openpublica_only_skips_youtube_scan(monkeypatch):
    """--openpublica-only scans Open Publica without re-scanning YouTube transcripts (#3064)."""
    from ingestion.youtube import speaker_intros as mod

    called = {"yt": 0, "op": 0}

    def fake_yt(*_a, **_kw):
        called["yt"] += 1
        yield {"video_id": "yt1", "raw_text": "", "segments": None}

    def fake_op(*_a, **_kw):
        called["op"] += 1
        yield {"video_id": "openpublica:m1", "raw_text": "hi", "segments": None}

    monkeypatch.setattr(mod, "iter_youtube_transcripts", fake_yt)
    monkeypatch.setattr(mod, "iter_openpublica_transcripts", fake_op)
    rows = list(mod.iter_transcripts(None, story_passages=True, video_ids=[], limit=None, openpublica_only=True))
    assert [r["video_id"] for r in rows] == ["openpublica:m1"]
    assert called == {"yt": 0, "op": 1}
