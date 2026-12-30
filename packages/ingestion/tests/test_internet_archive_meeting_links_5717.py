"""Links in a description that open one meeting's agenda, minutes or packet (#5717). No network, no database."""

from __future__ import annotations

from urllib.parse import urlsplit

import pytest
from ingestion.internet_archive.meeting_links import (
    MeetingLink,
    host_of,
    meeting_links,
    own_website_host,
)

CLERK = "https://defuniakspringsfl.portal.civicclerk.com/event/485/files/agenda/1268"
CIVICWEB = "https://cityofclintoniowa.civicweb.net/filepro/documents/470078?handle=2E56"
IQM2 = "http://columbiacitysc.iqm2.com/Citizens/FileOpen.aspx?Type=14&ID=1579&Inline=True"
BOARDDOCS = "https://go.boarddocs.com/fla/talgov/Board.nsf/goto?open&id=DSXNQL610EFB"
VERMONT = "https://www.southburlingtonvt.gov/AgendaCenter/ViewFile/Agenda/_01052026-260?html=true"


def _one(description: str, own_host: str | None = None) -> MeetingLink:
    links = meeting_links(description, own_host)
    assert len(links) == 1, links
    return links[0]


@pytest.mark.parametrize(
    ("url", "document_type"),
    [
        (CLERK, "agenda"),
        (CIVICWEB, None),  # one file, and nothing says which kind
        (IQM2, "agenda"),
        (BOARDDOCS, None),
        (VERMONT, "agenda"),
    ],
)
def test_one_meeting_addresses_are_kept_as_written(url, document_type):
    assert meeting_links(url) == [MeetingLink(url, document_type)]


@pytest.mark.parametrize(
    "url",
    [
        "https://www.cityofavenal.gov/agendacenter",
        "https://www.americancanyon.gov/Work/Local-Government/City-Hall/City-Clerk/Meetings-Agendas",
        "https://lafayette.in.gov/AgendaCenter",
        "https://www.durhamnc.gov/AgendaCenter/City-Council-4",
        "https://marquettemi.portal.civicclerk.com/",
        "https://humboldt.legistar.com/Calendar.aspx",
        "https://baldwincountyal.legistar.com",
        "https://richmondva.legistar.com/LegislationDetail.aspx?ID=7356460&GUID=6E2036AC",
        "https://hobokennj.iqm2.com/Citizens/Default.aspx",
        "https://hobokennj.iqm2.com/Citizens/D",
        "https://go.boarddocs.com/tx/austinisd/Board.nsf/Public",
        "http://costamesa.granicus.com/player/",
        "https://hillsboroughcounty.granicus.com/ViewPublisher.php?view_id=1",
        "https://brookhavenga.primegov.com/public/portal",
        "https://marquette.novusagenda.com/Agendapublic/",
        "https://simbli.eboardsolutions.com/SB_Meetings/SB_MeetingListing.aspx?S=36031983",
        "https://meetings.boardbook.org/Public/Organization/1051",
        "https://meetings.boardbook.org/Documents/FileViewerOrPublic/1051?file=14754805",
        "https://meetings.boardbook.org/Public/DownloadAgenda/1276?meeting=1",
        "https://victoriatx.new.swagit.com/videos/401161",
        "https://cityofx.civicweb.net/filepro/documents/?expanded=1",
        "https://cityofx.civicweb.net/Portal/MeetingTypeList.aspx",
        "https://city.gov/AgendaCenter/Search/?term=&CIDs=all",
        "https://www.cityx.gov/government/agendas.html",
        "https://www.cityx.gov/",
    ],
)
def test_general_pages_are_left_out(url):
    assert meeting_links(f"Agenda: {url}") == []


