"""#5062: Discover offload run lives in packages/, not scripts/; Dockerfile stays gone until the worker can use Blob."""

from __future__ import annotations

import json
from pathlib import Path

from scrapers.youtube import discover_offload as mod

ROOT = Path(__file__).resolve().parents[3]


def test_offload_script_and_broken_dockerfile_are_gone() -> None:
    assert not (ROOT / "scripts" / "run_discover_offload_azure.sh").exists()
    assert not (ROOT / "Dockerfile.discover-worker").exists()


def test_run_exports_locally_without_calling_azure(tmp_path: Path) -> None:
    places = tmp_path / "places.json"
    places.write_text(
        json.dumps(
            [
                {
                    "jurisdiction_id": "a_1",
                    "entity": "cities",
                    "state_code": "AL",
                    "geoid": "1",
                    "website_url": "https://a.example.gov",
                }
            ]
        ),
        encoding="utf-8",
    )
    calls: list[list[str]] = []

    def az_runner(argv: list[str]) -> int:
        calls.append(argv)
        return 0

    work = tmp_path / "work"
    result = mod.run_offload_batch(
        places_json=places,
        workdir=work,
        azure_share=1.0,
        upload=False,
        start_job=False,
        run_local=False,
        batch="batch-test",
        az_runner=az_runner,
    )
    assert calls == []
    assert result["exported"] == 1
    assert Path(result["todo"]).is_file()
    assert result["uploaded"] is False
    assert result["started"] is False


def test_run_upload_uses_az_todo_blob(tmp_path: Path) -> None:
    places = tmp_path / "places.json"
    places.write_text(
        json.dumps(
            [
                {
                    "jurisdiction_id": "a_1",
                    "entity": "cities",
                    "state_code": "AL",
                    "geoid": "1",
                    "website_url": "https://a.example.gov",
                }
            ]
        ),
        encoding="utf-8",
    )
    calls: list[list[str]] = []

    def az_runner(argv: list[str]) -> int:
        calls.append(argv)
        return 0

    result = mod.run_offload_batch(
        places_json=places,
        workdir=tmp_path / "work",
        azure_share=1.0,
        upload=True,
        start_job=False,
        run_local=False,
        batch="batch-test",
        az_runner=az_runner,
    )
    assert result["uploaded"] is True
    assert calls and calls[0][:3] == ["az", "storage", "blob"]
    assert "todo/batch-test.jsonl" in calls[0]
