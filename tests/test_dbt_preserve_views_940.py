"""#940: rebuilding a dbt table preserves dependent public serving views and dbt view models."""

from __future__ import annotations

import os
import re
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
PRESERVE_SQL = ROOT / "dbt_project" / "macros" / "preserve_dependent_views.sql"
SWAP_GUARD_SQL = ROOT / "dbt_project" / "macros" / "swap_guard.sql"
PUBLISH_SQL = ROOT / "dbt_project" / "macros" / "publish_public_serving.sql"


def _extract_macro_body(path: Path, macro_name: str) -> str:
    text = path.read_text(encoding="utf-8")
    m = re.search(
        rf"\{{%-?\s*macro\s+{re.escape(macro_name)}\([^)]*\)\s*-?%\}}(.*?)\{{%-?\s*endmacro\s*-?%\}}",
        text,
        re.DOTALL,
    )
    assert m, f"macro {macro_name} not found in {path}"
    body = m.group(1)
    # Strip Jinja comments {# ... #}
    return re.sub(r"\{#.*?#\}", "", body, flags=re.DOTALL)


def _render_preserve_macro(macro_name: str, schema: str, name: str) -> str:
    """Render capture_dependent_views_sql / rebind_dependent_views_sql with Jinja2."""
    jinja2 = pytest.importorskip("jinja2")
    body = _extract_macro_body(PRESERVE_SQL, macro_name)
    tmpl = jinja2.Template(body)
    return tmpl.render(target_schema=schema, target_name=name)


# --------------------------------------------------------------------------- static / unit checks (always run in CI)
def test_rename_relation_captures_on_backup_and_rebinds_on_swap_in():
    jinja2 = pytest.importorskip("jinja2")
    body = _extract_macro_body(SWAP_GUARD_SQL, "postgres__rename_relation")
    assert "__dbt_backup" in body
    assert "__dbt_tmp" in body
    assert "capture_dependent_views_sql" in body
    assert "rebind_dependent_views_sql" in body
    # Capture first; then, in the retry loop, swap_guard's lock_timeout, the outermost-first view pre-lock and the
    # rename; then the rebind (#940, #2345).
    assert body.index("capture_dependent_views_sql") < body.index("swap_guard.lock_timeout")
    assert body.index("swap_guard.lock_timeout") < body.index("dep_depth desc") < body.index("rename_sql }}")
    assert body.index("rename_sql }}") < body.index("rebind_dependent_views_sql")
    # A busy lock retries (rolled-back subtransaction, pause) instead of failing the build (#2345).
    assert "exception when lock_not_available or deadlock_detected then" in body
    assert "pg_sleep(" in body and "max_attempts" in body

    # Render postgres__rename_relation with normal and >51 / >54-char truncated identifiers.
    body_no_call = re.sub(r"\{%-?\s*call\s+statement\([^)]*\)\s*-?%\}", "", body)
    body_no_call = re.sub(r"\{%-?\s*endcall\s*-?%\}", "", body_no_call)
    tmpl = jinja2.Template(body_no_call)

    class _Rel:
        def __init__(self, schema: str, identifier: str):
            self.schema = schema
            self.identifier = identifier

        def relation_max_name_length(self) -> int:
            return 63

        def render(self) -> str:
            return f'"{self.schema}"."{self.identifier}"'

    class _Adapter:
        def quote_as_configured(self, ident: str, _kind: str) -> str:
            return f'"{ident}"'

    def _render(f_name: str, t_name: str) -> str:
        return tmpl.render(
            from_relation=_Rel("gold", f_name),
            to_relation=_Rel("gold", t_name),
            adapter=_Adapter(),
            var=lambda _name, default=None: default,
            capture_dependent_views_sql=lambda s, n: f"-- CAPTURE {s}.{n}",
            rebind_dependent_views_sql=lambda s, n: f"-- REBIND {s}.{n}",
        )

    # Normal length
    assert "-- CAPTURE gold.event" in _render("event", "event__dbt_backup")
    assert "-- REBIND gold.event" in _render("event__dbt_tmp", "event")
    # 54-char name (e.g. dq_jurisdiction_mapping_summary_by_acs_population_tier) truncates backup to [:51]
    n54 = "a" * 54
    assert f"-- CAPTURE gold.{n54}" in _render(n54, n54[:51] + "__dbt_backup")
    assert f"-- REBIND gold.{n54}" in _render(n54 + "__dbt_tmp", n54)
    # 58-char name truncates both backup ([:51]) and tmp ([:54])
    n58 = "b" * 58
    assert f"-- CAPTURE gold.{n58}" in _render(n58, n58[:51] + "__dbt_backup")
    assert f"-- REBIND gold.{n58}" in _render(n58[:54] + "__dbt_tmp", n58)
    # Plain non-swap rename runs neither capture nor rebind
    plain = _render("foo", "bar")
    assert "-- CAPTURE" not in plain and "-- REBIND" not in plain


