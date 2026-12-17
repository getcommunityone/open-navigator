"""The publish re-applies dbt table and column comments after each swap (#4205)."""

import json

from hosting.neon import sync_public_to_neon as sync


def _manifest(tmp_path, nodes):
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps({"nodes": nodes}))
    return path


def _model(schema, name, description, columns, alias=None):
    return {
        "resource_type": "model",
        "schema": schema,
        "name": name,
        "alias": alias or name,
        "description": description,
        "columns": {c: {"name": c, "description": d} for c, d in columns.items()},
    }


def test_load_model_docs_public_first_then_gold(tmp_path):
    path = _manifest(
        tmp_path,
        {
            "model.p.business": _model(
                "gold", "business", " A business. ", {"id": "Key.", "empty": "  "}
            ),
            "model.p.jurisdictions": _model(
                "gold", "jurisdictions", "gold copy", {"id": "gold id"}
            ),
            "model.p.public_jurisdictions": _model(
                "public",
                "public_jurisdictions",
                "public one",
                {"id": "public id"},
                alias="jurisdictions",
            ),
            "model.p.stg_x": _model("staging", "stg_x", "staging", {"a": "b"}),
            "seed.p.s": {
                "resource_type": "seed",
                "schema": "gold",
                "name": "s",
                "description": "seed",
            },
        },
    )
    docs = sync.load_model_docs(path)
    assert docs == {
        "business": ("A business.", {"id": "Key."}),
        "jurisdictions": ("public one", {"id": "public id"}),
    }


def test_missing_manifest_warns_and_returns_nothing(tmp_path):
    assert sync.load_model_docs(tmp_path / "nope.json") == {}


def test_unreadable_manifest_warns_and_returns_nothing(tmp_path):
    bad = tmp_path / "manifest.json"
    bad.write_text("{not json")
    assert sync.load_model_docs(bad) == {}


def test_comment_statements_quote_names_and_pass_descriptions_as_params():
    stmts = sync.comment_statements(
        'odd"name',
        "It's a table.",
        {"entity_type": "Kind: 'place'", "Mixed": "m", "GONE": "x", "blank": ""},
        ["entity_type", "mixed", "blank"],
    )
    assert stmts == [
        ('COMMENT ON TABLE public."odd""name" IS %s', ("It's a table.",)),
        (
            'COMMENT ON COLUMN public."odd""name"."entity_type" IS %s',
            ("Kind: 'place'",),
        ),
        ('COMMENT ON COLUMN public."odd""name"."mixed" IS %s', ("m",)),
    ]


def test_comment_statements_without_table_description():
    assert sync.comment_statements("t", "", {}, ["a"]) == []


class _Cursor:
    def __init__(self, conn):
        self.conn = conn

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def execute(self, stmt, params=None):
        if self.conn.fail:
            raise RuntimeError("must be owner of table t")
        self.conn.executed.append((stmt, params))


class _Conn:
    def __init__(self, fail=False):
        self.fail = fail
        self.executed = []
        self.commits = 0
        self.rollbacks = 0

    def cursor(self):
        return _Cursor(self)

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


def test_apply_comments_sets_and_commits():
    conn = _Conn()
    n = sync.apply_comments(conn, "t", {"t": ("table", {"a": "col a"})}, ["a"])
    assert n == 2 and conn.commits == 1
    assert conn.executed[1] == ('COMMENT ON COLUMN public."t"."a" IS %s', ("col a",))


def test_apply_comments_never_fails_the_publish():
    conn = _Conn(fail=True)
    assert sync.apply_comments(conn, "t", {"t": ("table", {})}, []) == 0
    assert conn.rollbacks == 1 and conn.commits == 0


def test_apply_comments_skips_undocumented_relations():
    conn = _Conn()
    assert sync.apply_comments(conn, "other", {"t": ("table", {})}, []) == 0
    assert conn.executed == [] and conn.commits == 0


def test_no_comments_flag_is_accepted(monkeypatch):
    """--no-comments parses (the flag only skips the step, #4205)."""
    import argparse

    seen = []
    real = argparse.ArgumentParser.parse_args

    def capture(self, argv=None, namespace=None):
        seen.append(real(self, argv, namespace))
        raise SystemExit(0)

    monkeypatch.setattr(argparse.ArgumentParser, "parse_args", capture)
    try:
        sync.main(["--no-comments", "--dry-run"])
    except SystemExit:
        pass
    assert seen and seen[0].no_comments is True


def test_manifest_of_unexpected_shape_warns_and_returns_nothing(tmp_path):
    odd = tmp_path / "manifest.json"
    odd.write_text("[]")
    assert sync.load_model_docs(odd) == {}
    odd.write_text(json.dumps({"nodes": {"model.p.x": "not a dict"}}))
    assert sync.load_model_docs(odd) == {}