@pytest.mark.parametrize(
    ("description", "document_type"),
    [
        (f"Agenda PDF: {CIVICWEB}", "agenda"),
        (f"Minutes HTML: {CIVICWEB}", "minutes"),
        (f"The agenda for this meeting can be found here:\n{CIVICWEB}", "agenda"),
        (f"10. Approval of Minutes Adjournment Agenda HTML: {CIVICWEB}", "agenda"),
        (f"Agenda packet: {CIVICWEB}", "packet"),
        (f"Meeting packet: {CIVICWEB}", "packet"),
        (f"Agendas and minutes: {CIVICWEB}", None),
        (f"Speakers have 3 minutes. {CIVICWEB}", None),
        (f'<p><a href="{CIVICWEB}">View the Agenda</a></p>', "agenda"),
        (f'Minutes: <a href="{CIVICWEB}">{CIVICWEB}</a>', "minutes"),
    ],
)
def test_the_words_beside_a_link_say_its_type(description, document_type):
    assert _one(description) == MeetingLink(CIVICWEB, document_type)


def test_each_link_gets_its_own_words():
    description = f"Agenda: {CLERK}<br />Minutes: {CIVICWEB}<br />Watch: https://youtu.be/abc12345678"
    assert meeting_links(description) == [
        MeetingLink(CLERK, "agenda"),
        MeetingLink(CIVICWEB, "minutes"),
    ]
    anchors = f'<a href="{BOARDDOCS}">Agenda</a> | <a href="{CIVICWEB}">Minutes</a>'
    assert [x.document_type for x in meeting_links(anchors)] == ["agenda", "minutes"]


def test_a_second_mention_adds_the_type_and_no_duplicate():
    assert meeting_links(f"{CIVICWEB}\n\nAgenda: {CIVICWEB}") == [MeetingLink(CIVICWEB, "agenda")]


@pytest.mark.parametrize(
    "words",
    [
        "Next meeting agenda:",
        "Agenda for the next meeting:",
        "Previous minutes:",
        "Minutes from the last meeting:",
        "Upcoming meeting:",
        "Next City Council meeting agenda:",
        "Next Select Board meeting agenda:",
        "Agenda for the next City Council meeting:",
        "Minutes of the previous City Council meeting:",
        "Minutes from the last Planning & Zoning Commission meeting:",
        "Next City Council meeting:",
        "Next meeting’s agenda:",
        "Last month's meeting minutes:",
    ],
)
def test_another_meetings_link_is_left_out(words):
    assert meeting_links(f"{words} {CLERK}") == []


def test_words_about_other_dates_on_the_same_line_do_not_drop_the_agenda():
    assert _one(f"Adjourn. Upcoming meeting dates Agenda HTML: {CIVICWEB}").document_type == "agenda"
    assert _one(f"Last night's meeting agenda: {CIVICWEB}").document_type == "agenda"


