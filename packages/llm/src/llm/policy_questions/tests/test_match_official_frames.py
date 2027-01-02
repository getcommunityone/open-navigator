"""Offline unit tests for llm.policy_questions.match_official_frames (#5940).

Uses deterministic synthetic embeddings so tests run fast with zero network or paid API calls.
"""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pytest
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
    assert "%" not in mof._LOAD_TURNS_SQL  # safe with psycopg2 bound params

    sql, params = mof.build_load_turns_sql(limit=50, min_words=12, skip_matched_videos=True)
    assert "regexp_split_to_array" in sql and params == (12,)
    assert "bm.video_id = t.video_id AND bm.transcript_id = t.transcript_id" in sql
    # Dynamic AND filters must appear BEFORE ORDER BY, and ORDER BY BEFORE LIMIT.
    assert sql.index("AND array_length") < sql.index("AND NOT EXISTS") < sql.index("ORDER BY t.video_id, t.turn_no") < sql.index("LIMIT 50")
    # Verify psycopg2-style % parameter interpolation succeeds cleanly.
    rendered = sql % params
    assert ">= 12" in rendered

    sql_plain, params_plain = mof.build_load_turns_sql(limit=0, min_words=0, skip_matched_videos=False)
    assert params_plain == () and "ORDER BY t.video_id, t.turn_no" in sql_plain and "LIMIT" not in sql_plain


def test_chunk_videos_closes_connections_and_preserves_matches(monkeypatch) -> None:
    """#6116: --chunk-videos closes read conn before encoding and writes each video chunk separately."""

    class _FakeConn:
        def __init__(self, idx: int) -> None:
            self.idx = idx
            self.closed = False

        def close(self) -> None:
            self.closed = True

    conns: list[_FakeConn] = []
    events: list[str] = []
    written_chunks: list[list[str]] = []

    def fake_connect(_url):
        c = _FakeConn(len(conns))
        conns.append(c)
        events.append(f"connect:{c.idx}")
        return c

    turns = [
        mof.OfficialTurn("v1", "t1", "T1", "S1", "Mayor Smith", "official", 10, "a " * 15, frozenset({"lpr.q"})),
        mof.OfficialTurn("v2", "t2", "T2", "S1", "Mayor Jones", "official", 20, "b " * 15, frozenset({"lpr.q"})),
        mof.OfficialTurn("v3", "t3", "T3", "S1", "Mayor Lee", "official", 30, "c " * 15, frozenset({"lpr.q"})),
    ]

    def fake_load(conn, **kwargs):
        assert conn is conns[0] and not conn.closed
        assert kwargs["skip_matched_videos"] is True
        events.append("load")
        return turns, _reasons()

    def fake_match(chunk, *_a, **_k):
        assert conns[0].closed is True
        vids = sorted({t.video_id for t in chunk})
        events.append(f"match:{','.join(vids)}")
        return [{"video_id": v} for v in vids]

    def fake_write(conn, matches):
        assert conn is not conns[0] and not conn.closed
        vids = [m["video_id"] for m in matches]
        written_chunks.append(vids)
        events.append(f"write:{','.join(vids)}")
        return len(matches)

    monkeypatch.setattr(mof.db, "connect", fake_connect)
    monkeypatch.setattr(mof, "load_from_db", fake_load)
    monkeypatch.setattr(mof, "match_turns_to_reasons", fake_match)
    monkeypatch.setattr(mof, "write_matches", fake_write)

    rc = mof.main(["--incremental", "--chunk-videos", "2"])
    assert rc == 0
    assert written_chunks == [["v1", "v2"], ["v3"]]
    assert all(c.closed for c in conns)
    assert events == [
        "connect:0",
        "load",
        "match:v1,v2",
        "connect:1",
        "write:v1,v2",
        "match:v3",
        "connect:2",
        "write:v3",
    ]


def test_encode_transformer_length_sorting_restores_original_order(monkeypatch) -> None:
    """#6116: sorting by text length for faster batching restores original row positions identically."""
    import sys

    torch = pytest.importorskip("torch")
    from llm.policy_questions import encoder as enc_mod

    class _FakeTok:
        def __call__(self, batch, padding, truncation, max_length, return_tensors):
            # Encode each item's exact marker value (its original text length) into input_ids.
            ids = torch.tensor([[len(s)] for s in batch], dtype=torch.float32)
            mask = torch.ones((len(batch), 1), dtype=torch.long)
            return {"input_ids": ids, "attention_mask": mask}

    class _FakeModel:
        def __call__(self, input_ids, attention_mask):
            vec = torch.stack([input_ids[:, 0], torch.ones_like(input_ids[:, 0])], dim=1).unsqueeze(1)
            return SimpleNamespace(last_hidden_state=vec)

    monkeypatch.setitem(sys.modules, "transformers", SimpleNamespace())
    monkeypatch.setattr(enc_mod, "_tok", _FakeTok())
    monkeypatch.setattr(enc_mod, "_model", _FakeModel())

    texts = ["a" * 50, "b" * 5, "c" * 20, "d" * 10]
    out = enc_mod._encode_transformer(texts, batch_size=3)
    assert out.shape == (4, 2)
    # Unit-normalized [len, 1] has strictly increasing x/y ratios matching [50, 5, 20, 10].
    assert out[0, 0] > out[2, 0] > out[3, 0] > out[1, 0]
    expected = np.array([[50, 1], [5, 1], [20, 1], [10, 1]], dtype=np.float32)
    expected /= np.linalg.norm(expected, axis=1, keepdims=True)
    assert np.allclose(out, expected)
    assert enc_mod._encode_transformer([], batch_size=3).shape == (0, 384)


def test_the_transaction_ends_before_the_long_matching_starts(monkeypatch) -> None:
    """An open one blocks a rebuild of topic_question, and the site's reads behind it (#6064)."""
    order: list[str] = []

    class Conn:
        def commit(self) -> None:
            order.append("commit")

        def close(self) -> None:
            order.append("close")

    monkeypatch.setattr(mof.db, "connect", lambda _url: Conn())
    sample_turn = mof.OfficialTurn("v1", "t1", "T1", "S1", "Mayor Smith", "official", 10, "a " * 15, frozenset({"lpr.q"}))
    monkeypatch.setattr(mof, "load_from_db", lambda _conn, **_kw: order.append("load") or ([sample_turn], _reasons()))
    monkeypatch.setattr(mof, "match_turns_to_reasons", lambda *_a, **_k: order.append("match") or [{"video_id": "v1"}])
    monkeypatch.setattr(mof, "write_matches", lambda _conn, _rows: order.append("write") or 1)
    assert mof.main([]) == 0
    assert order == ["load", "close", "match", "write", "close"]