def test_capture_and_rebind_sql_render_and_propagate_lock_timeouts():
    cap = _render_preserve_macro("capture_dependent_views_sql", "gold", "event")
    reb = _render_preserve_macro("rebind_dependent_views_sql", "gold", "event")
    assert "pg_catalog.pg_get_viewdef" in cap
    assert "d.refclassid = 'pg_catalog.pg_class'::regclass" in cap
    assert "d.classid = 'pg_catalog.pg_rewrite'::regclass" in cap
    assert "dep_depth asc" in reb   # innermost-first rebind (the outermost-first pre-lock is in the rename, #2345)
    assert "when lock_not_available or query_canceled or deadlock_detected then" in reb


def test_publish_public_serving_uses_atomic_create_or_replace_for_views():
    text = PUBLISH_SQL.read_text(encoding="utf-8")
    # Must no longer unconditionally drop projection views before recreating them outside a DO block
    assert "elif name in projections and kind" not in text
    assert "when invalid_table_definition then" in text


# --------------------------------------------------------------------------- live Postgres integration tests
def _pg_connect():
    psycopg2 = pytest.importorskip("psycopg2")
    url = (os.getenv("OPEN_NAVIGATOR_DATABASE_URL") or "").strip()
    if not url:
        env_file = ROOT / ".env"
        if env_file.is_file():
            for line in env_file.read_text(encoding="utf-8").splitlines():
                if line.startswith("OPEN_NAVIGATOR_DATABASE_URL="):
                    url = line.split("=", 1)[1].strip().strip('"').strip("'")
                    break
    if not url:
        pytest.skip("No local Postgres URL configured")
    try:
        conn = psycopg2.connect(url, connect_timeout=3)
    except psycopg2.Error as exc:
        pytest.skip(f"Local Postgres unreachable: {exc}")
    conn.autocommit = False
    return conn


@pytest.fixture()
def scratch_schema():
    schema = f"_test_preserve_views_940_{os.getpid()}"
    conn = _pg_connect()
    try:
        with conn.cursor() as cur:
            cur.execute(f"drop schema if exists {schema} cascade")
            cur.execute(f"create schema {schema}")
        conn.commit()
        yield schema
    finally:
        conn.rollback()
        with conn.cursor() as cur:
            cur.execute(f"drop schema if exists {schema} cascade")
        conn.commit()
        conn.close()


class _Rel:
    def __init__(self, schema: str, identifier: str):
        self.schema = schema
        self.identifier = identifier

    def relation_max_name_length(self) -> int:
        return 63

    def render(self) -> str:
        return f'"{self.schema}"."{self.identifier}"'


class _Adapter:
    def quote_as_configured(self, ident: str, _kind: str) -> str:
        return f'"{ident}"'


def _render_rename(schema: str, from_name: str, to_name: str, max_attempts: int) -> str:
    """postgres__rename_relation's SQL, rendered with the real capture/rebind macros."""
    jinja2 = pytest.importorskip("jinja2")
    body = _extract_macro_body(SWAP_GUARD_SQL, "postgres__rename_relation")
    body = re.sub(r"\{%-?\s*call\s+statement\([^)]*\)\s*-?%\}", "", body)
    body = re.sub(r"\{%-?\s*endcall\s*-?%\}", "", body)
    return jinja2.Template(body).render(
        from_relation=_Rel(schema, from_name),
        to_relation=_Rel(schema, to_name),
        adapter=_Adapter(),
        var=lambda name, default=None: max_attempts if name == "swap_guard_max_attempts" else default,
        capture_dependent_views_sql=lambda s_, n_: _render_preserve_macro("capture_dependent_views_sql", s_, n_),
        rebind_dependent_views_sql=lambda s_, n_: _render_preserve_macro("rebind_dependent_views_sql", s_, n_),
    )


