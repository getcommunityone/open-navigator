"""#5160: a portal we hold meetings from stays on the --known-sources list, even when the website survey can't see it."""

import asyncio

import pytest

from scrapers.platforms import run as run_mod
from scrapers.platforms.discover import PortalTarget, landed_targets

LANDED = [
    ("civicclerk", "rogersar.portal.civicclerk.com", "rogers_0560410", "AR"),
    ("legistar", "dakota", "dakota_27037", "MN"),
    ("legistar", "milwaukee", "milwaukee_5553000", "WI"),
]


class _Cursor:
    def __init__(self):
        self.params = None

    def execute(self, sql, params=None):
        self.params = params

    def fetchall(self):
        return [r for r in LANDED if r[0] in self.params[0]]


class _Store:
    class _conn:  # noqa: N801 - stands in for the psycopg2 connection
        cursor = staticmethod(_Cursor)


def test_landed_targets_filter_by_platform_and_state():
    assert [t.portal for t in landed_targets(_Cursor())] == [r[1] for r in LANDED]
    (milwaukee,) = landed_targets(_Cursor(), state_code="wi")
    assert (milwaukee.jurisdiction_id, milwaukee.found_via) == ("milwaukee_5553000", "landed")
    (rogers,) = landed_targets(_Cursor(), platforms=["CivicClerk"])
    assert rogers.url == "https://rogersar.portal.civicclerk.com/"
    assert landed_targets(_Cursor(), platforms=["swagit"]) == []


def test_known_sources_adds_only_portals_no_other_list_names(monkeypatch):
    seen = []

    class _Stop(Exception):
        pass

    async def capture(http, targets, *a, **k):
        seen.extend(targets)
        raise _Stop

    surveyed = [
        PortalTarget("legistar", "dakota", "dakota_27037", "MN"),
        # The survey names a CivicClerk portal by another host of the same tenant.
        PortalTarget("civicclerk", "rogersar.api.civicclerk.com", "rogers_0560410", "AR"),
    ]
    monkeypatch.setattr(run_mod, "load_survey_rows", lambda cur: [])
    monkeypatch.setattr(run_mod, "survey_targets", lambda rows: list(surveyed))
    monkeypatch.setattr(run_mod, "registered_targets", lambda **k: [])
    monkeypatch.setattr(run_mod, "read_targets", capture)
    with pytest.raises(_Stop):
        asyncio.run(run_mod.run(run_mod.build_parser().parse_args(["--known-sources"]), _Store()))
    assert [(t.portal, t.found_via) for t in seen] == [
        ("dakota", "survey"), ("rogersar.api.civicclerk.com", "survey"), ("milwaukee", "landed"),
    ]
