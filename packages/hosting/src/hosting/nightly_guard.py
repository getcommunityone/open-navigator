"""Make the nightly rebuild safe: no protected model, no silent shrink (#1825).

Since the November 30, 2026 bronze drop, most models are protected: their bronze inputs are lossy or partial, and a
rebuild can empty or shrink a gold table that is correct now (``web_docs/docs/development/bronze-rebuild-plan-2026-11-30.md``).
The nightly step 4 used ``dbt build --select +meeting_browse ...``, whose leading ``+`` rebuilds every ancestor. This
module gives that step two checks:

    # 1. Before dbt runs: does the selection reach a protected model? (reads dbt's manifest.json, no warehouse)
    python -m hosting.nightly_guard check-selection \\
        --manifest dbt_project/target/manifest.json --select "+meeting_browse +event_decision"
    # Or, after ``dbt ls --selector nightly_safe --output name`` (#1825), check that expanded list:
    python -m hosting.nightly_guard check-selection \\
        --manifest dbt_project/target/manifest.json --models-file /tmp/nightly_safe_models.txt

    # 2. Row counts of the gold tables the selection builds, before and after the build
    python -m hosting.nightly_guard counts --manifest dbt_project/target/manifest.json \\
        --select "+meeting_browse +event_decision" --out before.json
    ... dbt build ...
    python -m hosting.nightly_guard counts ... --out after.json
    python -m hosting.nightly_guard compare before.json after.json --max-shrink 0.10

Exit codes: 0 safe; 2 the check couldn't run (no manifest, no protected list, no database URL); 3 the selection
reaches protected models; 4 a table shrank by more than ``--max-shrink`` or disappeared. Anything but 0 means: don't
publish (step 5).

**Where the protected list comes from.** Models tagged ``protected_after_drop`` in the manifest (the tag the issue's
contract names), plus any names in ``--protected-file`` (one model name per line, ``#`` comments allowed). When
neither gives a single name the check refuses to call the selection safe (exit 2): an empty list is a missing list,
not a clean bill.

Counts are exact ``count(*)`` on the local warehouse (``LOCAL_DATABASE_URL`` or ``OPEN_NAVIGATOR_DATABASE_URL``). It
never connects to Neon and never writes anything.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from loguru import logger

from hosting.nightly_inventory import _parse_select, _upstream

PROTECTED_TAG = "protected_after_drop"
COUNTED_SCHEMAS = ("gold",)
DEFAULT_MAX_SHRINK = 0.10

EXIT_OK = 0
EXIT_CANNOT_CHECK = 2
EXIT_PROTECTED = 3
EXIT_SHRANK = 4


def load_manifest(path: Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _models(manifest: Mapping) -> dict[str, dict]:
    return {uid: n for uid, n in manifest.get("nodes", {}).items() if n.get("resource_type") == "model"}


def read_protected_file(path: Path) -> set[str]:
    """Model names, one per line; blank lines and ``#`` comments are skipped. A Markdown list item (``- `name```) counts."""
    names = set()
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        name = line.split("#", 1)[0].strip().lstrip("-*").strip().strip("`").strip()
        if name:
            names.add(name)
    return names


def protected_models(manifest: Mapping, extra: Iterable[str] = (), tag: str = PROTECTED_TAG) -> set[str]:
    """Names of the models tagged ``tag`` in the manifest, plus ``extra``."""
    tagged = {
        n["name"]
        for n in _models(manifest).values()
        if tag in (n.get("tags") or []) or tag in ((n.get("config") or {}).get("tags") or [])
    }
    return tagged | set(extra)


def selected_models(manifest: Mapping, select: Sequence[str]) -> list[str]:
    """The model names a ``+model ...`` selection builds (each model and everything upstream of it)."""
    models = _models(manifest)
    return sorted(models[uid]["name"] for uid in _upstream(manifest, _parse_select(select)) if uid in models)


def protected_in_selection(selected: Iterable[str], protected: Iterable[str]) -> list[str]:
    return sorted(set(selected) & set(protected))


def read_models_file(path: Path) -> list[str]:
    """Model names from ``dbt ls --output name`` (one per line); blanks and ``#`` comments are skipped."""
    names: list[str] = []
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        name = line.split("#", 1)[0].strip()
        if name:
            names.append(name)
    return names