def _run_dbt_table_swap(
    conn, schema: str, table: str, create_tmp_sql: str, *, lock_timeout: str | None = None, max_attempts: int = 120
):
    """Execute dbt's table swap sequence with our rendered postgres__rename_relation (capture, retry, rebind)."""
    with conn.cursor() as cur:
        if lock_timeout:
            cur.execute("select set_config('swap_guard.lock_timeout', %s, true)", (lock_timeout,))
        cur.execute(create_tmp_sql)
        # Rename #1: target -> target__dbt_backup (capture, then pre-lock views and rename, retrying)
        cur.execute(_render_rename(schema, table, f"{table}__dbt_backup", max_attempts))
        # Rename #2: target__dbt_tmp -> target (rebind captured views immediately after)
        cur.execute(_render_rename(schema, f"{table}__dbt_tmp", table, max_attempts))
    conn.commit()
    # Post-commit: dbt removes __dbt_backup with CASCADE
    with conn.cursor() as cur:
        cur.execute(f'drop table if exists "{schema}"."{table}__dbt_backup" cascade')
    conn.commit()


def test_live_rebuild_preserves_public_and_dbt_views_under_concurrent_reads(scratch_schema):
    """Concurrent polling sees zero 'does not exist' errors and all views survive DROP ... CASCADE."""
    psycopg2 = pytest.importorskip("psycopg2")
    s = scratch_schema
    setup = _pg_connect()
    try:
        with setup.cursor() as cur:
            cur.execute(f'create table "{s}".base_t (id int primary key, label text, extra text)')
            cur.execute(f"insert into \"{s}\".base_t values (1, 'v1', 'e1'), (2, 'v1', 'e2')")
            # Direct public-like serving view (with security_barrier option to verify reloptions preserved)
            cur.execute(
                f'create view "{s}".v_public with (security_barrier=true) as '
                f'select id, label from "{s}".base_t'
            )
            # Direct dbt staging view
            cur.execute(f'create view "{s}".v_stage as select id, label, extra from "{s}".base_t')
            # Transitive view over v_stage (does not reference base_t directly)
            cur.execute(f'create view "{s}".v_mart as select id, upper(label) as ulabel from "{s}".v_stage')
            # Direct diamond view referencing BOTH base_t and v_stage
            cur.execute(
                f'create view "{s}".v_diamond as '
                f'select b.id, st.extra from "{s}".base_t b join "{s}".v_stage st on st.id = b.id'
            )
            # Indirect diamond: v_indirect_diamond -> v_mart -> v_stage -> base_t AND v_indirect_diamond -> base_t
            cur.execute(
                f'create view "{s}".v_indirect_diamond as '
                f'select b.id, m.ulabel from "{s}".base_t b join "{s}".v_mart m on m.id = b.id'
            )
        setup.commit()

        # Verify dep_depth orders v_indirect_diamond (2) > v_diamond (1) > v_stage (0)
        cap_sql = _render_preserve_macro("capture_dependent_views_sql", s, "base_t")
        with setup.cursor() as cur:
            cur.execute(cap_sql)
            cur.execute(
                "select view_name, dep_depth from pg_temp._dbt_swap_dependent_views "
                "where target_schema = %s and target_name = 'base_t'",
                (s,),
            )
            depths = dict(cur.fetchall())
        setup.rollback()
        assert depths["v_stage"] == 0
        assert depths["v_diamond"] == 1
        assert depths["v_indirect_diamond"] == 2

        # Background reader polling views continuously while we rebuild 4 times
        stop = threading.Event()
        errors: list[str] = []
        reads = [0]

        def _poll():
            rconn = _pg_connect()
            rconn.autocommit = True
            try:
                with rconn.cursor() as rcur:
                    while not stop.is_set():
                        for v in ("v_public", "v_stage", "v_mart", "v_diamond", "v_indirect_diamond"):
                            try:
                                rcur.execute(f'select count(*) from "{s}"."{v}"')
                                cnt = rcur.fetchone()[0]
                                if cnt < 2:
                                    errors.append(f"{v} returned unexpected count {cnt}")
                                reads[0] += 1
                            except psycopg2.Error as exc:
                                errors.append(f"{v}: {exc}")
                        time.sleep(0.002)
            finally:
                rconn.close()

        t = threading.Thread(target=_poll, daemon=True)
        t.start()
        try:
            for i in range(2, 6):
                # Also test additive trailing column on iteration 4
                extra_col = ", 'new_col'::text as added_col" if i >= 4 else ""
                _run_dbt_table_swap(
                    setup,
                    s,
                    "base_t",
                    f'create table "{s}".base_t__dbt_tmp as '
                    f"select id, 'v{i}'::text as label, extra{extra_col} from \"{s}\".base_t "
                    f"union all select {i + 10}, 'v{i}', 'e{i}'{extra_col}",
                )
        finally:
            stop.set()
            t.join(timeout=5)

        assert errors == [], f"Reader saw errors during rebuilds: {errors[:5]}"
        assert reads[0] > 0

        # Verify all four views still exist, point at the latest data, and kept reloptions
        with setup.cursor() as cur:
            cur.execute(f'select count(*), max(label) from "{s}".v_public')
            assert cur.fetchone() == (6, "v5")
            cur.execute(f'select count(*) from "{s}".v_mart')
            assert cur.fetchone()[0] == 6
            cur.execute(f'select count(*) from "{s}".v_diamond')
            assert cur.fetchone()[0] == 6
            cur.execute(
                "select c.reloptions from pg_class c join pg_namespace n on n.oid = c.relnamespace "
                "where n.nspname = %s and c.relname = 'v_public'",
                (s,),
            )
            assert cur.fetchone()[0] == ["security_barrier=true"]

        # Breaking schema change: drop `extra` column (breaks v_stage/v_diamond, NOT v_public).
        # Build must succeed; compatible v_public must survive; incompatible views drop via CASCADE.
        _run_dbt_table_swap(
            setup,
            s,
            "base_t",
            f'create table "{s}".base_t__dbt_tmp as select id, label from "{s}".base_t',
        )
        with setup.cursor() as cur:
            cur.execute(f'select count(*) from "{s}".v_public')
            assert cur.fetchone()[0] == 6
            cur.execute(
                "select to_regclass(%s), to_regclass(%s)",
                (f'"{s}".v_stage', f'"{s}".v_diamond'),
            )
            assert cur.fetchone() == (None, None)
    finally:
        setup.close()


