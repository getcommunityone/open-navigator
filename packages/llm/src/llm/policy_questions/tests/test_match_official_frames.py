"""Offline unit tests for llm.policy_questions.match_official_frames (#5940).

Uses deterministic synthetic embeddings so tests run fast with zero network or paid API calls.
"""

from __future__ import annotations

import numpy as np
from llm.policy_questions import match_official_frames as mof


def _keyword_encoder(vocab: list[str]):
    def encode(texts: list[str]) -> np.ndarray:
        vecs = np.zeros((len(texts), len(vocab)), dtype=np.float32)
        for i, text in enumerate(texts):
            low = text.lower()
            for j, tok in enumerate(vocab):
                if tok in low:
                    vecs[i, j] += 1.0
            norm = float(np.linalg.norm(vecs[i]))
            if norm > 0:
                vecs[i] /= norm
        return vecs

    return encode


def _reasons() -> list[mof.ReasonDef]:
    return [
        mof.ReasonDef(
            reason_id="lpr.q:against:privacy",
            proposition_slug="lpr.q",
            side="against",
            label="Records everyone",
            include_rule="surveillance tracking privacy license plate database",
            policy_frame_id="legality_constitutionality_jurisprudence",
            everyday_frame="Privacy, rights and the law",
        ),
        mof.ReasonDef(
            reason_id="lpr.q:for:safety",
            proposition_slug="lpr.q",
            side="for",
            label="Helps solve crimes",
            include_rule="crime stolen vehicle amber alert police solve",
            policy_frame_id="crime_and_punishment",
            everyday_frame="Crime and policing",
        ),
    ]


def test_matches_clear_official_turn_and_drops_ties_and_low_scores() -> None:
    enc = _keyword_encoder(["privacy", "tracking", "surveillance", "crime", "stolen", "police"])
    turns = [
        mof.OfficialTurn(
            video_id="v1",
            transcript_id="t1",
            turn_id="T1",
            speaker_label="S1",
            speaker_name="Mayor Smith",
            role="official",
            start_seconds=45,
            text=(
                "I oppose these cameras because constant surveillance and tracking create serious "
                "privacy risks for residents driving lawfully across our city every single day."
            ),
            allowed_propositions=frozenset({"lpr.q"}),
        ),
        # Balanced tie between both sides: margin < min_margin -> dropped.
        mof.OfficialTurn(
            video_id="v1",
            transcript_id="t1",
            turn_id="T2",
            speaker_label="S1",
            speaker_name="Mayor Smith",
            role="official",
            start_seconds=90,
            text=(
                "I hear both privacy surveillance tracking concerns and police crime stolen "
                "vehicle safety benefits as we weigh this ordinance very carefully tonight."
            ),
            allowed_propositions=frozenset({"lpr.q"}),
        ),
        # Unrelated turn: score < min_score -> dropped.
        mof.OfficialTurn(
            video_id="v1",
            transcript_id="t1",
            turn_id="T3",
            speaker_label="S1",
            speaker_name="Mayor Smith",
            role="official",
            start_seconds=120,
            text=(
                "We will schedule the parks department resurfacing update for next Thursday "
                "afternoon in the municipal annex conference room downstairs for everyone."
            ),
            allowed_propositions=frozenset({"lpr.q"}),
        ),
    ]
    out = mof.match_turns_to_reasons(
        turns,
        _reasons(),
        encode_fn=enc,
        min_score=0.5,
        min_margin=0.1,
        model_tag="stub-enc",
    )
    assert len(out) == 1
    assert out[0]["turn_id"] == "T1"
    assert out[0]["reason_id"] == "lpr.q:against:privacy"
    assert out[0]["side"] == "against"
    assert out[0]["policy_frame_id"] == "legality_constitutionality_jurisprudence"
    assert out[0]["margin_score"] >= 0.1
    assert out[0]["matcher_version"] == mof.MATCHER_VERSION


