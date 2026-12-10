"""hosting.serving_build_check lists served models that didn't build in the run (#2971)."""

import json

from hosting import serving_build_check as sbc

MANIFEST = {
    "nodes": {
        "model.p.topic_meeting_year": {"resource_type": "model", "name": "topic_meeting_year", "tags": ["marts", "serving"], "config": {"enabled": True}},
        "model.p.grant": {"resource_type": "model", "name": "grant", "tags": ["serving"], "config": {"enabled": True}},
        "model.p.recorded_meeting_year": {"resource_type": "model", "name": "recorded_meeting_year", "tags": ["serving"], "config": {"enabled": True}},
        "model.p.off": {"resource_type": "model", "name": "off", "tags": ["serving"], "config": {"enabled": False}},
        "model.p.stg_x": {"resource_type": "model", "name": "stg_x", "tags": ["staging"], "config": {"enabled": True}},
        "test.p.not_null_x": {"resource_type": "test", "name": "not_null_x", "tags": ["serving"], "config": {"enabled": True}},
    }
}


def test_only_enabled_serving_models_count():
    assert sorted(sbc.serving_models(MANIFEST).values()) == ["grant", "recorded_meeting_year", "topic_meeting_year"]


def test_reports_failed_skipped_and_missing():
    run = {"results": [
        {"unique_id": "model.p.topic_meeting_year", "status": "success"},
        {"unique_id": "model.p.grant", "status": "error"},
    ]}
    assert sbc.problems(MANIFEST, run) == [("grant", "error"), ("recorded_meeting_year", "not in this run")]


def test_cli_exit_codes(tmp_path, capsys):
    (tmp_path / "manifest.json").write_text(json.dumps(MANIFEST))
    ok = {"results": [{"unique_id": u, "status": "success"} for u in sbc.serving_models(MANIFEST)]}
    (tmp_path / "run_results.json").write_text(json.dumps(ok))
    assert sbc.main(["--target-dir", str(tmp_path)]) == 0
    assert "served models built: 3 of 3" in capsys.readouterr().out

    ok["results"][0]["status"] = "skipped"
    (tmp_path / "run_results.json").write_text(json.dumps(ok))
    assert sbc.main(["--target-dir", str(tmp_path)]) == 1
    assert "skipped" in capsys.readouterr().out
