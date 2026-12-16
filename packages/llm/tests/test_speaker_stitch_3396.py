"""Meeting-wide speaker labels from text cues, never voice (#3396). No network, no audio."""

from __future__ import annotations

import json
from pathlib import Path

from llm.gemini import speaker_stitch as ss


def test_person_name_drops_titles():
    assert ss.person_name("Council President Jane Doe") == ss.PersonName("jane", "doe")
    assert ss.person_name("Mayor Smith") == ss.PersonName(None, "smith")
    assert ss.person_name("Mr. O'Brien") == ss.PersonName(None, "o'brien")
    assert ss.person_name("unknown") is None
    assert ss.person_name("") is None
    assert ss.person_name("Council President") is None


def test_the_same_president_in_two_slices_gets_one_label():
    # Northport 2024-09-23 shape (issue #3396): s1:S1 and s3:S3 are one person.
    turns = [
        (10, "s1:S1", "official", "Council President Jane Doe"),
        (40, "s1:S2", "public", "unknown"),
        (1900, "s2:S1", "official", "Councilman Bob Lee"),
        (3700, "s3:S3", "official", "President Doe"),
        (3720, "s3:S1", "public", "-"),
    ]
    m = ss.stitch(turns)
    assert m["s1:S1"] == m["s3:S3"] == "S1"
    # Unnamed residents stay separate people: never linked without a name.
    assert m["s1:S2"] != m["s3:S1"]
    assert len(set(m.values())) == 4
    assert m["s1:S2"] == "S2" and m["s2:S1"] == "S3"  # numbered by first appearance


def test_never_merges_two_labels_from_one_slice():
    m = ss.stitch([(0, "s1:S1", "official", "Smith"), (5, "s1:S2", "official", "Smith")])
    assert m["s1:S1"] != m["s1:S2"]


def test_ambiguous_match_stays_apart():
    # Two different Smiths earlier; a later bare "Smith" could be either, so it is nobody's.
    turns = [
        (0, "s1:S1", "official", "Ann Smith"),
        (5, "s1:S2", "official", "Carl Smith"),
        (1900, "s2:S4", "official", "Smith"),
    ]
    m = ss.stitch(turns)
    assert len(set(m.values())) == 3


def test_first_names_must_agree_when_both_are_heard():
    m = ss.stitch([(0, "s1:S1", "official", "Ann Smith"), (1900, "s2:S1", "official", "Carl Smith")])
    assert m["s1:S1"] != m["s2:S1"]


def test_official_and_resident_with_one_name_stay_apart():
    m = ss.stitch([(0, "s1:S1", "official", "Mayor Lee"), (1900, "s2:S2", "public", "Lee")])
    assert m["s1:S1"] != m["s2:S2"]


def test_staff_and_official_can_be_one_person():
    m = ss.stitch([(0, "s1:S1", "staff", "Clerk Rivera"), (1900, "s2:S2", "official", "Rivera")])
    assert m["s1:S1"] == m["s2:S2"]


def test_resident_with_a_full_name_in_two_slices_is_one_speaker_within_the_meeting():
    m = ss.stitch([(0, "s1:S3", "public", "Dana Kowalski"), (1900, "s2:S5", "public", "Dana Kowalski")])
    assert m["s1:S3"] == m["s2:S5"]


def test_first_l_or_a_bare_first_name_never_proves_a_resident():
    # Review of #3866: two residents can both be "Jane D.", and "thank you, Jane" names no surname.
    m = ss.stitch([(0, "s1:S3", "public", "Jane D."), (1900, "s2:S5", "public", "Jane D.")])
    assert m["s1:S3"] != m["s2:S5"]
    m = ss.stitch([(0, "s1:S3", "public", "Jane"), (1900, "s2:S5", "public", "Jane")])
    assert m["s1:S3"] != m["s2:S5"]


def test_accented_names_stay_whole():
    assert ss.person_name("José Núñez") == ss.PersonName("josé", "núñez")
    m = ss.stitch([(0, "s1:S1", "public", "José Núñez"), (1900, "s2:S1", "public", "José Báez")])
    assert m["s1:S1"] != m["s2:S1"]
    m = ss.stitch([(0, "s1:S1", "public", "José Núñez"), (1900, "s2:S1", "public", "JOSÉ NÚÑEZ")])
    assert m["s1:S1"] == m["s2:S1"]


def test_unicode_digits_are_not_turn_times():
    assert ss.stitch_lines(["\u0663 | s1:S1 | public | - | x", "5 | s1:S2 | public | - | y"]) == {"s1:S2": "S1"}


