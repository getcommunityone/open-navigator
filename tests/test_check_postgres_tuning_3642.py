"""Offline unit tests for scripts/maintenance/check_postgres_tuning.py (#3642)."""

from __future__ import annotations

import importlib.util
from pathlib import Path

_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "maintenance" / "check_postgres_tuning.py"
_SPEC = importlib.util.spec_from_file_location("check_postgres_tuning", _SCRIPT)
assert _SPEC and _SPEC.loader
_MOD = importlib.util.module_from_spec(_SPEC)
import sys

sys.modules["check_postgres_tuning"] = _MOD
_SPEC.loader.exec_module(_MOD)


def test_setting_matches_handles_pg_units() -> None:
    assert _MOD.setting_matches("shared_buffers", "262144", "8kB", "2GB")
    assert not _MOD.setting_matches("shared_buffers", "16384", "8kB", "2GB")
    assert _MOD.setting_matches("work_mem", "32768", "kB", "32MB")
    assert _MOD.setting_matches("checkpoint_timeout", "900", "s", "15min")
    assert _MOD.setting_matches("log_autovacuum_min_duration", "300000", "ms", "5min")
    assert _MOD.setting_matches("random_page_cost", "1.1", None, "1.1")
    assert not _MOD.setting_matches("random_page_cost", "4", None, "1.1")
    assert _MOD._format_current("-1", "kB") == "-1"


def test_setting_matches_shared_preload_libraries_order_insensitive() -> None:
    assert _MOD.setting_matches(
        "shared_preload_libraries",
        "auto_explain, pg_stat_statements",
        None,
        "pg_stat_statements,auto_explain",
    )
    assert not _MOD.setting_matches(
        "shared_preload_libraries",
        "",
        None,
        "pg_stat_statements,auto_explain",
    )


def test_undo_sql_never_resets_all_or_temp_file_limit() -> None:
    lines = _MOD.format_undo_sql()
    sql = "\n".join(lines)
    assert "ALTER SYSTEM RESET ALL;" not in sql
    assert "ALTER SYSTEM RESET temp_file_limit;" not in sql
    assert "ALTER SYSTEM RESET shared_buffers;" in sql
    assert "SELECT pg_reload_conf();" in sql


def test_format_alter_system_sql_splits_reload_and_restart() -> None:
    reload_lines = _MOD.format_alter_system_sql(list(_MOD.TARGET_SETTINGS), include_restart=False)
    restart_lines = _MOD.format_alter_system_sql(list(_MOD.TARGET_SETTINGS), include_restart=True)
    assert "SELECT pg_reload_conf();" in reload_lines
    assert any("random_page_cost = 1.1;" in ln for ln in reload_lines)
    assert "SELECT pg_reload_conf();" not in restart_lines
    assert any("shared_buffers = '2GB';" in ln for ln in restart_lines)
    assert any("shared_preload_libraries = 'pg_stat_statements,auto_explain';" in ln for ln in restart_lines)