@pytest.mark.parametrize(
    ("url", "document_type"),
    [
        ("https://www.amherstma.gov/AgendaCenter/ViewFile/Minutes/_06262026-23", "minutes"),
        ("https://www.cityx.gov/AgendaCenter/ViewFile/Agenda/_10082026-2548?packet=true", "packet"),
        ("https://x.api.civicclerk.com/v1/Meetings/GetMeetingFileStream(fileId=54,plainText=false)", None),
        ("https://x.portal.civicclerk.com/event/5731/files", None),
        ("https://x.portal.civicclerk.com/event/5731/files/agendapacket/9", "packet"),
        ("https://phila.legistar.com/View.ashx?M=A&ID=1386370&GUID=D3ABFD9D", "agenda"),
        ("https://phila.legistar.com/View.ashx?M=M&ID=1386370&GUID=D3ABFD9D", "minutes"),
        ("https://phila.legistar.com/MeetingDetail.aspx?ID=1417030&GUID=361F&Options=info-&Search=", None),
        ("https://legistar.council.nyc.gov/View.ashx?M=A&ID=5&GUID=AB", "agenda"),
        ("https://x.granicus.com/AgendaViewer.php?view_id=1&clip_id=2467", "agenda"),
        ("https://x.granicus.com/GeneratedAgendaViewer.php?view_id=21&event_id=7690", "agenda"),
        ("https://x.granicus.com/MinutesViewer.php?view_id=1&clip_id=992&doc_id=2ab7", "minutes"),
        ("https://x.iqm2.com/Citizens/Detail_Meeting.aspx?ID=1793", None),
        ("https://cambridgema.primegov.com/Portal/Meeting?meetingTemplateId=12976", None),
        ("https://x.primegov.com/Public/CompiledDocument?meetingTemplateId=845&compileOutputType=1", None),
        ("https://x.civicweb.net/Portal/MeetingInformation.aspx?Org=Cal&Id=9141", None),
        ("https://pub-x.escribemeetings.com/Meeting.aspx?Id=b168af03-892f&Agenda=Agenda&lang=English", "agenda"),
        ("https://pub-x.escribemeetings.com/Meeting.aspx?Id=b168af03-892f&Agenda=PostMinutes", "minutes"),
        ("https://x.novusagenda.com/agendapublic/MeetingView.aspx?MeetingID=17&doctype=Agenda", "agenda"),
        ("https://x-ga.municodemeetings.com/bc-citycouncil/page/council-meeting-31", None),
        (
            "https://x-ca.municodemeetings.com/sites/x/files/fileattachments/meeting/1/cc_11032026_minutes.pdf",
            "minutes",
        ),
        (
            "https://x.legistar1.com/x/meetings/2026/12/1095_A_Board_26-12-08_Meeting_Agenda.pdf",
            None,
        ),
        ("https://bedfordtx.swagit.com/videos/133403/agenda", "agenda"),
        ("https://meetings.boardbook.org/Public/Agenda/1051?meeting=710664", "agenda"),
        ("https://meetings.boardbook.org/Public/Minutes/1051?meeting=710664", "minutes"),
        ("https://simbli.eboardsolutions.com/SB_Meetings/ViewMeeting.aspx?S=150145&MID=28378", "agenda"),
        ("https://simbli.eboardsolutions.com/SB_Meetings/ViewMeeting.aspx?S=150145&MID=28378&T=1", "minutes"),
        ("https://www.thayerks.com/wp-content/uploads/2026/09/09_02_26_Agenda.pdf", None),
    ],
)
def test_platform_shapes(url, document_type):
    found = meeting_links(url)
    # legistar1.com isn't on the list of hosts, and thayerks.com isn't the government's own site here
    host = urlsplit(url).hostname or ""
    if host.endswith(".legistar1.com") or host == "www.thayerks.com":
        assert found == []
    else:
        assert found == [MeetingLink(url, document_type)]


@pytest.mark.parametrize(
    ("url", "own", "document_type"),
    [
        ("https://www.ridgewoodnj.net/AgendaCenter/ViewFile/Agenda/_10082026-2548", "ridgewoodnj.net", "agenda"),
        ("https://www.cityx.org/AgendaCenter/ViewFile/Agenda/_10082026-2548?packet=true", "cityx.org", "packet"),
    ],
)
def test_agenda_center_on_a_com_or_org_site_needs_the_places_website(url, own, document_type):
    assert meeting_links(url, own) == [MeetingLink(url, document_type)]
    assert meeting_links(url) == []


def test_the_governments_own_website():
    url = "https://www.thayerks.com/wp-content/uploads/2026/09/09_02_26_Agenda.pdf"
    for own in ("thayerks.com", "www.thayerks.com", "https://thayerks.com/city-hall"):
        assert meeting_links(url, own) == [MeetingLink(url, "agenda")]
    assert meeting_links(url, "otherks.com") == []
    assert meeting_links(url.replace("www.thayerks.com", "notthayerks.com"), "thayerks.com") == []


