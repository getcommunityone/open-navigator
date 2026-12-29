"""Pick the 500 pilot meetings (#5463): 200 in Alabama, 300 elsewhere, from a mix of sources, none read before.

    python -m llm.mentions.referenced.pilot --out data/cache/meeting_places/pilot.json
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Sequence
from pathlib import Path

from loguru import logger

from llm.mentions.referenced import run
from llm.openpublica.rewrite import _connect

SOURCES = ("localview", "youtube_transcript_api", "openpublica", "other")

# A fixed shuffle (md5), so the same meetings come back every time.
PICK_SQL = f"""
SELECT video_id FROM (
    SELECT d.video_id, row_number() OVER (ORDER BY md5(d.video_id)) AS k
    FROM {run.TRANSCRIPTS} d
    WHERE d.document_type = 'transcript' AND d.state_code IS NOT NULL AND (d.state_code = 'AL') = %(alabama)s
      AND CASE WHEN d.document_source IN ('localview', 'youtube_transcript_api', 'openpublica')
               THEN d.document_source ELSE 'other' END = %(source)s
      AND NOT EXISTS (SELECT 1 FROM {run.ANSWERS} a WHERE a.meeting_id = d.video_id)
) x WHERE k <= %(n)s ORDER BY k
"""


def shares(total: int, available: dict[str, int]) -> dict[str, int]:
    """``total`` split evenly over the sources; what a short source can't fill goes to the others."""
    out = dict.fromkeys(available, 0)
    while sum(out.values()) < total:
        open_ = [s for s in out if out[s] < available[s]]
        if not open_:
            break
        each = max(1, (total - sum(out.values())) // len(open_))
        for s in open_:
            out[s] += min(each, available[s] - out[s], total - sum(out.values()))
    return out


def pick(cur, total: int, alabama: bool) -> list[str]:
    found: dict[str, list[str]] = {}
    for source in SOURCES:
        cur.execute(PICK_SQL, {"alabama": alabama, "source": source, "n": total})
        found[source] = [r[0] for r in cur.fetchall()]
    take = shares(total, {s: len(v) for s, v in found.items()})
    logger.info("{}: {}", "Alabama" if alabama else "Other states", take)
    return [key for s in SOURCES for key in found[s][: take[s]]]


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    ap.add_argument("--out", required=True)
    ap.add_argument("--alabama", type=int, default=200)
    ap.add_argument("--other", type=int, default=300)
    ap.add_argument("--database-url", default="")
    args = ap.parse_args(argv)
    conn = _connect(args.database_url)
    try:
        with conn.cursor() as cur:
            cur.execute(run.CREATE_SQL)
            conn.commit()
            keys = pick(cur, args.alabama, True) + pick(cur, args.other, False)
    finally:
        conn.close()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(keys))
    logger.success("{} meetings written to {}", len(keys), out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
