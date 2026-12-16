"""Loading a new IRS nonprofit list updates, adds and dates rows, and keeps every one already loaded (#3789)."""

from __future__ import annotations

import csv
import uuid
from datetime import date

import psycopg2
import pytest
from ingestion.irs import bmf_refresh as r

pytestmark = pytest.mark.db

MAY, NOV, DEC = date(2026, 5, 5), date(2026, 11, 9), date(2026, 12, 7)


def write_list(folder, orgs):
    """One organization per (ein, name, overrides), spread over the four files."""
    folder.mkdir(parents=True, exist_ok=True)
    for i, region in enumerate(r.REGIONS):
        with (folder / region).open("w", encoding="latin-1", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(r.COLUMNS))
            w.writeheader()
            for ein, name, extra in orgs[i::4]:
                w.writerow({"EIN": ein, "NAME": name, "STATE": "AL", **extra})
    return folder


def orgs(*eins, **extra):
    return [(e, f"ORG {e}", dict(extra)) for e in eins]


@pytest.fixture()
def conn(seeded_db):
    """A new, empty database per test, with the table as it stood before lists were dated."""
    name = f"irs_{uuid.uuid4().hex[:10]}"
    admin = psycopg2.connect(seeded_db)
    admin.autocommit = True
    with admin.cursor() as cur:
        cur.execute(f"CREATE DATABASE {name}")
    admin.close()
    c = psycopg2.connect(seeded_db.replace("/postgres?", f"/{name}?"))
    with c, c.cursor() as cur:
        cols = ", ".join(f"{n} {t}" for n, t in r.COLUMNS.values() if n != "ein")
        cur.execute("CREATE SCHEMA bronze")
        cur.execute(
            f"CREATE TABLE bronze.bronze_organizations_nonprofits_irs (id serial PRIMARY KEY, ein text UNIQUE, {cols},"
            " loaded_at timestamp DEFAULT '2026-12-02')"
        )
        for e in ("000000001", "000000002", "000000003", "000000004"):
            cur.execute(
                "INSERT INTO bronze.bronze_organizations_nonprofits_irs (ein, name, street, ruling) VALUES (%s,%s,%s,%s)",
                (e, f"OLD {e}", "1 OLD ST", "195001"),
            )
    yield c
    c.close()


def rows(conn):
    with conn, conn.cursor() as cur:
        cur.execute("SELECT ein, id, name, street, asset_amt, irs_list_date FROM bronze.bronze_organizations_nonprofits_irs")
        return {x[0]: x[1:] for x in cur.fetchall()}


def test_updates_adds_and_keeps_an_organization_that_left(conn, tmp_path):
    new = orgs("000000001", "000000002", "000000003", "000000005", "000000006", STREET="2 NEW ST", ASSET_AMT="1500")
    result = r.load(conn, write_list(tmp_path / "x", new), DEC)
    assert result == {"listed": 5, "added": 2, "kept_but_not_listed": 1}
    got = rows(conn)
    assert len(got) == 6
    assert got["000000001"] == (1, "ORG 000000001", "2 NEW ST", 1500, DEC)  # same id, street updated too
    assert got["000000005"][4] == DEC
    assert got["000000004"] == (4, "OLD 000000004", "1 OLD ST", None, None)  # left the list: untouched


def test_a_blank_in_the_new_list_clears_the_old_value(conn, tmp_path):
    r.load(conn, write_list(tmp_path / "x", orgs("000000001", "000000002", "000000003", "000000004")), DEC)
    assert rows(conn)["000000001"][2] is None


def test_the_size_check_compares_with_the_last_list_not_every_row(conn, tmp_path):
    r.load(conn, write_list(tmp_path / "a", orgs(*[f"1{i:08d}" for i in range(40)])), NOV)
    # 44 rows in the table, 40 on the last list: 39 is a fall of 2.5%, so it loads.
    r.load(conn, write_list(tmp_path / "b", orgs(*[f"1{i:08d}" for i in range(39)])), DEC)
    assert sum(v[4] == DEC for v in rows(conn).values()) == 39


@pytest.mark.parametrize("bad", ["shrunk", "older", "twice"])
def test_a_bad_list_changes_nothing(conn, tmp_path, bad):
    r.load(conn, write_list(tmp_path / "a", orgs(*[f"1{i:08d}" for i in range(40)])), NOV)
    before = rows(conn)
    eins, when = [f"1{i:08d}" for i in range(40)], DEC
    if bad == "shrunk":
        eins = eins[:30]
    elif bad == "older":
        when = MAY
    else:
        eins.append(eins[0])
    with pytest.raises(r.BadList):
        r.load(conn, write_list(tmp_path / "b", orgs(*eins)), when)
    assert rows(conn) == before
