"""#3775: counting one place's policy files opens only that place's folders."""

from pathlib import Path

import pytest

from api.batch_jobs.batch_job_status import count_policy_files_for_jurisdiction
from llm.gemini import policy_processing_status_report as report


def _place(root: Path, state: str, kind: str, name: str, transcripts: int, reports: int) -> None:
    ch = root / state / kind / name / "UCtest"
    for sub, n, ext in (
        (report._DIR_TRANSCRIPTS, transcripts, "json"),
        (report._DIR_ANALYSIS, reports, "json"),
        (report._DIR_REPORTS, reports, "md"),
    ):
        (ch / sub).mkdir(parents=True)
        for i in range(n):
            (ch / sub / f"v{i}.{ext}").write_text("{}", encoding="utf-8")


@pytest.fixture
def cache(tmp_path: Path) -> Path:
    _place(tmp_path, "AL", "municipality", "testville_0100001", 3, 2)
    _place(tmp_path, "AL", "county", "test_county_01001", 4, 1)
    _place(tmp_path, "GA", "municipality", "othertown_1300002", 5, 5)
    return tmp_path


def test_one_place_matches_the_full_scan(cache: Path) -> None:
    full = report.scan_jurisdiction_cache(cache)
    assert len(full) == 3
    for jid, stats in full.items():
        one = report.scan_jurisdiction_cache(cache, jurisdiction_id=jid)
        assert list(one) == [jid]
        assert (one[jid].transcripts, one[jid].analysis_json, one[jid].reports_md, one[jid].reports_recent) == (
            stats.transcripts,
            stats.analysis_json,
            stats.reports_md,
            stats.reports_recent,
        )


@pytest.mark.parametrize(
    ("state", "jid", "expected"),
    [("AL", "testville_0100001", (3, 2, 2)), ("AL", "test_county_01001", (4, 1, 1)), ("AL", "nowhere_0199999", (0, 0, 0))],
)
def test_count_for_a_city_a_county_and_a_place_with_no_files(
    cache: Path, state: str, jid: str, expected: tuple[int, int, int]
) -> None:
    c = count_policy_files_for_jurisdiction(cache, state_code=state, jurisdiction_id=jid)
    assert (c["transcripts"], c["analysis"], c["reports"]) == expected


def test_other_places_are_not_opened(cache: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    opened: list[str] = []
    real = Path.iterdir

    def spy(self: Path):  # noqa: ANN202
        opened.append(self.name)
        return real(self)

    monkeypatch.setattr(Path, "iterdir", spy)
    count_policy_files_for_jurisdiction(cache, state_code="AL", jurisdiction_id="testville_0100001")
    assert "othertown_1300002" not in opened
    assert "test_county_01001" not in opened
