"""PowerDMS public libraries: meeting agendas and minutes only (#538). Offline."""

from __future__ import annotations

import asyncio
import json
from datetime import date
from types import SimpleNamespace

import pytest

from scrapers.platforms import discover, doctext, powerdms, run
from scrapers.platforms.http import Blocked

FOLDERS = ("Commission Agendas and Minutes", "2026")


def _doc(doc_id: str, name: str, folders=FOLDERS) -> dict:
    return {"id": doc_id, "name": name, "breadcrumbs": [{"trail": [{"name": f} for f in folders]}]}


def _read(docs, **kw):
    return powerdms.meetings_from_documents(docs, key="ExampleAL", jurisdiction_id="example_01001", state_code="AL", **kw)


def test_agenda_and_minutes_of_one_date_are_one_meeting():
    (m,) = _read([_doc("1", "12-02-2026 Agenda"), _doc("2", "12-02-2026 Minutes")])
    assert m.meeting_date == date(2026, 12, 2) and m.body_name == "Commission" and m.platform == "powerdms"
    assert m.agenda_url == "https://public.powerdms.com/ExampleAL/documents/1"
    assert m.minutes_url == "https://public.powerdms.com/ExampleAL/documents/2"
    assert m.meeting_uid == "public.powerdms.com/ExampleAL:2026-12-02:commission"
    assert m.transcription_status == "no_video"


@pytest.mark.parametrize("doc", [
    _doc("1", "Use of Force Policy", ("Policies",)),
    _doc("2", "Agenda preparation policy", ("Policies",)),  # says agenda, but is no meeting
    _doc("3", "01-05-2026 Nepotism Policy", ("Policies",)),
    _doc("4", "12-02-2026"),  # the folder says both, so the kind isn't known
    _doc("5", "Minutes 01-07-2026 to 02-04-2026"),  # two dates
    _doc("../x", "12-02-2026 Minutes"),
])
def test_other_papers_are_left_out(doc):
    assert _read([doc]) == []


def test_a_folder_that_says_one_kind_is_enough():
    (m,) = _read([_doc("7", "12-02-2026", ("Council", "Council Minutes", "2026"))])
    assert m.minutes_url and m.agenda_url is None and m.body_name == "Council"


def test_an_amendment_gets_its_own_row_and_two_bodies_stay_apart():
    got = _read([
        _doc("1", "12-02-2026 Minutes"), _doc("2", "12-02-2026 Minutes amendment"),
        _doc("3", "12-02-2026 Minutes", ("Planning Board Minutes",)),
    ])
    assert len(got) == len({m.meeting_uid for m in got}) == 3
    assert {m.body_name for m in got} == {"Commission", "Planning Board"}


def test_the_uid_does_not_depend_on_the_order_of_the_list():
    docs = [_doc("3", "12-02-2026 Minutes"), _doc("5", "12-02-2026 Minutes amendment"), _doc("9", "12-02-2026 Agenda")]
    forward, back = ({m.meeting_uid: (m.agenda_url, m.minutes_url) for m in _read(d)} for d in (docs, docs[::-1]))
    assert forward == back
    assert forward["public.powerdms.com/ExampleAL:2026-12-02:commission"][1].endswith("/3")


def test_a_paper_listed_in_two_folders_is_one_row():
    assert len(_read([_doc("3", "12-02-2026 Minutes"), _doc("3", "12-02-2026 Minutes")])) == 1


@pytest.mark.parametrize("jid,state,key,site,ok", [
    ("tuscaloosa_01125", "AL", "TuscaloosaAL", "Tuscaloosa, County of (AL)", True),
    ("beloit_5506500", "WI", "CityOfBeloit", "City of Beloit", True),
    ("ada_16001", "ID", "AdamsCountyCO", "Adams County", False),
    ("lee_01081", "AL", "BleeckerNY", "Town of Bleecker", False),
    ("springfield_1772000", "IL", "SpringfieldMO", "City of Springfield", False),
    ("tuscaloosa_0177256", "AL", "TuscaloosaAL", "Tuscaloosa, County of (AL)", False),  # the city isn't the county
    ("beloit_5506500", "WI", "CityOfBeloit", None, False),
])
def test_library_is_for(jid, state, key, site, ok):
    assert powerdms.library_is_for(jid, state, key, site) is ok


def test_since_drops_older_meetings():
    docs = [_doc("1", "01-05-2005 Minutes"), _doc("2", "12-02-2026 Minutes")]
    assert len(_read(docs)) == 2 and len(_read(docs, since=date(2026, 9, 1))) == 1


@pytest.mark.parametrize("value,key", [
    ("TuscaloosaAL", "TuscaloosaAL"),
    ("https://public.powerdms.com/TuscaloosaAL/tree", "TuscaloosaAL"),
    ("https://public.powerdms.com/CityOfBeloit/documents/2856538", "CityOfBeloit"),
    ("https://public.powerdms.com/", None),
    ("https://example.com/TuscaloosaAL/tree", None),
    ("", None),
])
def test_site_key(value, key):
    assert powerdms.site_key(value) == key


class _Http:
    def __init__(self, pages):
        self.pages, self.asked = pages, []

    async def get(self, url):
        self.asked.append(url)
        page = self.pages[url.rsplit("/", 1)[-1]]
        if isinstance(page, Exception):
            raise page
        return SimpleNamespace(text=page if isinstance(page, str) else json.dumps({"data": page}))


def _portal(http, **kw):
    return asyncio.run(powerdms.read_portal(http, url="https://public.powerdms.com/CityOfBeloit/tree", **kw))


def test_a_surveyed_library_is_read_only_when_it_is_the_governments_own():
    docs = [_doc("1", "12-02-2026 Agenda", ("Council Agendas",))]
    own = _portal(_Http({"info": {"siteName": "City of Beloit"}, "documents": docs}), jurisdiction_id="beloit_5506500",
                  state_code="WI")
    assert own.status == "ok" and own.portal == "public.powerdms.com/CityOfBeloit" and len(own.meetings) == 1
    http = _Http({"info": {"siteName": "City of Beloit"}, "documents": docs})
    other = _portal(http, jurisdiction_id="janesville_5537825")
    assert other.status == "error" and other.meetings == [] and len(http.asked) == 1


def test_a_registered_library_takes_one_request():
    http = _Http({"documents": []})
    assert _portal(http, found_via="registered").status == "empty" and len(http.asked) == 1


@pytest.mark.parametrize("page,status", [
    (Blocked("HTTP 403"), "blocked"), ("<html>sign in</html>", "error"), ("[]", "error"), ('{"data": null}', "error"),
])
def test_a_refusal_or_an_odd_answer_is_recorded(page, status):
    assert _portal(_Http({"documents": page}), found_via="manual").status == status


def test_wiring():
    (t,) = discover.registered_targets(platforms=["powerdms"])
    assert (t.jurisdiction_id, t.portal) == ("tuscaloosa_01125", "public.powerdms.com/TuscaloosaAL")
    rows = [{"jurisdiction_id": "beloit_5506500", "state_code": "WI", "platform": "powerdms", "data_center_site_id": None,
             "url": f"https://public.powerdms.com/CityOfBeloit/documents/{n}"} for n in (1, 2)]
    (s,) = discover.survey_targets(rows)
    assert s.portal == "public.powerdms.com/CityOfBeloit" and s.url
    assert run.target_host(s) == run.target_host(t) == "public.powerdms.com"  # one shared host, one request at a time
    assert "powerdms" in doctext.PLATFORMS and "powerdms" in run.READABLE_PLATFORMS
