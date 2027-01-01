"""Build an open data release from reviewed CSV files (#5964).

    python -m hosting.open_data.build_release --source data --out releases/v2026.12 --version v2026.12
    ... --tables us_local_jurisdictions_portals us_local_governing_bodies    # only these tables

Reads one ``<table>.csv`` per table and writes Parquet, CSV, JSON Schema, a manifest and the Hugging Face and Kaggle
files, then runs the release check. It never uploads: a person does that after reading the result.
"""

from __future__ import annotations

import argparse
import csv
import json
import shutil
import sys
from pathlib import Path
from string import Template

import pyarrow as pa
import pyarrow.csv as pacsv
import pyarrow.parquet as pq
from loguru import logger
from pydantic import ValidationError

from .tables import (
    BODIES,
    DATA_LICENSE,
    JURISDICTIONS,
    TABLES,
    VERSION,
    Table,
    arrow_schema,
    json_schema,
    pick_tables,
)
from .validate_release import main as validate_main
from .validate_release import sha256

ROWS_PER_SHARD = 250_000
TEMPLATES = Path(__file__).parent / "templates"
# The pages say which tables they describe, so each set of tables we release has pages written for it.
PAGES = {
    frozenset(TABLES): TEMPLATES,
    frozenset({JURISDICTIONS, BODIES}): TEMPLATES / "places",
}


class BuildError(ValueError):
    """The source files can't make a release."""


def read_source(table: Table, folder: Path) -> pa.Table:
    """Read a CSV as text, so a leading zero in a FIPS code survives, and type it through the table's model."""
    path = folder / f"{table.name}.csv"
    if not path.is_file():
        raise BuildError(f"{path} is missing")
    rows, problems = [], []
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        unknown = set(reader.fieldnames or []) - set(table.columns)
        if unknown:
            raise BuildError(f"{path.name} has columns that are not in the schema: {sorted(map(str, unknown))}")
        for line, raw in enumerate(reader, start=2):
            try:
                if None in raw:
                    raise BuildError("more values than columns")
                filled = {k: v for k, v in raw.items() if v and v.strip()}
                rows.append(table.model.model_validate(filled).model_dump())
            except ValidationError as err:
                problems += [
                    f"{path.name} row {line}: {'.'.join(map(str, e['loc'])) or 'row'}: {e['msg']}" for e in err.errors()
                ]
            except BuildError as err:
                problems.append(f"{path.name} row {line}: {err}")
    if problems:
        more = f"\n... and {len(problems) - 20} more" if len(problems) > 20 else ""
        raise BuildError("\n".join(problems[:20]) + more)
    rows.sort(key=lambda r: r[table.primary_key])
    return pa.Table.from_pylist(rows, schema=arrow_schema(table))


def write_table(table: Table, data: pa.Table, out: Path) -> list[Path]:
    folder = out / "parquet" / table.name
    folder.mkdir(parents=True)
    count = max(1, -(-data.num_rows // ROWS_PER_SHARD))
    paths = []
    for i in range(count):
        path = folder / f"{table.name}-{i:05d}-of-{count:05d}.parquet"
        pq.write_table(data.slice(i * ROWS_PER_SHARD, ROWS_PER_SHARD), path, compression="zstd")
        paths.append(path)
    path = out / "csv" / f"{table.name}.csv"
    path.parent.mkdir(exist_ok=True)
    pacsv.write_csv(data, path)
    return [*paths, path]


def column_tables(picked: list[Table]) -> str:
    """The card's schema section, written from the dbt schema so the two can't disagree."""
    out = []
    for table in picked:
        kinds = {f.name: f.type for f in arrow_schema(table)}
        out += [f"\n<details>\n<summary><code>{table.name}</code></summary>\n", "| Column | Type | What it is |", "|---|---|---|"]
        for c in table.columns:
            note = " **Primary key.**" if c == table.primary_key else ""
            if c in table.foreign_keys:
                parent, key = table.foreign_keys[c]
                note = f" Foreign key to `{parent}.{key}`."
            if not table.fields[c]["required"]:
                note += " May be empty."
            out.append(f"| `{c}` | {kinds[c]} | {table.fields[c]['description']}{note} |")
        out.append("\n</details>")
    return "\n".join(out)


def coverage_table(tables: dict[str, pa.Table]) -> str:
    """Real row, government and state counts for this release: nothing in the card is typed by hand."""
    out = ["| Table | Rows | Governments | States and territories |", "|---|---|---|---|"]
    for name, data in tables.items():
        places, states = (len(data.column(c).unique()) for c in ("jurisdiction_id", "state_code"))
        out.append(f"| `{name}` | {data.num_rows:,} | {places:,} | {states} |")
    return "\n".join(out)


def build(source: Path, out: Path, version: str, names: list[str] | None = None) -> Path:
    try:
        picked = pick_tables(names or TABLES)
    except ValueError as err:
        raise BuildError(str(err)) from err
    pages = PAGES.get(frozenset(t.name for t in picked))
    if pages is None:
        raise BuildError("no pages are written for this set of tables: add them to templates/ and to PAGES")
    if not VERSION.match(version):
        raise BuildError(f"version {version!r} is not like v2026.12")
    if out.exists():
        raise BuildError(f"{out} already exists: a published version never changes, so use a new one")
    tables = {t.name: read_source(t, source) for t in picked}  # every file is read before any is written
    out.mkdir(parents=True)
    files = [p for t in picked for p in write_table(t, tables[t.name], out)]
    (out / "schema").mkdir()
    for table in picked:
        (out / "schema" / f"{table.name}.schema.json").write_text(json.dumps(json_schema(table), indent=2) + "\n")
    manifest = {
        "version": version,
        "license": DATA_LICENSE,
        "contains_transcripts": False,
        "tables": [t.name for t in picked],
        "rows": {name: data.num_rows for name, data in tables.items()},
        "files": {p.relative_to(out).as_posix(): sha256(p) for p in files},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")

    values = {"version": version, "coverage": coverage_table(tables), "columns": column_tables(picked)}
    (out / "huggingface").mkdir()
    card = Template((pages / "huggingface" / "README.md").read_text()).substitute(values)
    (out / "huggingface" / "README.md").write_text(card)
    shutil.copytree(pages / "kaggle", out / "kaggle")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build an open data release from reviewed CSV files.")
    parser.add_argument("--source", type=Path, required=True, help="folder with one <table>.csv per table")
    parser.add_argument("--out", type=Path, required=True, help="new release folder")
    parser.add_argument("--version", required=True, help="for example v2026.12, or v2026.12.1 for a correction")
    parser.add_argument("--tables", nargs="+", choices=list(TABLES), help="release only these tables (default: all)")
    args = parser.parse_args(argv)
    try:
        build(args.source, args.out, args.version, args.tables)
    except BuildError as err:
        logger.error("{}", err)
        return 1
    logger.success("Built {}", args.out)
    return validate_main([str(args.out)])


if __name__ == "__main__":
    sys.exit(main())