def test_live_swap_guard_lock_timeout_propagates_when_reader_blocks_view(scratch_schema):
    """A reader that never lets go: the swap retries max_attempts times, then rolls back with the old table intact."""
    psycopg2 = pytest.importorskip("psycopg2")
    s = scratch_schema
    writer = _pg_connect()
    blocker = _pg_connect()
    try:
        with writer.cursor() as cur:
            cur.execute(f'create table "{s}".t (id int)')
            cur.execute(f'insert into "{s}".t values (1)')
            cur.execute(f'create view "{s}".v as select id from "{s}".t')
        writer.commit()

        # Blocker holds AccessShareLock on v and t inside an open transaction
        with blocker.cursor() as bcur:
            bcur.execute(f'select * from "{s}".v')
            assert bcur.fetchall() == [(1,)]

        with pytest.raises(psycopg2.errors.LockNotAvailable):
            _run_dbt_table_swap(
                writer,
                s,
                "t",
                f'create table "{s}".t__dbt_tmp as select 2 as id',
                lock_timeout="150ms",
                max_attempts=2,
            )
        writer.rollback()
        blocker.rollback()

        # Old table and view remain completely intact
        with writer.cursor() as cur:
            cur.execute(f'select id from "{s}".v')
            assert cur.fetchall() == [(1,)]
    finally:
        blocker.close()
        writer.close()


def test_live_swap_waits_for_a_reader_then_succeeds(scratch_schema):
    """#2345: a reader holding the view delays the swap; when it finishes the swap goes through, nothing rolls back."""
    s = scratch_schema
    writer = _pg_connect()
    blocker = _pg_connect()
    try:
        with writer.cursor() as cur:
            cur.execute(f'create table "{s}".t (id int)')
            cur.execute(f'insert into "{s}".t values (1)')
            cur.execute(f'create view "{s}".v as select id from "{s}".t')
        writer.commit()
        with blocker.cursor() as bcur:
            bcur.execute(f'select * from "{s}".v')
            assert bcur.fetchall() == [(1,)]

        release = threading.Timer(1.5, blocker.rollback)
        release.start()
        started = time.monotonic()
        _run_dbt_table_swap(
            writer, s, "t", f'create table "{s}".t__dbt_tmp as select 2 as id', lock_timeout="150ms", max_attempts=20
        )
        release.join()
        assert time.monotonic() - started >= 1.0  # it waited for the reader
        with writer.cursor() as cur:
            cur.execute(f'select id from "{s}".v')
            assert cur.fetchall() == [(2,)]  # the new table is in, behind the same view
    finally:
        blocker.close()
        writer.close()
