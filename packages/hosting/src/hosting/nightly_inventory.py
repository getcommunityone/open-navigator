"""List what the nightly rebuild selects and how each bronze source shows a change (#2341).

    python -m hosting.nightly_inventory                                  # from dbt_project/target/manifest.json
    python -m hosting.nightly_inventory --run-results dbt_project/target/run_results.json
    python -m hosting.nightly_inventory --select +meeting_browse +job_claim --out inventory.md

It reads dbt's own ``manifest.json`` (written by ``dbt parse``, ``compile`` or ``build``), walks every model the
nightly selector reaches (each ``+model`` selects the model and everything upstream of it), and prints two Markdown
tables:

* **Models:** materialization, and for an incremental model its strategy and ``unique_key``. With ``--run-results``
  (the ``run_results.json`` a ``dbt build`` leaves behind) it adds each model's last build time and the rows the
  adapter reported, so the slowest full ``table`` builds stand out as the first to make incremental.
* **Bronze sources:** the change column each source declares for freshness (``loaded_at_field``), else the timestamp
  columns its ``sources`` YAML lists (``ingested_at``, ``fetched_at``, ``updated_at``, ...). A source that declares
  none is listed as ``none declared``: its loader may still set one, so the column is checked in the warehouse
  before a model reads it incrementally.

It reads files only: no warehouse connection, no dbt run.
"""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from loguru import logger

# The selector of step 4 in .claude/commands/nightly-crawl.md. Pass --select to read another one.
NIGHTLY_SELECT: Sequence[str] = (
    "+meeting_browse",
    "+event_decision",
    "+event_meeting_document",
    "+job_claim",
    "+data_center_site",
    "+data_center_agenda_item",
    "+area_concern",
)

# Words in a column name that mark it as a candidate change column, most specific first.
CHANGE_WORDS: Sequence[str] = (
    "ingested",
    "loaded",
    "fetched",
    "updated",
    "scraped",
    "last_seen",
    "created",
)

DEFAULT_MANIFEST = Path("dbt_project/target/manifest.json")


@dataclass
class ModelRow:
    name: str
    materialized: str
    strategy: str | None = None
    unique_key: str | None = None
    seconds: float | None = None
    rows: int | None = None
    status: str | None = None
    sources: list[str] = field(default_factory=list)


@dataclass
class SourceRow:
    relation: str
    loaded_at_field: str | None
    candidates: list[str]
    read_by: int

    @property
    def change_column(self) -> str:
        if self.loaded_at_field:
            return self.loaded_at_field
        if self.candidates:
            return self.candidates[0]
        return "none declared"

    @property
    def basis(self) -> str:
        if self.loaded_at_field:
            return "freshness (`loaded_at_field`)"
        if self.candidates:
            return "declared column"
        return "—"


def _parse_select(items: Iterable[str]) -> list[str]:
    """Each selector item names a model; only the ``+model`` (model and upstream) form is supported."""
    names = []
    for item in items:
        for part in item.split():
            if part.endswith("+"):
                raise ValueError(f"downstream selection is not supported: {part!r}")
            names.append(part.lstrip("+"))
    return names


def _upstream(manifest: dict, roots: Sequence[str]) -> list[str]:
    nodes = manifest.get("nodes", {})
    by_name = {
        n["name"]: uid for uid, n in nodes.items() if n.get("resource_type") == "model"
    }
    missing = [r for r in roots if r not in by_name]
    if missing:
        raise KeyError(f"model(s) not in the manifest: {', '.join(missing)}")
    seen: set = set()
    stack = [by_name[r] for r in roots]
    while stack:
        uid = stack.pop()
        if uid in seen:
            continue
        seen.add(uid)
        node = nodes.get(uid)
        if node:
            stack.extend(node.get("depends_on", {}).get("nodes", []))
    return sorted(seen)


def _source_relation(src: dict) -> str:
    return f"{src.get('schema')}.{src.get('identifier') or src.get('name')}"


def _candidates(src: dict) -> list[str]:
    cols = list((src.get("columns") or {}).keys())
    found = []
    for word in CHANGE_WORDS:
        found += [c for c in cols if word in c.lower() and c not in found]
    return found


def _run_results(path: Path | None) -> dict[str, dict]:
    if not path:
        return {}
    data = json.loads(path.read_text())
    return {r["unique_id"]: r for r in data.get("results", [])}


def _rows(result: dict) -> int | None:
    rows = (result.get("adapter_response") or {}).get("rows_affected")
    return rows if isinstance(rows, int) and rows >= 0 else None