def test_excludes_non_officials_candidates_boilerplate_and_unsafe_speech() -> None:
    good = (
        "These license plate cameras help our police department recover stolen vehicles "
        "and resolve hit and run investigations quickly for families across the county."
    )
    assert mof.is_eligible_official_turn("official", "Mayor Smith", good) is True
    assert mof.is_eligible_official_turn("public", "Jane Doe", good) is False
    assert mof.is_eligible_official_turn("staff", "City Clerk", good) is False
    assert mof.is_eligible_official_turn("candidate", "Pat Jones", good) is False
    assert mof.is_eligible_official_turn("official", "Council Candidate Pat", good) is False
    assert (
        mof.is_eligible_official_turn(
            "official",
            "Mayor Smith",
            "All those in favor say aye, any opposed say nay, the motion carries unanimously tonight.",
        )
        is False
    )
    assert mof.is_eligible_official_turn("official", "Mayor Smith", "I vote yes on this item.") is False
    # Content safety (#4997): unsafe speech is excluded before matching.
    assert (
        mof.is_eligible_official_turn(
            "official",
            "Mayor Smith",
            "This proposal is total bullshit and free crypto scam money for everyone involved in city hall.",
        )
        is False
    )


def test_scrub_contact_details_removes_email_and_phone() -> None:
    text = "Call my office at 205-555-1234 or email mayor@example.gov for the full budget report."
    scrubbed = mof.scrub_contact_details(text)
    assert "205-555-1234" not in scrubbed
    assert "mayor@example.gov" not in scrubbed
    assert "[phone]" in scrubbed
    assert "[email]" in scrubbed


def test_load_reasons_from_seeds_and_eval_check_set() -> None:
    reasons = mof.load_reasons_from_seeds()
    assert len(reasons) >= 150
    assert all(r.policy_frame_id and r.everyday_frame for r in reasons)

    enc = _keyword_encoder(
        [
            "moratorium",
            "pause",
            "water",
            "power",
            "noise",
            "crime",
            "police",
            "privacy",
            "jobs",
            "tax",
            "traffic",
            "homes",
            "rules",
        ]
    )
    report = mof.evaluate_against_check_set(encode_fn=enc, min_score=0.5, min_margin=0.05)
    assert report["total_eval"] > 0
    assert 0.0 <= report["precision"] <= 1.0
    assert 0.0 <= report["side_precision"] <= 1.0
    assert 0.0 <= report["coverage"] <= 1.0


def test_load_turns_sql_uses_bronze_meeting_pass2_latest() -> None:
    assert "bronze.bronze_meeting_pass2\n" in mof._LOAD_TURNS_SQL
    assert "bronze_meeting_pass2_report" not in mof._LOAD_TURNS_SQL
    assert "DISTINCT ON (video_id)" in mof._LOAD_TURNS_SQL


def test_main_closes_read_conn_before_embedding_and_uses_separate_write_conn(monkeypatch) -> None:
    """#6067: never hold an idle-in-transaction read lock while encoding turns on CPU."""

    class _FakeConn:
        def __init__(self, label: str) -> None:
            self.label = label
            self.closed = False

        def close(self) -> None:
            self.closed = True

    def _run(extra_args: list[str]) -> tuple[list[_FakeConn], list[str], list[_FakeConn]]:
        conns: list[_FakeConn] = []
        events: list[str] = []
        write_conns: list[_FakeConn] = []

        def fake_connect(_url):
            conn = _FakeConn(f"conn-{len(conns)}")
            conns.append(conn)
            events.append(f"connect:{conn.label}")
            return conn

        def fake_load(conn, *, limit=0):
            assert conn is conns[0] and not conn.closed
            events.append("load")
            return [], _reasons()

        def fake_match(*args, **kwargs):
            assert conns[0].closed is True, "read connection must close before CPU embedding"
            assert len(conns) == 1, "write connection must not open before embedding finishes"
            events.append("match")
            return [{"video_id": "v1"}]

        def fake_write(conn, matches):
            assert conn is not conns[0] and not conn.closed
            write_conns.append(conn)
            events.append("write")
            return len(matches)

        monkeypatch.setattr(mof.db, "connect", fake_connect)
        monkeypatch.setattr(mof, "load_from_db", fake_load)
        monkeypatch.setattr(mof, "match_turns_to_reasons", fake_match)
        monkeypatch.setattr(mof, "write_matches", fake_write)
        rc = mof.main(extra_args)
        assert rc == 0
        assert all(c.closed for c in conns)
        return conns, events, write_conns

    conns, events, write_conns = _run([])
    assert len(conns) == 2
    assert len(write_conns) == 1 and write_conns[0] is conns[1]
    assert events == ["connect:conn-0", "load", "match", "connect:conn-1", "write"]

    dry_conns, dry_events, dry_writes = _run(["--dry-run"])
    assert len(dry_conns) == 1
    assert dry_writes == []
    assert dry_events == ["connect:conn-0", "load", "match"]
