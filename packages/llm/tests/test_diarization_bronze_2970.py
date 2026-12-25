from llm.gpu import diarization_bronze as d


def test_turns_sorted_numbered_and_filtered():
    res = {"segments": [
        {"start": 5, "end": 9, "speaker": "SPEAKER_01", "text": "dropped"},
        {"start": 0, "end": 4, "speaker": "SPEAKER_00"},
        {"start": 10, "end": 11},                      # no speaker
        {"start": 12, "end": 11, "speaker": "SPEAKER_00"},  # backwards
    ]}
    rows = d.turns_from_result(res, "youtube", "abc", run_id="r1")
    assert rows == [("youtube", "abc", 0, 0.0, 4.0, "SPEAKER_00", None, None, "r1"),
                    ("youtube", "abc", 1, 5.0, 9.0, "SPEAKER_01", None, None, "r1")]


def test_empty_result():
    assert d.turns_from_result({}, "s", "i") == []


def test_upsert_sql_keys_on_pk():
    assert "ON CONFLICT (source, source_id, turn_index)" in d.upsert_sql()
    assert d.upsert_sql().count("%s") == len(d.COLUMNS)
