"""The incremental grant tables give the same rows as a build from scratch (#4054).

Runs the real dbt models on a throwaway Postgres cluster this test creates in a temporary folder, with made-up filings.
It never reads a database URL from the environment, so it can't reach the warehouse. Skipped when the Postgres server
programs or dbt are not installed.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

psycopg2 = pytest.importorskip("psycopg2")

REPO = Path(__file__).resolve().parents[3]
DBT_PROJECT = REPO / "dbt_project"
PG_BIN = next((p for p in sorted(Path("/usr/lib/postgresql").glob("*/bin"), reverse=True) if (p / "initdb").exists()), None)


def _find_dbt() -> str | None:
    for c in (
        os.environ.get("DBT_BIN"),
        DBT_PROJECT / ".venv_dbt/bin/dbt",
        Path.home() / "projects/open-navigator/dbt_project/.venv_dbt/bin/dbt",
    ):
        if c and Path(c).exists():
            return str(c)
    return shutil.which("dbt")


DBT = _find_dbt()
PACKAGES = next(
    (p for p in (DBT_PROJECT / "dbt_packages", Path.home() / "projects/open-navigator/dbt_project/dbt_packages")
     if (p / "dbt_utils").exists()),
    None,
)
pytestmark = pytest.mark.skipif(
    not (PG_BIN and DBT and PACKAGES) or os.geteuid() == 0, reason="needs Postgres server programs, dbt and dbt_utils"
)

MODELS = [
    "staging/stg_grants_gt990__schedule_i.sql",
    "staging/stg_grants_gt990pf__grants.sql",
    "intermediate/int_grants__source_line.sql",
    "intermediate/int_grants__filing.sql",
    "intermediate/int_grants__line.sql",
    "marts/grant.sql",
    "marts/patient_assistance_grant.sql",
]

PROJECT_YML = """
name: grants_test
version: '1.0'
profile: grants_test
model-paths: [models]
seed-paths: [seeds]
macro-paths: [macros]
packages-install-path: dbt_packages
on-run-start: ["create extension if not exists pg_trgm"]
on-run-end: ["{{ ensure_declared_foreign_keys() }}"]
models:
  grants_test:
    staging: {+schema: staging}
    intermediate: {+schema: intermediate}
    marts: {+schema: gold}
seeds:
  grants_test: {+schema: seeds}
"""

SOURCES_YML = """
version: 2
sources:
  - name: bronze
    schema: bronze
    tables:
      - name: bronze_grants_gt990_schedule_i
      - name: bronze_990pf_grants
      - name: org
"""

# Stand-ins for the two organization marts, and for company_grant with its real foreign key to grant.
MDM_ORG = """{{ config(materialized='table', indexes=[{'columns': ['master_org_id'], 'unique': true}]) }}
select master_org_id, state_code, city_norm from {{ source('bronze', 'org') }}"""
MDM_NP = """{{ config(materialized='table') }}
select ein, master_org_id from {{ source('bronze', 'org') }}"""
COMPANY_GRANT = """{{ config(materialized='table') }}
select grant_id from {{ ref('grant') }}"""
COMPANY_GRANT_YML = """
version: 2
models:
  - name: company_grant
    config: {contract: {enforced: true}}
    constraints:
      - {type: foreign_key, columns: [grant_id], to: ref('grant'), to_columns: [grant_id]}
    columns:
      - {name: grant_id, data_type: text}
"""

DDL = """
create schema bronze;
create table bronze.org (ein text, master_org_id text, state_code text, city_norm text);
create table bronze.bronze_grants_gt990_schedule_i (
    id serial primary key, grantor_ein varchar(20) not null, tax_year integer, grantor_name text, grantee_name text,
    grantee_ein varchar(20), grantee_city text, grantee_state_code varchar(2), grantee_zip varchar(10), irc_section text,
    cash_grant_amount bigint, noncash_assistance_amount bigint, valuation_method text, noncash_description text,
    purpose text, source_url text, loaded_at timestamp default now());
