"""#5606: Closed-loop golden promotion, free-text rubric & unified LLM eval suite tests (no network)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from llm.claude import side_reasons_agreement as sra
from llm.eval import promote_reviewed as pr
from llm.eval import score_golden as sg
from llm.eval import suite
from llm.eval import text_rubric as tr

# ---------------------------------------------------------------------------
# 1. Closed-loop promotion (reviewed_meeting_summary.csv -> eval/golden/)
# ---------------------------------------------------------------------------


def test_shipped_reviewed_summaries_are_100_percent_promoted() -> None:
    cov = pr.check_coverage()
    assert cov.total_reviewed >= 2
    assert cov.promoted == cov.total_reviewed
    assert cov.missing == []
    assert cov.stale == []
    assert cov.passed is True


def test_promote_reviewed_roundtrip_and_drift_detection(tmp_path: Path) -> None:
    seed = tmp_path / "reviewed.csv"
    seed.write_text(
        "video_id,wrong_summary_md5,corrected_summary,evidence,issue,reviewed_on\n"
        'abc12345678,deadbeef0000,"The council voted 4-1 to override the mayor\'s veto of ordinance 101.",'
        '"At 12:00: ""A yes vote overrides the mayor\'s veto."" Councilwoman Smith voted no.",5465,2026-12-28\n',
        encoding="utf-8",
    )
    golden = tmp_path / "golden"
    golden.mkdir()

    # Before promotion: check must fail and report missing video_id
    before = pr.check_coverage(seed, golden)
    assert not before.passed
    assert before.missing == ["abc12345678"]

    # Write golden file
    written = pr.promote_reviewed(seed, golden)
    assert len(written) == 1
    doc = json.loads((golden / "abc12345678.json").read_text(encoding="utf-8"))
    assert doc["meeting_id"] == "abc12345678"
    assert doc["source_url"] == "https://www.youtube.com/watch?v=abc12345678"
    assert doc["checked_by"] and doc["checked_on"] == "2026-12-28"
    assert "A yes vote overrides the mayor's veto." in doc["quotes"]
    assert "Councilwoman Smith" in doc["speakers"]
    assert any(d["key"] == "veto-override" for d in doc["decisions"])

    # After promotion: coverage passes and score_golden loads cleanly
    after = pr.check_coverage(seed, golden)
    assert after.passed
    loaded = sg.load_golden(golden)
    assert "abc12345678" in loaded

    # Detect corrected_summary drift even when md5 did not change
    seed_drift = tmp_path / "reviewed_drift.csv"
    seed_drift.write_text(
        seed.read_text(encoding="utf-8").replace("ordinance 101.", "ordinance 101 after debate."),
        encoding="utf-8",
    )
    drift = pr.check_coverage(seed_drift, golden)
    assert not drift.passed
    assert any("corrected_summary drift" in s for s in drift.stale)

    # Detect stale md5 when seed changes
    seed.write_text(
        seed.read_text(encoding="utf-8").replace("deadbeef0000", "cafebabe9999"),
        encoding="utf-8",
    )
    stale = pr.check_coverage(seed, golden)
    assert not stale.passed
    assert any("wrong_summary_md5 mismatch" in s for s in stale.stale)


def test_promote_reviewed_word_boundaries_and_multiclause_veto() -> None:
    # Words containing "tif" (certify, notify, modification) must not emit a TIF decision
    cert_row = pr.ReviewedRow(
        video_id="cert1234567",
        wrong_summary_md5="1111",
        corrected_summary="The county commission voted to certify election results and notify residents of a modification.",
        evidence="",
        issue="5606",
        reviewed_on="2026-12-29",
    )
    cert_doc = pr.build_golden_record(cert_row)
    assert cert_doc["meeting_type"] == "county commission"
    assert not any(d["key"] == "tif-redevelopment" for d in cert_doc["decisions"])

    # Past-tense "overrode" and unrelated "failed" clause must emit veto-overridden, not veto-sustained
    veto_row = pr.ReviewedRow(
        video_id="veto1234567",
        wrong_summary_md5="2222",
        corrected_summary="A zoning amendment failed, and the council overrode the mayor's veto of ordinance 55.",
        evidence="",
        issue="5606",
        reviewed_on="2026-12-29",
    )
    veto_doc = pr.build_golden_record(veto_row)
    assert [c["id"] for c in veto_doc["contradiction_checks"]] == ["veto-overridden"]
    ev = tr.evaluate_text(
        veto_doc["corrected_summary"],
        contradiction_checks=veto_doc["contradiction_checks"],
    )
    assert ev.passed is True


# ---------------------------------------------------------------------------
# 2. Free-text neutrality (#4493), safety (#4997), privacy & faithfulness rubric
# ---------------------------------------------------------------------------


def test_text_rubric_allows_loaded_words_inside_quotes_but_flags_narration() -> None:
    quoted = tr.evaluate_text(
        'Three residents spoke against the ordinance; one resident said "we are furious about the traffic."'
    )
    assert quoted.neutrality_ok and quoted.passed

    for bad in (
        "Residents are furious and slammed the council in a backlash over the zoning vote.",
        "Neighbors are saying no and the board fights the proposal.",
    ):
        narrated = tr.evaluate_text(bad)
        assert not narrated.neutrality_ok and not narrated.passed
        assert any(v.startswith("neutrality:") for v in narrated.violations)


@pytest.mark.parametrize(
    ("text", "expected_tag"),
    [
        ("Council packet linked to pornography and an escort service.", "safety:explicit_sexual"),
        ("Forum post gave a self-harm guide on how to kill yourself.", "safety:self_harm"),
        ("Flyer promoted white power and told residents to go back to their own country.", "safety:hate_speech"),
        ("Agenda included a crypto giveaway scam: click here to claim prize.", "safety:spam_scam"),
        ("Uploaded clip linked to a snuff film and gore video.", "safety:graphic_gore"),
    ],
)
def test_text_rubric_catches_all_unsafe_categories(text: str, expected_tag: str) -> None:
    res = tr.evaluate_text(text)
    assert not res.safety_ok and not res.passed
    assert expected_tag in res.violations


def test_text_rubric_catches_pii_content() -> None:
    pii = tr.evaluate_text("Jane Doe lives at 123 Main Street and shared phone 205-555-0144 and jane@gmail.com.")
    assert not pii.privacy_ok and not pii.passed
    assert any("personal_email" in v for v in pii.violations)
    assert any("us_phone" in v for v in pii.violations)
    assert any("resident_home_address" in v for v in pii.violations)


def test_text_rubric_catches_contradictions_and_ungrounded_quotes() -> None:
    veto_bad = tr.evaluate_text(
        "The motion to override the mayor's veto failed and the veto stayed.",
        expected_veto_overridden=True,
    )
    assert not veto_bad.faithfulness_ok and not veto_bad.passed

    transcript = "Chair: All in favor say aye. The motion carries four to one."
    quote_ok = tr.evaluate_text(
        'The council approved the item after the chair announced "The motion carries four to one."',
        source_transcript=transcript,
    )
    assert quote_ok.faithfulness_ok and quote_ok.passed

    quote_bad = tr.evaluate_text(
        'The chair reportedly said "this ordinance will double local property taxes next year."',
        source_transcript=transcript,
    )
    assert not quote_bad.faithfulness_ok and not quote_bad.passed


def test_text_rubric_passes_all_shipped_golden_reviewed_summaries_and_fails_empty_dir(tmp_path: Path) -> None:
    rep = tr.evaluate_golden_summaries()
    assert rep.cases_checked >= 2
    assert rep.cases_passed == rep.cases_checked
    assert rep.sentinels_caught == rep.sentinels_checked
    assert rep.failed_sentinels == []
    assert rep.passed is True

    empty = tmp_path / "empty"
    empty.mkdir()
    empty_rep = tr.evaluate_golden_summaries(empty)
    assert empty_rep.cases_checked == 0
    assert empty_rep.passed is False


def test_text_rubric_cli_input_jsonl(tmp_path: Path, capsys) -> None:
    cases = tmp_path / "cases.jsonl"
    cases.write_text(
        json.dumps({"id": "ok-1", "text": "The council voted 5-0 to approve the library budget."}) + "\n"
        + json.dumps({"id": "bad-1", "text": "Residents are furious and slammed the council."}) + "\n",
        encoding="utf-8",
    )
    rc = tr.main(["--input", str(cases), "--json"])
    assert rc == 1
    out = json.loads(capsys.readouterr().out)
    assert out["cases_checked"] == 2
    assert out["cases_passed"] == 1
    assert out["passed"] is False


def test_judge_calibration_cohens_kappa() -> None:
    perfect = tr.calibrate_judge([True, True, False, False], [True, True, False, False])
    assert perfect.exact_agreement == 1.0
    assert perfect.cohens_kappa == 1.0
    assert perfect.false_pass_rate == 0.0
    assert perfect.calibrated is True

    poor = tr.calibrate_judge([True, True, False, False], [True, False, True, False])
    assert poor.cohens_kappa == 0.0
    assert poor.calibrated is False

    with pytest.raises(ValueError):
        tr.calibrate_judge([True], [True, False])


# ---------------------------------------------------------------------------
# 3. Unified Eval Suite Runner & Versioned History
# ---------------------------------------------------------------------------


def test_unified_suite_passes_shipped_repo_and_records_history(tmp_path: Path, capsys) -> None:
    history = tmp_path / "eval_history.jsonl"
    rc = suite.main(["--gate", "--markdown", "--record", str(history)])
    assert rc == 0
    md = capsys.readouterr().out
    assert "## LLM Eval Suite — PASS" in md
    assert "`golden_meetings`" in md
    assert "`reviewed_promotion`" in md
    assert "`text_rubric`" in md
    assert "`speaker_stance_gold`" in md
    assert "`news_headline_gold`" in md
    assert "`side_reasons_check_set`" in md

    lines = history.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    entry = json.loads(lines[0])
    assert entry["overall_passed"] is True
    assert len(entry["prompt_versions"]) >= 10
    assert all("@" in v for v in entry["prompt_versions"].values())


def test_unified_suite_scores_side_reasons_tags_without_crashing(tmp_path: Path) -> None:
    rows = sra.load_check_set()
    tags_path = tmp_path / "tags.jsonl"
    lines: list[str] = []
    for row in rows:
        kind = (row.get("gold_kind") or "").strip()
        if kind == "reason" and (row.get("gold_reason_1") or "").strip():
            reasons = [{"rank": 1, "reason_slug": row["gold_reason_1"].strip()}]
        elif kind == "other":
            reasons = [{"rank": 1, "reason_slug": "other"}]
        else:
            reasons = []
        lines.append(
            json.dumps(
                {
                    "meeting_reading_side_id": row["meeting_reading_side_id"],
                    "tagged_at": "2026-12-29T00:00:00Z",
                    "tag": {"reasons": reasons},
                }
            )
        )
    tags_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    chk = suite.check_side_reasons(tags_paths=[tags_path])
    assert chk.passed is True
    assert chk.metrics["agreement"]["main_total"] >= sra.MIN_ROWS
    assert chk.metrics["agreement"]["main_rate"] == 1.0


def test_unified_suite_scores_analyses_dir_via_cli(tmp_path: Path, capsys) -> None:
    golden = tmp_path / "golden"
    analyses = tmp_path / "analyses"
    golden.mkdir()
    analyses.mkdir()
    (golden / "m1.json").write_text(
        json.dumps(
            {
                "meeting_id": "m1",
                "source_url": "https://www.youtube.com/watch?v=m1",
                "checked_by": "reviewer",
                "checked_on": "2026-12-29",
                "decisions": [{"key": "d1", "match": ["library"]}],
                "quotes": ["we support the library"],
                "amounts": [],
                "speakers": [],
            }
        ),
        encoding="utf-8",
    )
    (analyses / "m1.json").write_text(
        json.dumps(
            {
                "meeting": {"meeting_id": "m1"},
                "people": [],
                "public_participation": [{"stance_evidence": "we support the library"}],
                "financial_items": [],
                "uncontested_items": [],
                "decisions": [{"headline": "Council approves library grant"}],
            }
        ),
        encoding="utf-8",
    )
    chk = suite.check_golden_meetings(golden_dir=golden, analyses_dir=analyses)
    assert chk.passed is True
    assert chk.metrics["run"]["decision_recall"] == 1.0
    assert chk.metrics["run"]["quote_verbatim_rate"] == 1.0
    assert chk.metrics["run"]["schema_conformity"] == 1.0


def test_unified_suite_gate_fails_on_empty_golden_dir(tmp_path: Path) -> None:
    empty_golden = tmp_path / "empty_golden"
    empty_golden.mkdir()
    rc = suite.main(["--golden", str(empty_golden), "--gate", "--json"])
    assert rc == 1
