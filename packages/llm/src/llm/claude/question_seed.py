"""Turn the Pass 2 sub-question registry into the dbt seed the topic maps read (#3077).

    python -m llm.claude.question_seed            # check: exit 1 when the committed seed differs
    python -m llm.claude.question_seed --write    # rewrite dbt_project/seeds/pass2_question.csv

One row per Tier 1 sub-question Pass 2 asks (:func:`llm.gemini.audio_extract.tier1_subquestions`): the topic it is
asked under (``topic_query_id``, a curated topic's ``query_id``), the question's slug, its label (the "for" verb phrase,
the words the map's Question menu shows) its order within the topic, and the two plain side names the page shows instead of For and Against
(``for_label``, ``against_label``, #3346). A slug can carry another topic's prefix
(``local-taxation.abatement`` is asked under Jobs and workforce), so the seed, not the slug, says which topic a question
belongs to. The ``topic_question`` mart serves it, and ``topic_place_reading`` files each side under that topic.
"""

from __future__ import annotations

import argparse
import csv
import io
import sys
from pathlib import Path

from loguru import logger

SEEDS_DIR = Path(__file__).resolve().parents[5] / "dbt_project" / "seeds"
QUESTION_CSV = "pass2_question.csv"
COLUMNS = (
    "topic_query_id",
    "proposition_slug",
    "label",
    "display_order",
    "for_label",
    "against_label",
)


def build_rows() -> list[list[str]]:
    """The seed rows, in registry order (Tier 1 topic order, then each topic's own question order)."""
    from llm.gemini.audio_extract import side_labels, tier1_subquestions

    rows: list[list[str]] = []
    order: dict[str, int] = {}
    for topic, slug, verb in tier1_subquestions():
        order[topic] = order.get(topic, 0) + 1
        rows.append(
            [topic, slug, " ".join(verb.split()), str(order[topic]), *side_labels(slug)]
        )
    return rows


def render() -> str:
    out = io.StringIO()
    writer = csv.writer(out, lineterminator="\n")
    writer.writerow(COLUMNS)
    writer.writerows(build_rows())
    return out.getvalue()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "--write",
        action="store_true",
        help="rewrite the seed CSV (default: check only)",
    )
    parser.add_argument("--seeds-dir", type=Path, default=SEEDS_DIR)
    args = parser.parse_args(argv)

    text = render()
    path = args.seeds_dir / QUESTION_CSV
    if args.write:
        path.write_text(text, encoding="utf-8")
        logger.success("wrote {} ({} rows)", path, text.count("\n") - 1)
        return 0
    if not path.exists() or path.read_text(encoding="utf-8") != text:
        logger.error(
            "{} differs from tier1_subquestions(). Run python -m llm.claude.question_seed --write",
            QUESTION_CSV,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
