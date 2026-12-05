"""The census map manifest lists every year on disk, not only the years of the last run (#1842)."""

from __future__ import annotations

from pathlib import Path

from ingestion.census.export_census_map_static import manifest_vintages


def _year(out: Path, y: str, *, metrics: bool = True) -> None:
    d = out / y
    d.mkdir(parents=True)
    if metrics:
        (d / "state_metrics.json").write_text("{}", encoding="utf-8")


def test_a_one_year_rerun_keeps_the_years_already_exported(tmp_path: Path) -> None:
    for y in ("2022", "2023", "2024"):
        _year(tmp_path, y)
    assert manifest_vintages(tmp_path, [2022]) == ["2022", "2023", "2024"]


def test_a_folder_without_state_metrics_is_not_a_year(tmp_path: Path) -> None:
    _year(tmp_path, "2023")
    _year(tmp_path, "2021", metrics=False)
    (tmp_path / "notes").mkdir()
    assert manifest_vintages(tmp_path, [2023]) == ["2023"]


def test_this_runs_years_count_even_before_their_folder_exists(tmp_path: Path) -> None:
    assert manifest_vintages(tmp_path / "missing", [2024, 2022]) == ["2022", "2024"]
