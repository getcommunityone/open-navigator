"""The committed pass2_question seed matches the Pass 2 sub-question registry (#3077)."""

from __future__ import annotations

import csv
import io

from llm.claude.question_seed import QUESTION_CSV, SEEDS_DIR, main, render
from llm.gemini.audio_extract import SIDE_LABELS, build_prompt, tier1_subquestions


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
    assert len(counts) == 8
    assert sorted(counts.values()) == [2, 2, 3, 3, 3, 3, 5, 5]
    assert len({r["proposition_slug"] for r in rows}) == len(rows)
    assert all(r["label"].strip() for r in rows)


def test_check_mode_fails_on_a_stale_seed(tmp_path) -> None:
    (tmp_path / QUESTION_CSV).write_text(
        "topic_query_id,proposition_slug,label,display_order,for_label,against_label\n",
        encoding="utf-8",
    )
    assert main(["--seeds-dir", str(tmp_path)]) == 1
    assert main(["--seeds-dir", str(tmp_path), "--write"]) == 0
    assert main(["--seeds-dir", str(tmp_path)]) == 0


KEPT_SLUGS = {
    "data-centers.p1-approve-project",
    "data-centers.p2-siting",
    "license-plate-readers.p2-limits",
    "short-term-rentals.p1-permit",
    "homelessness-and-shelters.p5-site",
    "traffic-safety.p2-lower-speed-limit",
    "access-to-health-care.treatment-siting",
    "water-fluoridation.p1-fluoridate",
    "access-to-health-care.crisis-response",
    "access-to-health-care.harm-reduction",
    "access-to-health-care.hospital-authority",
    "local-taxation.abatement",
    "jobs-and-workforce.labor-standards",
}


def test_every_question_names_two_distinct_sides() -> None:
    rows = list(csv.DictReader(io.StringIO(render())))
    for r in rows:
        assert r["for_label"].strip() and r["against_label"].strip(), r[
            "proposition_slug"
        ]
        assert r["for_label"] != r["against_label"], r["proposition_slug"]
    slugs = {slug for _, slug, _ in tier1_subquestions()}
    assert set(SIDE_LABELS) == slugs


def test_kept_slugs_are_present_and_removed_ones_are_gone() -> None:
    slugs = {slug for _, slug, _ in tier1_subquestions()}
    assert KEPT_SLUGS <= slugs
    assert "data-centers.p3-mitigation" not in slugs
    assert "jobs-and-workforce.job-training" not in slugs


def test_prompts_carry_side_names_and_the_opposition_rule() -> None:
    from llm.claude.meeting_pass2 import build_sides_system

    prompt = build_prompt(
        place="X", state="AL", meeting_date="2026-01-01", roster=[], jev_hints=[]
    )
    system = build_sides_system(tier1_subquestions())
    for text in (prompt, system):
        assert "side names: For building it here / Against building it here" in text
        assert "not in our neighborhood" in text
