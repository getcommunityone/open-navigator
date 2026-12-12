"""#369: municipal_generic writes Parquet on disk only, and says so (no dbt source reads it)."""

from pathlib import Path

import pandas as pd

from ingestion import municipal_generic as mg


def test_load_to_bronze_writes_state_folder_parquet(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(mg, "_BRONZE_DIR", tmp_path)
    monkeypatch.setattr(mg, "_event_to_row", lambda e: e)
    out = mg.load_to_bronze([{"event_id": "a", "title": "Council"}], "in", "West Field")
    assert out.parent == tmp_path / "IN"
    assert out.name.startswith("west_field_") and out.suffix == ".parquet"
    assert pd.read_parquet(out)["event_id"].tolist() == ["a"]


def test_load_to_bronze_writes_nothing_without_events(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(mg, "_BRONZE_DIR", tmp_path)
    assert mg.load_to_bronze([], "IN", "Westfield") == tmp_path
    assert list(tmp_path.iterdir()) == []


def test_docstrings_do_not_claim_dbt_reads_the_files() -> None:
    for doc in (mg.__doc__ or "", mg.load_to_bronze.__doc__ or ""):
        assert "picks these up" not in doc and "for dbt promotion" not in doc
    assert "#369" in (mg.load_to_bronze.__doc__ or "")