def counted_tables_for_names(
    manifest: Mapping, names: Sequence[str], schemas: Sequence[str] = COUNTED_SCHEMAS
) -> list[str]:
    """``schema.table`` for each named model that is a table/incremental in ``schemas`` (no upstream walk)."""
    by_name = {n["name"]: n for n in _models(manifest).values()}
    missing = [name for name in names if name not in by_name]
    if missing:
        raise KeyError(f"model(s) not in the manifest: {', '.join(missing)}")
    out = []
    for name in names:
        node = by_name[name]
        materialized = (node.get("config") or {}).get("materialized")
        if materialized not in ("table", "incremental"):
            continue
        if node.get("schema") not in schemas:
            continue
        out.append(f"{node['schema']}.{node.get('alias') or node['name']}")
    return sorted(set(out))


def counted_tables(manifest: Mapping, select: Sequence[str], schemas: Sequence[str] = COUNTED_SCHEMAS) -> list[str]:
    """``schema.table`` of each selected model that is materialized as a table in one of ``schemas``.

    Views are skipped: they hold no rows of their own, and an ephemeral model has no relation at all.
    Walks each ``+model`` root upstream (same as ``selected_models``)."""
    models = _models(manifest)
    names = [models[uid]["name"] for uid in _upstream(manifest, _parse_select(select)) if uid in models]
    return counted_tables_for_names(manifest, names, schemas)


@dataclass(frozen=True)
class Shrink:
    table: str
    before: int
    after: int | None  # None: the table is gone

    @property
    def share_lost(self) -> float:
        if self.after is None:
            return 1.0
        return (self.before - self.after) / self.before if self.before else 0.0

    def describe(self) -> str:
        if self.after is None:
            return f"{self.table}: {self.before:,} rows before, missing after"
        return f"{self.table}: {self.before:,} → {self.after:,} rows ({self.share_lost:.1%} fewer)"


def shrunk_tables(
    before: Mapping[str, int | None], after: Mapping[str, int | None], max_shrink: float = DEFAULT_MAX_SHRINK
) -> list[Shrink]:
    """Tables whose row count fell by more than ``max_shrink`` (a share, 0.10 = 10%), or that existed and now don't.

    A table that was missing or empty before can't shrink. A table new after the build is not a shrink."""
    out = []
    for table, b in sorted(before.items()):
        if not b:
            continue
        a = after.get(table)
        if a is None or (b - a) / b > max_shrink:
            out.append(Shrink(table, b, a))
    return out


def database_url() -> str | None:
    """The local warehouse only: counting Neon would compare the wrong copy."""
    for var in ("LOCAL_DATABASE_URL", "OPEN_NAVIGATOR_DATABASE_URL"):
        if os.environ.get(var):
            return os.environ[var]
    return None


def _quote(ident: str) -> str:
    return '"' + ident.replace('"', '""') + '"'


def count_rows(tables: Sequence[str], connect: Callable[[], object]) -> dict[str, int | None]:
    """Exact row counts; ``None`` for a table that doesn't exist. Read-only."""
    counts: dict[str, int | None] = {}
    conn = connect()
    try:
        cur = conn.cursor()
        for table in tables:
            schema, name = table.split(".", 1)
            cur.execute("SELECT to_regclass(%s) IS NOT NULL", (f"{_quote(schema)}.{_quote(name)}",))
            if not cur.fetchone()[0]:
                counts[table] = None
                continue
            cur.execute(f"SELECT count(*) FROM {_quote(schema)}.{_quote(name)}")
            counts[table] = int(cur.fetchone()[0])
    finally:
        conn.close()
    return counts


def _psycopg2_connect(url: str) -> Callable[[], object]:
    def connect():
        import psycopg2

        conn = psycopg2.connect(url)
        conn.set_session(readonly=True, autocommit=True)
        return conn

    return connect


def _select_arg(values: Sequence[str]) -> list[str]:
    return [v for value in values for v in value.split()]


def _resolve_selected_names(ns: argparse.Namespace, manifest: Mapping) -> list[str]:
    """Model names from ``--select`` (with upstream walk) or ``--models-file`` (exact list, no walk)."""
    if ns.models_file is not None and ns.select is not None:
        raise ValueError("pass --select or --models-file, not both")
    if ns.models_file is not None:
        names = read_models_file(ns.models_file)
        if not names:
            raise ValueError(f"no model names in {ns.models_file}")
        by_name = {n["name"] for n in _models(manifest).values()}
        missing = [name for name in names if name not in by_name]
        if missing:
            raise KeyError(f"model(s) not in the manifest: {', '.join(missing)}")
        return names
    if not ns.select:
        raise ValueError("pass --select or --models-file")
    return selected_models(manifest, _select_arg(ns.select))