create table bronze.bronze_990pf_grants (
    id bigserial primary key, filerein text, filername1 text, filername2 text, filesha256 text, sigocaffrfaco text,
    sigocpyamoun text, sigocpypogoc text, sigocpyrbnbn1 text, sigocpyrbnbn2 text, sigocpyrfaal1 text, sigocpyrfaal2 text,
    sigocpyrfaci text, sigocpyrfapc text, sigocpyrfapo text, sigocpyrfsta text, sigocpyrpnam text, sigocpyrrela text,
    taxperbegin text, taxperend text, taxyear integer not null, url text, source_file text, loaded_at timestamp default now());
"""


class Cluster:
    def __init__(self, root: Path):
        self.root, self.data, self.port = root, root / "data", 55432 + os.getpid() % 5000
        self.sock = root / "s"
        self.sock.mkdir()
        self.env = {k: v for k, v in os.environ.items() if not k.startswith("PG") and "DATABASE_URL" not in k and "DSN" not in k}
        subprocess.run([PG_BIN / "initdb", "-D", self.data, "-U", "t", "-A", "trust", "-E", "UTF8"], check=True,
                       capture_output=True, env=self.env)
        subprocess.run([PG_BIN / "pg_ctl", "-D", self.data, "-w", "-l", root / "log", "-o",
                        f"-p {self.port} -k {self.sock} -c listen_addresses=127.0.0.1 -c fsync=off", "start"],
                       check=True, capture_output=True, env=self.env)

    def stop(self):
        subprocess.run([PG_BIN / "pg_ctl", "-D", self.data, "-m", "immediate", "stop"], check=False, capture_output=True,
                       env=self.env)

    def sql(self, db: str, q: str, args=None, fetch: bool = False):
        conn = psycopg2.connect(host="127.0.0.1", port=self.port, user="t", dbname=db)
        conn.autocommit = True
        try:
            with conn.cursor() as cur:
                cur.execute(q, args)
                return cur.fetchall() if fetch else None
        finally:
            conn.close()


class Project:
    def __init__(self, cluster: Cluster, root: Path):
        self.c, self.p, self.n = cluster, root / "project", 0
        for sub in ("models/staging", "models/intermediate", "models/marts", "seeds"):
            (self.p / sub).mkdir(parents=True)
        (self.p / "dbt_project.yml").write_text(PROJECT_YML)
        for m in MODELS:
            shutil.copy(DBT_PROJECT / "models" / m, self.p / "models" / m)
        shutil.copy(DBT_PROJECT / "models/marts/_schema_grant.yml", self.p / "models/marts/")
        shutil.copytree(DBT_PROJECT / "macros", self.p / "macros")
        shutil.copytree(PACKAGES / "dbt_utils", self.p / "dbt_packages/dbt_utils")
        self.seed = self.p / "seeds/patient_assistance_pattern.csv"
        shutil.copy(DBT_PROJECT / "seeds/patient_assistance_pattern.csv", self.seed)
        (self.p / "models/sources.yml").write_text(SOURCES_YML)
        (self.p / "models/marts/mdm_organization.sql").write_text(MDM_ORG)
        (self.p / "models/marts/mdm_organization_nonprofit.sql").write_text(MDM_NP)
        (self.p / "models/marts/company_grant.sql").write_text(COMPANY_GRANT)
        (self.p / "models/marts/company_grant.yml").write_text(COMPANY_GRANT_YML)

    def new_db(self) -> str:
        self.n += 1
        db = f"g{self.n}"
        self.c.sql("postgres", f"create database {db}")
        self.c.sql(db, DDL)
        return db

    def load(self, db: str, si, pf, orgs):
        """Clear and reload all of bronze, as the real loaders do, so every row gets a new id and load time."""
        self.c.sql(db, "truncate bronze.org, bronze.bronze_grants_gt990_schedule_i, bronze.bronze_990pf_grants")
        for o in orgs:
            self.c.sql(db, "insert into bronze.org values (%s,%s,%s,%s)", o)
        for ein, year, name, grantee, gein, amount, purpose, url in si:
            self.c.sql(db, """insert into bronze.bronze_grants_gt990_schedule_i
                (grantor_ein, tax_year, grantor_name, grantee_name, grantee_ein, cash_grant_amount, purpose, source_url)
                values (%s,%s,%s,%s,%s,%s,%s,%s)""", (ein, year, name, grantee, gein, amount, purpose, url))
        for ein, year, name, grantee, amount, purpose, url in pf:
            self.c.sql(db, """insert into bronze.bronze_990pf_grants
                (filerein, taxyear, filername1, sigocpyrbnbn1, sigocpyamoun, sigocpypogoc, url)
                values (%s,%s,%s,%s,%s,%s,%s)""", (ein, year, name, grantee, amount, purpose, url))

    def build(self, db: str, ok: bool = True, share: float = 0.9) -> str:
        (self.p / "profiles.yml").write_text(
            "grants_test:\n  target: dev\n  outputs:\n    dev: {type: postgres, host: 127.0.0.1, "
            f"port: {self.c.port}, user: t, password: t, dbname: {db}, schema: public, threads: 1}}\n")
        # its own lock file, so the test never waits for (or holds) the warehouse build lock
        env = {**self.c.env, "DBT_BUILD_LOCK": str(self.p / "lock"), "DBT_SEND_ANONYMOUS_USAGE_STATS": "false"}
        r = subprocess.run([DBT, "build", "--project-dir", self.p, "--profiles-dir", self.p, "--vars",
                            f"{{grant_max_removed_share: {share}}}", "--exclude", "resource_type:test"],
                           check=False, capture_output=True, text=True, env=env, cwd=self.p)
        assert (r.returncode == 0) is ok, r.stdout[-4000:] + r.stderr[-1000:]
        return r.stdout

    def rows(self, db: str) -> dict[str, list]:
        line = [c for (c,) in self.c.sql(db, """select column_name from information_schema.columns
            where table_schema='intermediate' and table_name='int_grants__line' order by 1""", fetch=True)]
        grant = [c for (c,) in self.c.sql(db, """select column_name from information_schema.columns
            where table_schema='gold' and table_name='grant' and column_name <> 'dbt_loaded_at' order by 1""", fetch=True)]
        return {
            "line": self.c.sql(db, f"select {','.join(line)} from intermediate.int_grants__line order by grant_id", fetch=True),
            "grant": self.c.sql(db, f'select {",".join(grant)} from gold."grant" order by grant_id', fetch=True),
            "company": self.c.sql(db, "select grant_id from gold.company_grant order by 1", fetch=True),
            "patient": self.c.sql(db, "select grant_id, amount from gold.patient_assistance_grant order by 1", fetch=True),
        }


A, B, C, D, PF = "100000001", "100000002", "100000003", "100000004", "200000001"


def url(oid: str) -> str:
    return f"https://example.org/{oid}_public.xml"


SI = [
    (A, 2022, "ALPHA FUND", "FOOD BANK", C, 100, "FOOD", url("202300000000000001")),
    (A, 2022, "ALPHA FUND", "FOOD BANK", C, 100, "FOOD", url("202300000000000001")),  # identical line: one grant
    (A, 2022, "ALPHA FUND", "SHELTER", None, 200, "HOUSING", url("202300000000000001")),
    (A, 2023, "ALPHA FUND", "LIBRARY", D, 300, "BOOKS", url("202400000000000002")),
    (B, 2022, "BETA TRUST", "CLINIC", D, 400, "HEALTH", url("202300000000000003")),
    (B, 2023, "BETA TRUST", "CLINIC", D, 500, "HEALTH", None),  # no object id
    ("999999999", 2022, "NO MASTER ORG", "CLINIC", D, 600, "HEALTH", url("202300000000000004")),
]
PFG = [
    (PF, 2022, "GAMMA FOUNDATION", "MUSEUM", "700", "ART", url("202300000000000005")),
    (PF, 2022, "GAMMA FOUNDATION", "GAMMA FOUNDATION", "800", "TRANSFER", url("202300000000000005")),  # same charity
]
ORGS = [(A, "org-a", "AL", "mobile"), (B, "org-b", "GA", "atlanta"), (C, "org-c", "AL", "mobile"),
        (D, "org-d", "TX", "austin"), (PF, "org-pf", "OH", "toledo")]


@pytest.fixture(scope="module")
def project(tmp_path_factory):
    root = tmp_path_factory.mktemp("pg")
    cluster = Cluster(root)
    try:
        yield Project(cluster, root)
    finally:
        cluster.stop()


def check(p: Project, db: str, si, pf, orgs):
    """Reload bronze, run incrementally, and compare with the same bronze built from scratch in a new database."""
    p.load(db, si, pf, orgs)
    p.build(db)
    fresh = p.new_db()
    p.load(fresh, si, pf, orgs)
    p.build(fresh)
    got, want = p.rows(db), p.rows(fresh)
    for t in want:
        assert got[t] == want[t], t
    return got


def written(p: Project, db: str) -> set:
    """Identifies each stored row version, so a rewritten row shows up as a new one."""
    q = 'select \'g\', ctid::text, xmin::text, grant_id from gold."grant" union all ' \
        "select 'l', ctid::text, xmin::text, grant_id from intermediate.int_grants__line"
    return set(p.c.sql(db, q, fetch=True))


def test_incremental_matches_a_build_from_scratch(project):
    p, db = project, project.new_db()
    first = check(p, db, SI, PFG, ORGS)
    assert len(first["line"]) == 8 and len(first["grant"]) == 6  # one duplicate, one without an org, one same-charity

    # a reload of the same files writes nothing, although every bronze row is new
    before = written(p, db)
    check(p, db, SI, PFG, ORGS)
    assert written(p, db) == before

    # a new filing, an amended filing, a filing that is gone and a filing with a changed line
    si = [r for r in SI if r[7] != url("202300000000000003")]                                        # B 2022 is gone
    si += [(A, 2023, "ALPHA FUND", "LIBRARY", D, 350, "BOOKS", url("202400000000000009"))]           # A 2023 amended
    si += [(B, 2021, "BETA TRUST", "SCHOOL", C, 50, "ART", url("202200000000000006"))]               # new
    si = [(*r[:5], 250, *r[6:]) if r[3] == "SHELTER" else r for r in si]                             # A 2022 changed
    got = check(p, db, si, PFG, ORGS)
    assert len(got["grant"]) == 6

    # organizations: one moves, one gains a record, one grantee's record changes, one grantor loses its record
    orgs = [(A, "org-a", "MS", "jackson"), (C, "org-c2", "AL", "mobile"), (D, "org-d", "TX", "austin"),
            (PF, "org-pf", "OH", "toledo"), ("999999999", "org-n", "NY", "troy")]
    got = check(p, db, si, PFG, orgs)
    assert len(got["grant"]) == 5

    # a new patient assistance pattern moves a grant out of `grant`
    text = p.seed.read_text()
    header = text.splitlines()[0].split(",")
    new = {"pattern_id": "9001", "field": "grantee", "pattern": "patient museum"}
    p.seed.write_text(text.rstrip("\n") + "\n" + ",".join(new.get(h, "") for h in header) + "\n")
    pf = [(*PFG[0][:3], "PATIENT MUSEUM", *PFG[0][4:]), PFG[1]]
    got = check(p, db, si, pf, orgs)
    assert len(got["patient"]) == 1 and len(got["grant"]) == 4
    p.seed.write_text(text)
    got = check(p, db, si, pf, orgs)
    assert len(got["patient"]) == 0 and len(got["grant"]) == 5

    keys = p.c.sql(db, """select contype::text, count(*) from pg_constraint
        where conrelid = 'gold."grant"'::regclass and contype in ('p', 'f') group by 1""", fetch=True)
    assert dict(keys)["p"] == 1 and dict(keys)["f"] >= 1
    (indexes,), = p.c.sql(db, """select count(*) from pg_index where indrelid = 'gold."grant"'::regclass""", fetch=True)
    assert indexes == 8  # seven declared and the primary key


def test_a_half_empty_load_changes_nothing(project):
    p, db = project, project.new_db()
    p.load(db, SI, PFG, ORGS)
    p.build(db)
    before = written(p, db)

    p.load(db, SI[:3], [], ORGS)
    out = p.build(db, ok=False, share=0.10)
    assert "filings are gone from bronze" in out
    assert written(p, db) == before

    p.load(db, SI, PFG, ORGS[:1])
    out = p.build(db, ok=False, share=0.10)
    assert "this run would remove" in out
    assert written(p, db) == before