def build_inventory(
    manifest: dict,
    select: Sequence[str] = NIGHTLY_SELECT,
    run_results: dict[str, dict] | None = None,
) -> tuple[list[ModelRow], list[SourceRow]]:
    """Return the selected models (slowest measured first, then by name) and the bronze/gold sources they read."""
    run_results = run_results or {}
    uids = _upstream(manifest, _parse_select(select))
    nodes, sources = manifest.get("nodes", {}), manifest.get("sources", {})
    models: list[ModelRow] = []
    read_by: dict[str, int] = {}
    for uid in uids:
        if not uid.startswith("model."):
            continue
        node = nodes[uid]
        cfg = node.get("config", {})
        mat = cfg.get("materialized", "?")
        key = cfg.get("unique_key")
        if isinstance(key, list):
            key = ", ".join(key)
        res = run_results.get(uid, {})
        direct = sorted(
            _source_relation(sources[d])
            for d in node.get("depends_on", {}).get("nodes", [])
            if d in sources
        )
        for rel in direct:
            read_by[rel] = read_by.get(rel, 0) + 1
        models.append(
            ModelRow(
                name=node["name"],
                materialized=mat,
                strategy=(cfg.get("incremental_strategy") or "default")
                if mat == "incremental"
                else None,
                unique_key=key if mat == "incremental" else None,
                seconds=res.get("execution_time"),
                rows=_rows(res) if res else None,
                status=res.get("status"),
                sources=direct,
            )
        )
    models.sort(key=lambda m: (-(m.seconds or -1), m.name))
    srcs = [
        SourceRow(
            relation=_source_relation(sources[uid]),
            loaded_at_field=sources[uid].get("loaded_at_field"),
            candidates=_candidates(sources[uid]),
            read_by=read_by.get(_source_relation(sources[uid]), 0),
        )
        for uid in uids
        if uid in sources
    ]
    srcs.sort(key=lambda s: s.relation)
    return models, srcs


def _cell(value: object) -> str:
    return "—" if value is None or value == "" else str(value).replace("|", "\\|")


def render_markdown(
    models: list[ModelRow], sources: list[SourceRow], measured: bool
) -> str:
    counts: dict[str, int] = {}
    for m in models:
        counts[m.materialized] = counts.get(m.materialized, 0) + 1
    summary = ", ".join(
        f"{n} {k}" for k, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))
    )
    none = sum(1 for s in sources if s.change_column == "none declared")
    out = [
        f"{len(models)} models ({summary}) read {len(sources)} sources; {none} sources declare no change column.",
        "",
        "### Models",
        "",
    ]
    if measured:
        out += [
            "| Model | Materialized | Strategy | Unique key | Last build (s) | Rows | Status | Sources read |",
            "|---|---|---|---|---:|---:|---|---|",
        ]
    else:
        out += [
            "| Model | Materialized | Strategy | Unique key | Sources read |",
            "|---|---|---|---|---|",
        ]
    for m in models:
        cells = [
            f"`{m.name}`",
            m.materialized,
            _cell(m.strategy),
            _cell(m.unique_key and f"`{m.unique_key}`"),
        ]
        if measured:
            cells += [
                _cell(None if m.seconds is None else f"{m.seconds:,.1f}"),
                _cell(None if m.rows is None else f"{m.rows:,}"),
                _cell(m.status),
            ]
        cells.append(", ".join(f"`{s}`" for s in m.sources) or "—")
        out.append("| " + " | ".join(cells) + " |")
    out += [
        "",
        "### Sources",
        "",
        "| Source | Change column | From | Other timestamp columns | Models reading it |",
        "|---|---|---|---|---:|",
    ]
    for s in sources:
        others = [c for c in s.candidates if c != s.change_column]
        col = (
            s.change_column
            if s.change_column == "none declared"
            else f"`{s.change_column}`"
        )
        out.append(
            f"| `{s.relation}` | {col} | {s.basis} | {', '.join(f'`{c}`' for c in others) or '—'} | {s.read_by} |"
        )
    return "\n".join(out) + "\n"


def main(argv: Sequence[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument(
        "--manifest",
        type=Path,
        default=DEFAULT_MANIFEST,
        help="dbt manifest.json (default: %(default)s)",
    )
    ap.add_argument(
        "--run-results",
        type=Path,
        help="run_results.json of a dbt build, for times and rows",
    )
    ap.add_argument(
        "--select",
        nargs="+",
        default=list(NIGHTLY_SELECT),
        help="+model items (default: the nightly's)",
    )
    ap.add_argument(
        "--out", type=Path, help="write the Markdown here instead of standard output"
    )
    args = ap.parse_args(argv)
    if not args.manifest.exists():
        logger.error(
            "No manifest at {}: run `dbt parse` in dbt_project first", args.manifest
        )
        return 2
    manifest = json.loads(args.manifest.read_text())
    models, sources = build_inventory(
        manifest, args.select, _run_results(args.run_results)
    )
    text = render_markdown(models, sources, measured=bool(args.run_results))
    if args.out:
        args.out.write_text(text)
        logger.success(
            "Wrote {} models and {} sources to {}", len(models), len(sources), args.out
        )
    else:
        sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
