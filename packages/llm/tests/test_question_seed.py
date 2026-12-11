"""The committed pass2_question seed matches the Pass 2 sub-question registry (#3077)."""

from __future__ import annotations

import csv
import io

from llm.claude.question_seed import QUESTION_CSV, SEEDS_DIR, main, render
from llm.gemini.audio_extract import tier1_subquestions


def test_committed_seed_matches_registry() -> None:
    assert (SEEDS_DIR / QUESTION_CSV).read_text(encoding="utf-8") == render(), (
        "pass2_question.csv is stale: run python -m llm.claude.question_seed --write"
    )


def test_every_tier1_topic_has_its_questions_in_order() -> None:
    rows = list(csv.DictReader(io.StringIO(render())))
    assert len(rows) == len(tier1_subquestions())
    per_topic: dict[str, list[int]] = {}
    for r in rows:
        per_topic.setdefault(r["topic_query_id"], []).append(int(r["display_order"]))
    for orders in per_topic.values():
        assert orders == list(range(1, len(orders) + 1))
    counts = {t: len(o) for t, o in per_topic.items()}
    assert len(counts) == 7
    assert sorted(counts.values()) == [3, 3, 3, 4, 4, 4, 5]
    assert len({r["proposition_slug"] for r in rows}) == len(rows)
    assert all(r["label"].strip() for r in rows)


def test_check_mode_fails_on_a_stale_seed(tmp_path) -> None:
    (tmp_path / QUESTION_CSV).write_text(
        "topic_query_id,proposition_slug,label,display_order\n", encoding="utf-8"
    )
    assert main(["--seeds-dir", str(tmp_path)]) == 1
    assert main(["--seeds-dir", str(tmp_path), "--write"]) == 0
    assert main(["--seeds-dir", str(tmp_path)]) == 0