@pytest.mark.parametrize(
    ("url", "words", "document_type"),
    [
        ("https://www.co.fulton.pa.us/files/2026-07-07%20Commissioners%27%20Minutes.pdf", "", "minutes"),
        ("https://www.cityx.gov/DocumentCenter/View/5159", "Agenda:", "agenda"),
        ("https://www.cityx.gov/DocumentCenter/View/123/City-Council-Agenda-1-5-2026", "", "agenda"),
        ("https://www.cityx.gov/home/showpublisheddocument/49767/6391973", "Minutes:", "minutes"),
        ("https://www.cityx.gov/Archive.aspx?ADID=42", "Agenda:", "agenda"),
    ],
)
def test_government_document_files(url, words, document_type):
    assert meeting_links(f"{words} {url}") == [MeetingLink(url, document_type)]


@pytest.mark.parametrize(
    "description",
    [
        "Budget: https://www.cityx.gov/files/2026-budget.pdf",
        "Agenda request form: https://www.cityx.gov/files/agenda-2026.pdf",
        "https://www.cityx.gov/files/2026/agenda-item-request.pdf",
        "https://www.cityx.gov/files/2026-meeting-schedule-agenda.pdf",
        "Agenda item 5 staff report https://www.cityx.gov/files/5-2026.pdf",
        "Follow along with the latest agenda here: https://www.cityx.gov/getmedia/f33/Comm-Board-Agenda.pdf",
        "All agendas: https://www.cityx.gov/files/2026.pdf",
        "Agenda: https://www.cityx.gov/docs/agenda.pdf",  # no date or number: a standing link
        "Agenda: https://www.cityx.gov/DocumentCenter/View/99",  # kept
    ],
)
def test_files_that_are_not_one_meetings_record(description):
    expected = 1 if "DocumentCenter" in description else 0
    assert len(meeting_links(description)) == expected


@pytest.mark.parametrize(
    "url",
    [
        "https://bit.ly/3abcdef",
        "https://tinyurl.com/agenda2026",
        "https://go.usa.gov/xyz",
        "https://drive.google.com/file/d/1abc/view?agenda=2026.pdf",
        "https://docs.google.com/document/d/1abc/agenda.pdf",
        "https://www.dropbox.com/s/abc/agenda-2026.pdf",
        "https://www.facebook.com/cityx/posts/agenda-2026.pdf",
        "https://example.com/event/485/files/agenda/1268",
        "https://civicclerk.com.evil.example/event/485/files/agenda/1268",
        "https://notcivicclerk.com/event/485/files/agenda/1268",
        "https://www.cityx.gov@evil.example/AgendaCenter/ViewFile/Agenda/_01052026-260",
        "https://evil.example\\@x.civicclerk.com/event/485/files/agenda/1268",
        "https://adult-videos.example/agenda-2026.pdf",
        "https://linktr.us/agenda-2026.pdf",
        "ftp://www.cityx.gov/agenda-2026.pdf",
        "https://adult-videos.example/AgendaCenter/ViewFile/Agenda/_01052026-260",
        "https://rb.gy/AgendaCenter/ViewFile/Agenda/_01052026-260",
        "https://mega.nz/AgendaCenter/ViewFile/Agenda/_01052026-260",
        "https://10.0.0.1.nip.io/AgendaCenter/ViewFile/Agenda/_01052026-260",
    ],
)
def test_other_hosts_are_never_returned(url):
    assert meeting_links(f"Agenda: {url}") == []


def test_a_shared_address_is_never_taken_as_the_own_website():
    for own in (
        "https://www.facebook.com/cityx",
        "sites.google.com/view/x",
        "bit.ly",
        "weebly.com",
        "https://www.in.gov/towns/argos/",
        "mass.gov",
        "https://www.townweb.com/townx",
    ):
        assert own_website_host(own) is None
    assert own_website_host("https://cityx.weebly.com/") == "cityx.weebly.com"
    assert meeting_links("Agenda: https://www.facebook.com/x/agenda-2026.pdf", "facebook.com") == []