def test_turn_file_lines_and_sidecar(tmp_path: Path):
    turn_file = tmp_path / "transcribe-20261212_101500.txt"
    turn_file.write_text(
        "10 | s1:S1 | official | Jane Doe | Call to order.\n"
        "3700 | s3:S3 | official | Jane Doe | Next item.\n"
        "not a turn line\n",
        encoding="utf-8",
    )
    out = ss.write_speaker_map(turn_file)
    assert out.name == "transcribe-20261212_101500.speakers.json"
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data == {"version": 1, "labels": {"s1:S1": "S1", "s3:S3": "S1"}}
    # The turn file itself is untouched: readers of the 5-column format keep working.
    assert turn_file.read_text(encoding="utf-8").startswith("10 | s1:S1 |")


def test_cli_prints_and_writes(tmp_path: Path, capsys):
    turn_file = tmp_path / "transcribe-x.txt"
    turn_file.write_text("5 | s1:S1 | public | - | hi\n", encoding="utf-8")
    assert ss.main([str(turn_file)]) == 0
    assert json.loads(capsys.readouterr().out) == {"s1:S1": "S1"}
    assert ss.main([str(turn_file), "--write"]) == 0
    assert ss.sidecar_path(turn_file).is_file()
    assert ss.main([str(tmp_path / "missing.txt")]) == 2


def test_module_reads_no_audio():
    imports = [
        ln for ln in Path(ss.__file__).read_text(encoding="utf-8").splitlines() if ln.startswith(("import ", "from "))
    ]
    for lib in ("librosa", "pyannote", "torch", "speechbrain", "whisperx", "soundfile", "numpy"):
        assert not any(lib in ln for ln in imports)


def test_a_failed_speaker_map_never_stops_the_run(tmp_path: Path, monkeypatch):
    from llm.gemini import audio_extract as ae

    def boom(*_a, **_k):
        raise OSError("read-only")

    monkeypatch.setattr(ae, "write_speaker_map", boom)
    ae._safe_speaker_map(tmp_path / "transcribe-x.txt", ["5 | s1:S1 | public | - | hi"])  # warns, no raise
    ae._safe_speaker_map(tmp_path / "transcribe-y.txt", [])


# --- The earlier slices' speaker list in each slice's Pass 1 prompt (#3396, slice 2) ---


def test_earlier_speakers_lists_each_label_with_its_role_name_and_last_words():
    lines = [
        "10 | s1:S1 | official | Council President Jane Doe | We are called to order.",
        "40 | s1:S2 | public | - | I live on Main | Street and I oppose this.",
        "900 | s1:S1 | official | - | Thank you. Next item please, the zoning request on Elm.",
    ]
    rows = ss.earlier_speakers(lines, max_words=5)
    assert rows == [
        's1:S1 | official | Council President Jane Doe | last said: "Thank you. Next item please, ..."',
        's1:S2 | public | - | last said: "I live on Main / ..."',
    ]  # the "|" in the text can't break the columns; a later "-" never erases the name heard


def test_earlier_speakers_keeps_only_the_most_recent_speakers_in_first_appearance_order():
    lines = [f"{i * 10} | s1:S{i} | public | - | turn {i}" for i in range(1, 6)]
    lines.append("100 | s1:S1 | official | - | back again")
    rows = ss.earlier_speakers(lines, max_speakers=3)
    assert [r.split(" | ")[0] for r in rows] == ["s1:S1", "s1:S4", "s1:S5"]
    assert rows[0].startswith("s1:S1 | official |")  # the role last given


def test_earlier_speakers_is_empty_before_the_first_slice_and_skips_junk_lines():
    assert ss.earlier_speakers([]) == []
    assert ss.earlier_speakers(["NO_AUDIO", "header | x", "12 |  | official | - | no label"]) == []


def test_the_prompt_carries_earlier_speakers_only_when_there_are_some():
    from llm.gemini import audio_extract as ae

    plain = ae.transcribe_prompt("Northport", "AL", "2024-09-23", None, 1800)
    assert plain == ae.transcribe_prompt("Northport", "AL", "2024-09-23", None, 1800, earlier=[])
    assert "already heard" not in plain
    rows = ss.earlier_speakers(["10 | s1:S1 | official | Jane Doe | Order, please."])
    with_list = ae.transcribe_prompt("Northport", "AL", "2024-09-23", None, 1800, earlier=rows)
    assert with_list.startswith(plain)
    assert rows[0] in with_list
    assert "If you are not sure, treat it as a new speaker." in with_list
    assert ae.TRANSCRIBE_PROMPT_VERSION == "transcribe-v2"
