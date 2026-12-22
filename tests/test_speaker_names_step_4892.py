"""#4892: the batch names Open Publica speakers (free, light) and does it again before analyze-full."""

from __future__ import annotations

import re
from pathlib import Path

from api.routes import batch_jobs as bj

ROOT = Path(__file__).resolve().parents[1]
LAUNCHER = (
    ROOT / "packages/scrapers/scripts/youtube_run_priority_states_last_n.sh"
).read_text()


def _body(fn: str) -> str:
    m = re.search(rf"^{fn}\(\) \{{\n(.*?)^\}}", LAUNCHER, re.DOTALL | re.MULTILINE)
    assert m, fn
    return m.group(1)


def test_step_is_launchable_in_run_all_and_needs_no_vpn():
    assert "speaker-names" in bj._LAUNCH_STEPS
    assert "speaker-names" in bj._RUN_ALL_PARALLEL_STEPS
    assert "speaker-names" not in bj._LAUNCH_STEPS_NEED_VPN


def test_launcher_runs_names_before_the_full_read():
    body = _body("run_analyze_full")
    assert body.index("run_speaker_names") < body.index("run_analyze")
    assert "-m ingestion.openpublica.speaker_names" in _body("run_speaker_names")
    assert "speaker-names) run_speaker_names ;;" in LAUNCHER


def test_all_chain_names_after_captions_before_light_analysis():
    all_block = LAUNCHER[LAUNCHER.index("  all)\n    # Stages") :]
    assert (
        all_block.index("run_captions")
        < all_block.index("run_speaker_names")
        < all_block.index("run_analyze_light")
    )


def test_nightly_pull_names_new_transcripts_without_failing_the_pull():
    unit = (ROOT / "packages/ingestion/systemd/openpublica-nightly.service").read_text()
    assert (
        "ExecStartPost=-/usr/bin/flock --shared %h/.cache/open-navigator/jobs-checkout.lock "
        "%h/projects/open-navigator-jobs/.venv/bin/python -m ingestion.openpublica.speaker_names"
        in unit
    )
