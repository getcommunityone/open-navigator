"""Bronze table and writer for v4 proposition readings (#1794, epic #1788).

There is no v4 screener module yet (the screener is a later story of the epic), so this module holds only what the
screener will call: the table DDL (:data:`CREATE_SQL`, :func:`create_table`), the pure row builder
(:func:`reading_rows`) and the upsert (:func:`upsert_readings`). Nothing here calls Jev, and nothing drops, empties or
alters the table.

Grain: one row per (video_id, episode_no, proposition_slug, question_version, axis). ``axis`` is one of
:data:`AXES`, the answer keys of :func:`llm.typesafe.propositions.questions_for`. ``label`` is Jev's top label and
``probabilities`` the full label distribution (Jev returns probabilities, never text, and no row is tied to a person).
``regime`` is how the public axes were read (design 1.2): ``sides_heard`` (speaker turns not separable) or
``turn_balance``; it is null for the officials and outcome axes. ``coverage_ok`` is the episode's coverage gate
(:class:`llm.typesafe.episodes.Episode`). ``decision_id`` is the paid-analysis decision the episode was anchored to.
``topic_id`` is carried so staging needs no lookup of the proposition registry; it is not part of the key.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from datetime import UTC, datetime
from typing import Any

TABLE = "bronze.bronze_transcript_proposition_jev"

AXES = ("public_presence", "public_balance", "officials", "outcome")
REGIMES = ("sides_heard", "turn_balance")

CREATE_SQL = f"""
CREATE TABLE IF NOT EXISTS {TABLE} (
    video_id           text NOT NULL,
    episode_no         integer NOT NULL,
    proposition_slug   text NOT NULL,
    question_version   text NOT NULL,
    axis               text NOT NULL,
    topic_id           integer NOT NULL,
    label              text NOT NULL,
    probabilities      jsonb,
    regime             text,
    coverage_ok        boolean NOT NULL,
    decision_id        text,
    model              text NOT NULL,
    screened_at        timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (video_id, episode_no, proposition_slug, question_version, axis)
)
"""

COLUMNS = (
    "video_id",
    "episode_no",
    "proposition_slug",
    "question_version",
    "axis",
    "topic_id",
    "label",
    "probabilities",
    "regime",
    "coverage_ok",
    "decision_id",
    "model",
    "screened_at",
)

_KEY = ("video_id", "episode_no", "proposition_slug", "question_version", "axis")

UPSERT_SQL = (
    f"INSERT INTO {TABLE} ({', '.join(COLUMNS)}) VALUES ({', '.join(f'%({c})s' for c in COLUMNS)})\n"
    f"ON CONFLICT ({', '.join(_KEY)}) DO UPDATE SET\n    "
    + ",\n    ".join(f"{c} = EXCLUDED.{c}" for c in COLUMNS if c not in _KEY)
)


def reading_rows(
    *,
    video_id: str,
    episode_no: int,
    proposition_slug: str,
    question_version: str,
    topic_id: int,
    answers: Mapping[str, tuple[str, Mapping[str, float] | None]],
    coverage_ok: bool,
    model: str,
    decision_id: str | None = None,
    turns_separable: bool = False,
    screened_at: datetime | None = None,
) -> list[dict[str, Any]]:
    """Rows for one proposition in one episode. ``answers`` maps an axis to ``(label, probabilities)``.

    Unknown axes raise, so a renamed question never lands under a stale name. The public axes carry the regime:
    ``public_balance`` is only read where turns are separable (design 1.2), so it is always ``turn_balance``;
    ``public_presence`` is ``turn_balance`` when turns are separable and ``sides_heard`` otherwise. The other axes
    have no regime.
    """
    when = screened_at or datetime.now(UTC)
    rows: list[dict[str, Any]] = []
    for axis, (label, probabilities) in answers.items():
        if axis not in AXES:
            raise ValueError(f"unknown axis {axis!r}; expected one of {AXES}")
        regime: str | None = None
        if axis == "public_balance":
            regime = "turn_balance"
        elif axis == "public_presence":
            regime = "turn_balance" if turns_separable else "sides_heard"
        rows.append(
            {
                "video_id": video_id,
                "episode_no": episode_no,
                "proposition_slug": proposition_slug,
                "question_version": question_version,
                "axis": axis,
                "topic_id": topic_id,
                "label": label,
                "probabilities": json.dumps(dict(probabilities)) if probabilities is not None else None,
                "regime": regime,
                "coverage_ok": coverage_ok,
                "decision_id": decision_id,
                "model": model,
                "screened_at": when,
            }
        )
    return rows


def create_table(conn: Any) -> None:
    """Create the bronze table if it is missing. Never drops, empties or alters it."""
    with conn.cursor() as cur:
        cur.execute(CREATE_SQL)
    conn.commit()


def upsert_readings(conn: Any, rows: Iterable[Mapping[str, Any]]) -> int:
    """Upsert reading rows (the same key replaces the reading). Returns the number of rows written."""
    batch = list(rows)
    if not batch:
        return 0
    with conn.cursor() as cur:
        for row in batch:
            cur.execute(UPSERT_SQL, row)
    conn.commit()
    return len(batch)


# --- the cheap pre-filter's answers (#1982, design 1.9) ---------------------------------------------------------------
# One row per (video, episode, proposition, question_version): the prefilter outcome (no_item / unclear / item_present)
# asked before the full questions. A ``no_item`` row counts as screened, so a re-run does not ask again. The readings
# themselves stay in :data:`TABLE`; nothing here is a reading.

PREFILTER_TABLE = "bronze.bronze_transcript_proposition_prefilter_jev"
PREFILTER_LABELS = ("no_item", "unclear", "item_present")

CREATE_PREFILTER_SQL = f"""
CREATE TABLE IF NOT EXISTS {PREFILTER_TABLE} (
    video_id           text NOT NULL,
    episode_no         integer NOT NULL,
    proposition_slug   text NOT NULL,
    question_version   text NOT NULL,
    topic_id           integer NOT NULL,
    label              text NOT NULL,
    probabilities      jsonb,
    model              text NOT NULL,
    screened_at        timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (video_id, episode_no, proposition_slug, question_version)
)
"""

PREFILTER_COLUMNS = (
    "video_id",
    "episode_no",
    "proposition_slug",
    "question_version",
    "topic_id",
    "label",
    "probabilities",
    "model",
    "screened_at",
)
_PREFILTER_KEY = ("video_id", "episode_no", "proposition_slug", "question_version")

UPSERT_PREFILTER_SQL = (
    f"INSERT INTO {PREFILTER_TABLE} ({', '.join(PREFILTER_COLUMNS)}) "
    f"VALUES ({', '.join(f'%({c})s' for c in PREFILTER_COLUMNS)})\n"
    f"ON CONFLICT ({', '.join(_PREFILTER_KEY)}) DO UPDATE SET\n    "
    + ",\n    ".join(f"{c} = EXCLUDED.{c}" for c in PREFILTER_COLUMNS if c not in _PREFILTER_KEY)
)


def prefilter_row(
    *,
    video_id: str,
    episode_no: int,
    proposition_slug: str,
    question_version: str,
    topic_id: int,
    label: str,
    probabilities: Mapping[str, float] | None,
    model: str,
    screened_at: datetime | None = None,
) -> dict[str, Any]:
    """One prefilter answer. An unknown label raises, so a reworded question never lands under a stale label."""
    if label not in PREFILTER_LABELS:
        raise ValueError(f"unknown prefilter label {label!r}; expected one of {PREFILTER_LABELS}")
    return {
        "video_id": video_id,
        "episode_no": episode_no,
        "proposition_slug": proposition_slug,
        "question_version": question_version,
        "topic_id": topic_id,
        "label": label,
        "probabilities": json.dumps(dict(probabilities)) if probabilities is not None else None,
        "model": model,
        "screened_at": screened_at or datetime.now(UTC),
    }


def create_prefilter_table(conn: Any) -> None:
    """Create the prefilter table if it is missing. Never drops, empties or alters it."""
    with conn.cursor() as cur:
        cur.execute(CREATE_PREFILTER_SQL)
    conn.commit()


def upsert_prefilter(conn: Any, rows: Iterable[Mapping[str, Any]]) -> int:
    """Upsert prefilter rows (the same key replaces the answer). Returns the number of rows written."""
    batch = list(rows)
    if not batch:
        return 0
    with conn.cursor() as cur:
        for row in batch:
            cur.execute(UPSERT_PREFILTER_SQL, row)
    conn.commit()
    return len(batch)