@pytest.mark.parametrize("end", [".", ",", ")", "!", '"', ">", "”", ")."])
def test_trailing_punctuation_is_dropped(end):
    assert _one(f"(Agenda: {CLERK}{end}").url == CLERK


def test_brackets_that_belong_to_the_address_stay():
    url = "https://x.api.civicclerk.com/v1/Meetings/GetMeetingFileStream(fileId=54,plainText=false)"
    assert _one(f"(Agenda: {url})").url == url


def test_tracking_is_removed_and_the_rest_is_left_alone():
    dirty = "https://x.primegov.com/Portal/Meeting?utm_source=yt&meetingTemplateId=7&fbclid=abc"
    assert _one(dirty).url == "https://x.primegov.com/Portal/Meeting?meetingTemplateId=7"


def test_html_entities_are_read_and_address_parameters_are_not_mistaken_for_them():
    escaped = IQM2.replace("&", "&amp;")
    assert _one(f"Agenda: {escaped}").url == IQM2
    assert _one(f"Agenda: {IQM2.replace('&', '&amp;amp;')}").url == IQM2
    sect = "https://x.primegov.com/Portal/Meeting?meetingTemplateId=7&section=2&copy=1"
    assert _one(sect).url == sect
    assert _one(f"&lt;a href=&quot;{CLERK}&quot;&gt;Agenda&lt;/a&gt;").url == CLERK


@pytest.mark.parametrize(
    "url",
    [
        "https://www.cityx.gov/AgendaCenter/ViewFile/Agenda/_01052026-260...",
        "https://x.portal.civicclerk.com/event/485/files/agenda/12…",
    ],
)
def test_a_cut_off_address_is_left_out(url):
    assert meeting_links(f"Agenda: {url}") == []


def test_nothing_to_read():
    assert meeting_links(None) == []
    assert meeting_links("") == []
    assert meeting_links("The council met. No link. Agenda: www.cityx.gov http://") == []
    assert host_of("") is None and host_of("http://[bad") is None


@pytest.mark.parametrize(
    "path",
    [
        "/agendas/2026/budget.pdf",
        "/agendas/2026/zoning-map.pdf",
        "/minutes/2026/flyer-1.pdf",
        "/agenda-packets/2026/contract.pdf",
        "/agendas/2026/map-01052026.pdf",
    ],
)
@pytest.mark.parametrize("words", ["", "Budget: ", "Zoning map: ", "Contract: "])
def test_a_folder_name_does_not_type_an_unrelated_file(path, words):
    assert meeting_links(f"{words}https://www.cityx.gov{path}") == []


@pytest.mark.parametrize(
    ("path", "document_type"),
    [
        ("/agendas/2026/01-05.pdf", "agenda"),
        ("/minutes/2026/january-5th-2026.pdf", "minutes"),
        ("/agenda-packets/2026/monday_01052026.pdf", "packet"),
    ],
)
def test_a_folder_types_a_file_named_only_by_its_date(path, document_type):
    url = f"https://www.cityx.gov{path}"
    assert meeting_links(url) == [MeetingLink(url, document_type)]


def test_the_words_beside_a_link_type_a_file_in_a_folder():
    url = "https://www.cityx.gov/agendas/2026/cc-01052026.pdf"
    assert meeting_links(url) == []
    assert meeting_links(f"Agenda: {url}") == [MeetingLink(url, "agenda")]


ONE = "https://cityofx.civicweb.net/document/1"
TWO = "https://cityofx.civicweb.net/document/2"


@pytest.mark.parametrize(
    "description",
    [
        f"{ONE} - Agenda\n{TWO} - Minutes",
        f"{ONE} (Agenda)\n{TWO} (Minutes)",
        f"{ONE} - Agenda {TWO} - Minutes",
        f"{ONE} (Agenda) {TWO} (Minutes)",
        f"{ONE} | Agenda, {TWO} | Minutes.",
        f"{ONE} Agenda\n{TWO} Minutes",
        f"<ul><li>{ONE} - Agenda</li><li>{TWO} - Minutes</li></ul>",
    ],
)
def test_a_label_after_an_address_is_that_addresses_own(description):
    assert meeting_links(description) == [MeetingLink(ONE, "agenda"), MeetingLink(TWO, "minutes")]