def cmd_check_selection(ns: argparse.Namespace) -> int:
    if not ns.manifest.is_file():
        logger.error("No manifest at {}: run `dbt parse` first", ns.manifest)
        return EXIT_CANNOT_CHECK
    manifest = load_manifest(ns.manifest)
    extra = read_protected_file(ns.protected_file) if ns.protected_file else set()
    protected = protected_models(manifest, extra, ns.tag)
    if not protected:
        logger.error(
            "No protected list: no model is tagged {} and no --protected-file was given. Not calling this safe.", ns.tag
        )
        return EXIT_CANNOT_CHECK
    try:
        selected = _resolve_selected_names(ns, manifest)
    except (KeyError, ValueError) as err:
        logger.error("Can't read the selection: {}", err)
        return EXIT_CANNOT_CHECK
    hit = protected_in_selection(selected, protected)
    if hit:
        logger.error("The selection builds {} protected model(s): {}", len(hit), ", ".join(hit))
        print("\n".join(hit))
        return EXIT_PROTECTED
    logger.success("The selection builds {} models, none protected ({} on the list)", len(selected), len(protected))
    return EXIT_OK


def cmd_counts(ns: argparse.Namespace) -> int:
    if not ns.manifest.is_file():
        logger.error("No manifest at {}: run `dbt parse` first", ns.manifest)
        return EXIT_CANNOT_CHECK
    url = database_url()
    if not url:
        logger.error("Set LOCAL_DATABASE_URL (or OPEN_NAVIGATOR_DATABASE_URL) to the local warehouse")
        return EXIT_CANNOT_CHECK
    manifest = load_manifest(ns.manifest)
    try:
        names = _resolve_selected_names(ns, manifest)
        tables = counted_tables_for_names(manifest, names, tuple(ns.schema))
    except (KeyError, ValueError) as err:
        logger.error("Can't read the selection: {}", err)
        return EXIT_CANNOT_CHECK
    counts = count_rows(tables, _psycopg2_connect(url))
    ns.out.write_text(
        json.dumps({"counted_at": datetime.now(UTC).isoformat(), "counts": counts}, indent=1, sort_keys=True),
        encoding="utf-8",
    )
    logger.success("Counted {} tables into {}", len(counts), ns.out)
    return EXIT_OK


def _read_counts(path: Path) -> dict[str, int | None]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return dict(data.get("counts", data))


def cmd_compare(ns: argparse.Namespace) -> int:
    shrinks = shrunk_tables(_read_counts(ns.before), _read_counts(ns.after), ns.max_shrink)
    if shrinks:
        for s in shrinks:
            logger.error("Shrank: {}", s.describe())
        print("\n".join(s.describe() for s in shrinks))
        logger.error("{} table(s) shrank by more than {:.0%}: do not publish", len(shrinks), ns.max_shrink)
        return EXIT_SHRANK
    logger.success("No table shrank by more than {:.0%}", ns.max_shrink)
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Nightly rebuild guard: no protected model, no silent shrink (#1825)")
    sub = parser.add_subparsers(dest="command", required=True)

    def manifest_and_select(p: argparse.ArgumentParser) -> None:
        p.add_argument("--manifest", type=Path, default=Path("dbt_project/target/manifest.json"))
        p.add_argument(
            "--select",
            nargs="+",
            help='The nightly +model selection, e.g. "+meeting_browse" (walks upstream)',
        )
        p.add_argument(
            "--models-file",
            type=Path,
            help="Exact model names (one per line), e.g. from `dbt ls --selector nightly_safe --output name`",
        )

    p = sub.add_parser("check-selection", help="Fail when the selection reaches a protected model")
    manifest_and_select(p)
    p.add_argument("--tag", default=PROTECTED_TAG)
    p.add_argument("--protected-file", type=Path, help="Extra protected model names, one per line")
    p.set_defaults(func=cmd_check_selection)

    p = sub.add_parser("counts", help="Exact row counts of the gold tables the selection builds")
    manifest_and_select(p)
    p.add_argument("--schema", nargs="+", default=list(COUNTED_SCHEMAS))
    p.add_argument("--out", type=Path, required=True)
    p.set_defaults(func=cmd_counts)

    p = sub.add_parser("compare", help="Fail when a table shrank by more than --max-shrink")
    p.add_argument("before", type=Path)
    p.add_argument("after", type=Path)
    p.add_argument("--max-shrink", type=float, default=DEFAULT_MAX_SHRINK, help="A share: 0.10 = 10%%")
    p.set_defaults(func=cmd_compare)

    ns = parser.parse_args(argv)
    return ns.func(ns)


if __name__ == "__main__":
    sys.exit(main())
