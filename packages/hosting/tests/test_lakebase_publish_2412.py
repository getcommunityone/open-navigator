"""Publish to Lakebase: target, dbt-run filter, shrink guard, keys kept (#2412)."""

import json

import pytest
from hosting.neon import sync_public_to_neon as sync


def test_lakebase_target_prefers_publish_login(monkeypatch):
    monkeypatch.setenv("LAKEBASE_PUBLISH_DATABASE_URL", '"postgresql://pub@lb/db"')
    monkeypatch.setenv("LAKEBASE_DATABASE_URL", "postgresql://api@lb/db")
    assert sync._target_url("lakebase") == "postgresql://pub@lb/db"


def test_lakebase_target_falls_back_to_api_login(monkeypatch):
    monkeypatch.delenv("LAKEBASE_PUBLISH_DATABASE_URL", raising=False)
    monkeypatch.setenv("LAKEBASE_DATABASE_URL", "postgresql://api@lb/db")
    assert sync._target_url("lakebase") == "postgresql://api@lb/db"


def test_neon_targets_unchanged(monkeypatch):
    monkeypatch.setenv("NEON_DATABASE_URL", "postgresql://prod")
    monkeypatch.setenv("NEON_DATABASE_URL_DEV", "postgresql://dev")
    assert sync._target_url("prod") == "postgresql://prod"
    assert sync._target_url("dev") == "postgresql://dev"
    assert "lakebase" not in sync.NEON_TARGETS
    with pytest.raises(ValueError):
        sync._target_url("elsewhere")


def test_missing_target_env_is_none(monkeypatch):
    for env in sync.LAKEBASE_ENVS:
        monkeypatch.delenv(env, raising=False)
    assert sync._target_url("lakebase") is None


@pytest.mark.parametrize(
    "old, new, refused",
    [
        (None, 0, False),  # a new table always passes
        (50, 0, False),  # small tables are noise
        (1813, 14, True),  # the 2026-12-05 Jev rebuild
        (1000, 800, False),  # exactly 20% fewer is allowed
        (1000, 799, True),
        (1000, 5000, False),  # growth is fine
    ],
)
def test_shrink_problem(old, new, refused):
    assert (sync.shrink_problem(old, new, 0.2, 100) is not None) is refused


def test_shrink_problem_message_names_counts():
    msg = sync.shrink_problem(1813, 14)
    assert "1,813" in msg and "14" in msg


def test_dbt_run_models_keeps_successful_models_only(tmp_path):
    path = tmp_path / "run_results.json"
    path.write_text(
        json.dumps(
            {
                "results": [
                    {
                        "unique_id": "model.open_navigator.public_service_link",
                        "status": "success",
                    },
                    {
                        "unique_id": "model.open_navigator.jurisdictions",
                        "status": "error",
                    },
                    {"unique_id": "test.open_navigator.not_null_x", "status": "pass"},
                    {"unique_id": "seed.open_navigator.some_seed", "status": "success"},
                ]
            }
        )
    )
    assert sync.dbt_run_models(str(path)) == {"public_service_link"}


def test_restore_statements_order_and_not_valid():
    stmts = sync.restore_statements(
        "public_service_link",
        [
            (
                'public."other"',
                "other_fk",
                "f",
                "FOREIGN KEY (link_id) REFERENCES public_service_link(id)",
            ),
            ("public_service_link", "psl_pkey", "p", "PRIMARY KEY (id)"),
            (
                "public_service_link",
                "psl_j_fk",
                "f",
                "FOREIGN KEY (jurisdiction_id) REFERENCES jurisdictions(id) NOT VALID",
            ),
            (
                "public_service_link",
                "psl_svc_uq",
                "u",
                "UNIQUE (jurisdiction_id, service)",
            ),
            ("public_service_link", "psl_chk", "c", "CHECK (true)"),
        ],
        [
            "CREATE INDEX psl_service_idx ON public.public_service_link USING btree (service)"
        ],
    )
    assert stmts[0].endswith("PRIMARY KEY (id)")
    assert "UNIQUE" in stmts[1]
    assert stmts[2].startswith("CREATE INDEX")
    fks = stmts[3:]
    assert len(fks) == 2 and all(s.endswith("NOT VALID") for s in fks)
    assert not any(s.endswith("NOT VALID NOT VALID") for s in fks)
    assert fks[0].startswith('ALTER TABLE public."other" ADD CONSTRAINT "other_fk"')
    assert not any("CHECK" in s for s in stmts)