@pytest.mark.parametrize(
    "description",
    [
        f"{ONE} | Agenda: {TWO}",
        f"{ONE} - Agenda - {TWO}",
        f"{ONE}\nAgenda\n{TWO}",
        f"{ONE} - Agenda for this meeting: {TWO}",
    ],
)
def test_a_label_before_an_address_still_belongs_to_it(description):
    assert meeting_links(description) == [MeetingLink(ONE, None), MeetingLink(TWO, "agenda")]


def test_a_label_between_two_addresses_that_could_be_either_goes_to_neither():
    assert meeting_links(f"{ONE} | Agenda {TWO}") == [MeetingLink(ONE, None), MeetingLink(TWO, None)]


@pytest.mark.parametrize(
    "description",
    [f"Agenda {ONE} Minutes {TWO}", f"Agenda: {ONE} Minutes: {TWO}", f"Agenda - {ONE} | Minutes - {TWO}"],
)
def test_labels_that_lead_their_addresses_on_one_line(description):
    assert meeting_links(description) == [MeetingLink(ONE, "agenda"), MeetingLink(TWO, "minutes")]


def test_a_chain_that_could_be_read_either_way_gives_the_first_two_nothing():
    third = "https://cityofx.civicweb.net/document/3"
    found = meeting_links(f"{ONE} - Agenda {TWO} - Minutes {third}")
    assert [x.document_type for x in found[:2]] == [None, None]


def test_an_earlier_meetings_label_after_an_address_stays_with_it():
    assert meeting_links(f"{ONE} - Previous Minutes\n{TWO} - Agenda") == [MeetingLink(TWO, "agenda")]


@pytest.mark.parametrize(
    "path",
    [
        "/files/latest-agenda.pdf",
        "/files/1/latest-agenda.pdf",
        "/files/1/current_agenda.pdf",
        "/files/1/CurrentAgenda.pdf",
        "/files/1/LatestMinutes.pdf",
        "/files/2025-minutes.pdf",
        "/uploads/2026/01/2025-minutes.pdf",
        "/files/2025%20Minutes.pdf",
        "/files/2026/agenda.pdf",
        "/images/ZHB_March_Agenda.pdf",  # no year: the next March's file takes its place
        "/DocumentCenter/View/12/2026-Meeting-Agendas",
        "/DocumentCenter/View/12/2025-Minutes",
        "/files/AgendaRequestForm2026.pdf",
        "/files/01/AgendaRequestForm2026.pdf",
        "/agendas/MeetingSchedule2026.pdf",
        "/agendas/1/MeetingSchedule2026.pdf",
        "/files/1/MeetingCalendar2026.pdf",
        "/files/1/AgendaTemplate.pdf",
        "/files/1/SpeakerForm_agenda.pdf",
    ],
)
def test_standing_many_meeting_and_form_files_are_left_out(path):
    assert meeting_links(f"Agenda: https://www.cityx.gov{path}") == []


@pytest.mark.parametrize(
    "path",
    [
        "/files/agenda-01052026.pdf",
        "/files/rescheduled-meeting-agenda-1-5-26.pdf",
        "/files/RescheduledAgenda01052026.pdf",
        "/files/police-reform-committee-agenda-1-5-26.pdf",
        "/files/InformationalMeetingAgenda01052026.pdf",
        "/files/june-2026-agenda.pdf",
        "/files/12/CityCouncilAgenda.pdf",
    ],
)
def test_one_meetings_files_are_still_kept(path):
    url = f"https://www.cityx.gov{path}"
    assert meeting_links(url) == [MeetingLink(url, "agenda")]
