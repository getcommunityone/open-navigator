"""#446: ``python -m llm.eval.score_golden`` on synthetic golden meetings and analyses (built in tmp_path)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from llm.eval import score_golden as sg

TRANSCRIPT = (
    "Chair: Item four, the rezoning on Oak Street. Resident: I live on Oak Street and I am against this rezoning, "
    "the traffic is already bad. Clerk: the contract is two hundred fifty eight thousand dollars."
)


def _analysis(**over) -> dict:
    base = {
        "meeting": {"meeting_id": "m1"},
        "people": [
            {"person_id": "P1", "full_name": "Jane Smith"},
            {"person_id": "P2", "full_name": "Ann Lee"},
        ],
        "public_participation": [
            {
                "speaker_id": "P2",
                "stance": "Against",
                "stance_evidence": "I am against this rezoning",
            },
        ],
        "financial_items": [
            {"financial_item_id": "FIN001", "amount": 258559.25},
            {"amount": None},
        ],
        "uncontested_items": [{"item_id": "U001", "headline": "Minutes approved"}],
        "decisions": [
            {
                "decision_id": "D001",
                "headline": "Council approves Oak Street rezoning",
                "decision_statement": "Rezone 12 Oak Street.",
                "job_claims_note": {"quote": "the traffic is so bad"},  # not verbatim
            }
        ],
    }
    base.update(over)
    return base


@pytest.fixture()
def dirs(tmp_path: Path) -> tuple[Path, Path]:
    golden = tmp_path / "golden"
    run = tmp_path / "run"
    golden.mkdir()
    run.mkdir()
    (golden / "m1.json").write_text(
        json.dumps(
            {
                "meeting_id": "m1",
                "decisions": [
                    {"key": "oak-rezoning", "match": ["Oak Street", "rezoning"]},
                    {"key": "budget", "match": ["budget"]},
                ],
                "amounts": [258559.25, 1000.0],
                "speakers": ["Jane S.", "Bob Jones"],
            }
        ),
        encoding="utf-8",
    )
    (golden / "m1.transcript.txt").write_text(TRANSCRIPT, encoding="utf-8")
    (golden / "m2.json").write_text(
        json.dumps(
            {
                "meeting_id": "m2",
                "decisions": [{"match": ["library"]}],
                "quotes": ["we need the library"],
            }
        ),
        encoding="utf-8",
    )
    (run / "m1.json").write_text(json.dumps(_analysis()), encoding="utf-8")
    (run / "m1.meta.json").write_text(
        json.dumps(
            {"prompt_name": "policy_analysis_part_1", "prompt_sha256": "ab" * 32}
        ),
        encoding="utf-8",
    )
    (run / "extra.json").write_text(json.dumps(_analysis()), encoding="utf-8")
    return golden, run


def test_normalize_ignores_case_punctuation_and_spacing() -> None:
    assert sg.normalize("  I'm   AGAINST, this!") == "i m against this"


def test_scores_one_meeting(dirs) -> None:
    golden, run = dirs
    meetings = sg.load_golden(golden)
    score = sg.score_meeting(
        meetings["m1"], json.loads((run / "m1.json").read_text()), {"prompt_name": "p"}
    )
    assert score.schema_ok
    assert (score.decisions_found, score.decisions_checked) == (1, 2)
    assert (score.quotes_verbatim, score.quotes_given) == (
        1,
        2,
    )  # the paraphrase doesn't count
    assert (score.amounts_found, score.amounts_checked) == (1, 2)
    assert (score.speakers_found, score.speakers_checked) == (
        1,
        2,
    )  # "Jane S." matches "Jane Smith"
    assert score.prompt_version == "p@unrecorded"


def test_scores_a_run_with_a_missing_analysis(dirs) -> None:
    golden, run = dirs
    result = sg.score_run(run, sg.load_golden(golden))
    assert result.meetings_scored == 2
    assert result.missing_analyses == ["m2"]
    assert result.not_in_golden == ["extra"]
    assert result.decision_recall == pytest.approx(1 / 3, abs=1e-4)
    assert result.quote_verbatim_rate == 0.5
    assert result.amount_accuracy == 0.5
    assert result.speaker_recall == 0.5
    assert result.schema_conformity == 0.5  # m2 has no analysis
    assert result.prompt_versions == ["policy_analysis_part_1@abababababab"]


def test_decision_match_needs_every_word_as_a_whole_word() -> None:
    a = _analysis()
    assert sg.decision_found({"match": ["oak street"]}, a)
    assert not sg.decision_found({"match": ["oak", "budget"]}, a)
    assert not sg.decision_found({"match": ["rezon"]}, a)  # whole words only
    assert not sg.decision_found({"match": []}, a)


def test_without_a_transcript_quotes_are_checked_against_the_checked_list(
    tmp_path: Path,
) -> None:
    meeting = sg.GoldenMeeting(
        meeting_id="m", quotes=["We need the library open on Sundays."]
    )
    analysis = _analysis(
        public_participation=[{"stance_evidence": "we need the library open"}]
    )
    analysis["decisions"] = []
    score = sg.score_meeting(meeting, analysis)
    assert (score.quotes_verbatim, score.quotes_given) == (1, 1)


def test_schema_conformity_flags_wrong_types() -> None:
    assert sg.schema_ok(_analysis())
    assert not sg.schema_ok(_analysis(decisions={"D001": {}}))
    assert not sg.schema_ok({"meeting": {}})
    assert not sg.schema_ok("unparseable")


def test_unparseable_analysis_scores_zero(dirs) -> None:
    golden, run = dirs
    (run / "m1.json").write_text("{not json", encoding="utf-8")
    result = sg.score_run(run, sg.load_golden(golden))
    m1 = next(s for s in result.meetings if s.meeting_id == "m1")
    assert m1.has_analysis and not m1.schema_ok
    assert m1.decisions_found == 0


def test_cli_prints_the_scores_and_the_prompt_version(dirs, capsys) -> None:
    golden, run = dirs
    assert sg.main(["--analyses", str(run), "--golden", str(golden)]) == 0
    out = capsys.readouterr().out
    assert "Decision recall:          33.3%" in out
    assert "policy_analysis_part_1@abababababab" in out
    assert "No analysis for: m2" in out
    assert sg.main(["--analyses", str(run), "--golden", str(golden), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["amount_accuracy"] == 0.5


def test_cli_refuses_an_empty_golden_set(tmp_path: Path) -> None:
    empty = tmp_path / "g"
    empty.mkdir()
    assert sg.main(["--analyses", str(tmp_path), "--golden", str(empty)]) == 2


def test_the_shipped_golden_folder_holds_only_real_meetings() -> None:
    # No synthetic example is shipped as a golden meeting; each file must name its checker and source.
    for path in sg.GOLDEN_DIR.glob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        assert (
            data.get("checked_by") and data.get("checked_on") and data.get("source_url")
        ), path.name
