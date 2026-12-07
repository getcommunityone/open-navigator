"""Every public object the publish tool met on 2026-12-07 is classified (#2416)."""

from hosting.neon import sync_public_to_neon as sync

UNCLASSIFIED_2026_12_07 = {
    "alpr_camera", "ballot_measure_data_center", "ballot_measure_result", "ballot_measure_topic_link",
    "conference", "conference_topic_link", "data_center_community_action",
    "data_center_community_action_source", "federal_award", "geography_columns", "geometry_columns",
    "homeless_resource", "jurisdiction_public_payroll", "meeting_headline", "meeting_openpublica",
    "meeting_topic_link", "meeting_video_jurisdiction", "meeting_vote", "organization_event", "person_claim",
    "person_profile_edit", "proposition_area_summary", "proposition_meeting_reading",
    "proposition_place_summary", "proximity_alerts", "public_service_link", "spatial_ref_sys",
    "student_event_video", "topic_legislation_bill", "topic_legislation_category", "topic_organization",
    "topic_organization_count", "topic_organization_serving", "topic_place_meeting", "topic_place_ranking",
    "topic_upcoming", "transcript_to_analyze", "viral_meeting_signal",
}  # fmt: skip

LISTS = {
    "CIVIC_SERVING": sync.CIVIC_SERVING,
    "LAKEBASE_SERVING": sync.LAKEBASE_SERVING,
    "RUNTIME_OWNED": sync.RUNTIME_OWNED,
    "NON_SERVING": sync.NON_SERVING,
    "DEDICATED_LOADER": sync.DEDICATED_LOADER,
}


def test_all_38_are_classified():
    classified = set().union(*LISTS.values())
    assert len(UNCLASSIFIED_2026_12_07) == 38
    assert UNCLASSIFIED_2026_12_07 <= classified, UNCLASSIFIED_2026_12_07 - classified


def test_lists_do_not_overlap():
    names = list(LISTS)
    for i, a in enumerate(names):
        for b in names[i + 1 :]:
            assert not (LISTS[a] & LISTS[b]), (a, b, LISTS[a] & LISTS[b])


def test_app_written_tables_are_never_served():
    for t in ("person_claim", "person_profile_edit", "proximity_alerts"):
        assert t in sync.RUNTIME_OWNED
        assert t not in sync.serving_set("lakebase")


def test_lakebase_gets_the_extra_served_tables_and_neon_does_not():
    for t in ("meeting_headline", "public_service_link", "homeless_resource"):
        assert t in sync.serving_set("lakebase")
        assert t not in sync.serving_set("prod")
        assert t not in sync.serving_set("dev")
    assert sync.CIVIC_SERVING <= sync.serving_set("lakebase")
    assert sync.serving_set("prod") == sync.CIVIC_SERVING
