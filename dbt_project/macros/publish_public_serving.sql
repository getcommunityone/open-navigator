{% macro publish_public_serving() %}
{#-
    Publish the PUBLIC serving layer. The full warehouse lives in `gold`; the
    public API reads ONLY the relations below.

    TWO MODES (var: public_serving_mode, default 'view'):

      * 'view' (DEFAULT — dev / unchanged):
        Each served relation is a thin view over gold
        (CREATE OR REPLACE VIEW public.x AS SELECT ... FROM gold.x). A plain
        (non-security_barrier) view is inlined by the planner, so each view reuses
        the gold base table's indexes (FTS GIN / trigram) — no perf regression —
        and a SELECT * view auto-tracks additive columns. The public schema stays
        tiny (~1 MB) but the public API TRANSITIVELY reads gold.

      * 'materialize' (Neon-scoped self-contained TABLES):
        Each served relation becomes a standalone TABLE in public, populated with
        the SAME Neon serving scope the `neon` dbt target / sync loaders enforce
        (analyzed-only event/event_documents; top-2-per-jurisdiction org graph;
        org-linked grants; transcript full-text dropped). public no longer
        references gold at all, so an API running with search_path=public is a
        self-contained, Neon-sized serving layer. Essential serving indexes
        (FTS GIN / trigram / PK) are recreated on the public tables because, as
        standalone tables, they can no longer borrow gold's indexes.

        Build it:
            dbt run-operation publish_public_serving \
                --vars '{public_serving_mode: materialize}'

    This macro is the SINGLE SOURCE OF TRUTH for what the public API may read. To
    add/remove a public relation, edit `served` (or `projections`) below. Fired
    from on-run-end after every `dbt run` in the default 'view' mode (idempotent
    CREATE OR REPLACE), and runnable on demand:

        dbt run-operation publish_public_serving

    Privacy posture (identical in both modes):
      * The person-graph PII (mdm_person, mdm_bridge_person_*, organization_
        nonprofit_compensation) is deliberately ABSENT — it is gold-only / private.
      * `contact_official` ("leaders") serves CURRENT officials' official email
        and phone (owner, 2026-12-07, #2363): from OpenStates, the government's
        own pages, or the curated override seed. A former official's contacts,
        and any personal mailbox (free-mail domains), are NULL.
      * `person_government` is published PII/PHI-LIGHT: the per-person contact
        fields (email, phone) are REDACTED to NULL. Officials' name/title/office/jurisdiction/party/district/photo/bio
        remain (public-figure role data). Column shape is preserved (NULL::text
        aliases) so API queries selecting email/phone keep working — they get NULL.
        `person_government.email_sha256` (a one-way hash of the email) IS kept so
        the profile-claim API (#1062) can match a signed-in user's email without
        reading the address. See projections[...] below.
-#}
{%- if not execute -%}{{ return('') }}{%- endif -%}

{%- set mode = var('public_serving_mode', 'view') -%}

{#- ===================================================================
    LAUNCH SCOPE (var: public_serving_launch_scope, default false).

    The product launches in 4 counties only. When this var is OFF the macro
    behaves EXACTLY as before (regression-safe). When ON, every served
    relation's computed body is WRAPPED:

        select * from (<body>) _s where <predicate>

    Because both the view and materialize modes compute a `body` string, the
    wrap applies uniformly to both. The wrap is layered ON TOP of the
    neon_bodies slimming, so e.g. grant = (top-2-org-graph) ∩ launch states.

    The geoid IN-list (95 launch places + 4 county FIPS + 4 state FIPS, all
    confirmed present in jurisdictions.geoid) is resolved ONCE at macro start
    from bronze and inlined as SQL literals — public views never depend on
    bronze. Launch states / county FIPS are overridable vars.

    Relations whose predicate map entry is absent are left UNFILTERED (small
    national reference tables, or tables already slimmed by a neon body and
    carrying no usable geo key). See launch_predicates below.
    =================================================================== -#}
{%- set launch_scope = var('public_serving_launch_scope', false) -%}
{%- set launch_states = var('launch_states', ['AL', 'GA', 'MA', 'WA']) -%}
{%- set launch_county_fips = var('launch_county_fips', ['01125', '13121', '25025', '53033']) -%}

{#- Built only when scope is on: literal IN-list fragments. -#}
{%- set geoid_in_list = '' -%}
{%- set state_in_list = '' -%}

{%- if launch_scope and execute -%}
  {#- State-code literal list: ('AL','GA',...) -#}
  {%- set _sc = [] -%}
  {%- for s in launch_states -%}{%- do _sc.append("'" ~ s ~ "'") -%}{%- endfor -%}
  {%- set state_in_list = '(' ~ (_sc | join(', ')) ~ ')' -%}

  {#- State FIPS = first 2 chars of each county FIPS (e.g. 01125 -> 01). -#}
  {%- set _state_fips = [] -%}
  {%- for cf in launch_county_fips -%}
    {%- set sf = cf[:2] -%}
    {%- if sf not in _state_fips -%}{%- do _state_fips.append(sf) -%}{%- endif -%}
  {%- endfor -%}

  {#- Resolve the 95 launch place geoids from bronze, ONCE. -#}
  {%- set _cf_lits = [] -%}
  {%- for cf in launch_county_fips -%}{%- do _cf_lits.append("'" ~ cf ~ "'") -%}{%- endfor -%}
  {%- set _geo_q -%}
    select geoid from bronze.bronze_jurisdictions_county_fips_enriched
    where county_fips_code in ({{ _cf_lits | join(', ') }})
  {%- endset -%}
  {%- set _geo_res = run_query(_geo_q) -%}
  {%- set _geoids = [] -%}
  {%- if _geo_res and _geo_res.rows -%}
    {%- for r in _geo_res.rows -%}
      {%- if r[0] is not none -%}{%- do _geoids.append(r[0]) -%}{%- endif -%}
    {%- endfor -%}
  {%- endif -%}
  {#- geoid set = places + county FIPS + state FIPS (so county/state-level
      jurisdiction rows survive the place-strict geoid filter). -#}
  {%- for cf in launch_county_fips -%}{%- if cf not in _geoids -%}{%- do _geoids.append(cf) -%}{%- endif -%}{%- endfor -%}
  {%- for sf in _state_fips -%}{%- if sf not in _geoids -%}{%- do _geoids.append(sf) -%}{%- endif -%}{%- endfor -%}
  {%- set _geo_lits = [] -%}
  {%- for g in _geoids -%}{%- do _geo_lits.append("'" ~ g ~ "'") -%}{%- endfor -%}
  {%- set geoid_in_list = '(' ~ (_geo_lits | join(', ')) ~ ')' -%}
  {{ log("publish_public_serving: launch scope ON — " ~ (_geoids | length) ~ " geoids, states " ~ state_in_list, info=true) }}
{%- endif -%}

{#- Per-relation launch-scope predicate map. The VALUE is a boolean SQL
    expression evaluated against the wrapped body alias `_s`. Placeholders
    {{geoids}} and {{states}} are substituted with the inlined literal lists.
    Every column referenced below was verified to exist in the gold relation
    via information_schema. Relations NOT listed here are left unfiltered.

    Tiers:
      * PLACE  (strict geoid set): jurisdictions, civic_jurisdiction.
      * CIVIC  (state_code IN states): all event_* / jurisdiction_* / browse /
               item / officials relations that carry state_code.
      * NATIONAL graph (state_code IN states): grant (either endpoint),
               mdm_organization, bills.

    jurisdiction_finance_category has no state column but FK-references
    jurisdiction_finance; it is scoped via jurisdiction_finance_id to the
    state-scoped finance set (see entry below).

    Left UNFILTERED (no usable geo column / already slimmed by neon body, noted
    in summary): mdm_organization_nonprofit and mdm_bridge_org_jurisdiction
    (already inner-joined to the top-2 kept-org set by their neon bodies),
    jurisdiction_document (jurisdiction_id is a slug, tiny seed table), and all
    national reference tables (cpi_annual, state_sales_tax_rate, tag,
    opportunity_atlas_*national, nonprofit_sector_revenue, grant_opportunity,
    etc.). -#}
{%- set launch_predicates = {
    'jurisdictions':                       "_s.geoid in {{geoids}}",
    'civic_jurisdiction':                  "_s.geoid in {{geoids}}",
    'jurisdiction_meeting_source':          "_s.state_code in {{states}}",
    'jurisdiction_meeting_source_history':  "_s.state_code in {{states}}",
    'event':                               "_s.state_code in {{states}}",
    'event_meeting':                       "_s.state_code in {{states}}",
    'event_meeting_type':                  "_s.state_code in {{states}}",
    'event_decision':                      "_s.state_code in {{states}}",
    'event_documents':                     "_s.state_code in {{states}}",
    'event_meeting_document':              "_s.state_code in {{states}}",
    'event_analysis_provenance':           "_s.state_code in {{states}}",
    'event_bill':                          "_s.state_code in {{states}}",
    'event_financial_item':                "_s.state_code in {{states}}",
    'event_place_geocoded':                "_s.state_code in {{states}}",
    'event_topic':                         "_s.state_code in {{states}}",
    'event_uncontested_item':              "_s.state_code in {{states}}",
    'item_interestingness':                "_s.state_code in {{states}}",
    'item_flags':                          "_s.state_code in {{states}}",
    'contact_official':                    "_s.state_code in {{states}}",
    'person_government':                    "_s.state_code in {{states}}",
    'jurisdiction_state_aggregate':        "_s.state_code in {{states}}",
    'jurisdiction_finance':                "_s.state_code in {{states}}",
    'federal_award':                       "_s.state_code in {{states}}",
    'jurisdiction_federal_funding':        "_s.state_code in {{states}}",
    'opioid_settlement_spending':          "_s.state_code in {{states}}",
    'cdbg_allocation':                     "_s.state_code in {{states}}",
    'cdbg_activity_summary':               "_s.state_code in {{states}}",
    'jurisdiction_public_payroll':         "_s.state_code in {{states}}",
    'jurisdiction_public_payroll_latest':  "_s.state_code in {{states}}",
    'jurisdiction_finance_category':
        "_s.jurisdiction_finance_id in (select jurisdiction_finance_id "
        "from gold.jurisdiction_finance where state_code in {{states}})",
    'jurisdiction_mapping_analysis':       "_s.state_code in {{states}}",
    'jurisdiction_property_tax_rate':      "_s.state_code in {{states}}",
    'jurisdiction_minutes_publish_lag':    "_s.state_code in {{states}}",
    'rpt_bill_map_aggregate':              "_s.state_code in {{states}}",
    'topic_money_and_talk':                "_s.state_code in {{states}}",
    'place_money_and_talk':                "_s.state_code in {{states}}",
    'browse_transcript_count':             "_s.state_code in {{states}}",
    'browse_directory_summary':            "_s.state_code in {{states}}",
    'browse_entity_state_transcript_count':"_s.state_code in {{states}}",
    'meeting_browse':                      "_s.state_code in {{states}}",
    'meeting_topic_link':                  "_s.state_code in {{states}}",
    'meeting_question_link':               "_s.state_code in {{states}}",
    'question_instance':                   "_s.state_code in {{states}}",
    'question_transcript_link':            "_s.state_code in {{states}}",
    'topic_transcript_link':               "_s.state_code in {{states}}",
    'topic_document_link':                 "_s.state_code in {{states}}",
    'event_meeting_jurisdiction':          "_s.state_code in {{states}}",
    'topic_summary_link':                  "_s.state_code in {{states}}",
    'viral_meeting_signal':                "_s.state_code in {{states}}",
    'grant':                               "(_s.grantee_state_code in {{states}} or _s.grantor_state_code in {{states}})",
    'mdm_organization':                    "_s.state_code in {{states}}",
    'bills':                               "_s.state_code in {{states}}",
    'job_claim':                           "_s.state_code in {{states}}",
    'data_center_agenda_item':             "_s.state_code in {{states}}",
    'data_center_meeting_mention':         "_s.state_code in {{states}}",
    'segmented_meeting':                   "_s.state_code in {{states}}",
    'meeting_comment':                     "_s.state_code in {{states}}",
    'topic_place_comment':                 "_s.state_code in {{states}}",
    'meeting_speaker_position':            "_s.state_code in {{states}}",
    'governing_body':                      "_s.state_code in {{states}}",
    'meeting_speaker_topic_side':          "_s.state_code in {{states}}",
    'topic_place_ranking':                 "_s.state_code in {{states}}",
    'topic_heat_year':                     "(_s.state_code is null or _s.state_code in {{states}})",
    'topic_top_concern':                   "(_s.state_code is null or _s.state_code in {{states}})",
    'data_center_comment':                 "_s.state_code in {{states}}",
    'data_center_comment_place':
        "_s.data_center_comment_id in (select data_center_comment_id from gold.data_center_comment "
        "where state_code in {{states}})",
    'data_center_meeting_position':        "_s.state_code in {{states}}",
    'data_center_meeting_lean':            "_s.state_code in {{states}}",
    'topic_meeting_lean':                  "_s.state_code in {{states}}",
    'topic_place_meeting':                 "_s.state_code in {{states}}",
    'topic_meeting':                       "_s.state_code in {{states}}",
    'meeting_video_jurisdiction':          "_s.state_code in {{states}}",
    'meeting_openpublica':                 "_s.state_code in {{states}}",
    'openpublica_meeting_vote':            "_s.meeting_id in (select meeting_id from gold.meeting_openpublica where state_code in {{states}})",
    'meeting_source_map':                  "_s.state_code in {{states}}",
    'data_center_openpublica_comment':     "_s.state_code in {{states}}",
    'alpr_camera':                         "_s.state_code in {{states}}",
    'nearby_place':                        "_s.state_code in {{states}}",
    'outdoor_place':                       "_s.state_code in {{states}}",
    'zip_jurisdiction_overlap':            "_s.jurisdiction_id in (select jurisdiction_id from gold.jurisdictions where state_code in {{states}})",
    'special_districts':                   "_s.state_code in {{states}}",
    'zip_special_district_overlap':        "_s.jurisdiction_id in (select jurisdiction_id from gold.special_districts where state_code in {{states}})",
    'homeless_resource':                   "_s.state_code in {{states}}",
    'care_location':                       "_s.state_code in {{states}}",
    'fatal_crash':                         "_s.state_code in {{states}}",
    'entertainment_location':              "_s.state_code in {{states}}",
    'public_safety_station':               "_s.state_code in {{states}}",
    'facility_care_link':                  "_s.state_code in {{states}}",
    'place_law_area':                      "_s.state_code in {{states}}",
    'council_district':                    "_s.state_code in {{states}}",
    'legislative_district':                "_s.state_code in {{states}}",
    'legislative_district_member':         "_s.state_code in {{states}}",
    'place_topic_contact':                 "_s.state_code in {{states}}",
    'job_resource':                        "_s.state_code in {{states}}",
    'county_health_care_access':            "_s.state_code in {{states}}",
    'decision_clip':                       "_s.state_code in {{states}}",
    'decision_clip_topic':
        "_s.event_decision_id in (select event_decision_id from gold.decision_clip where state_code in {{states}})",
    'reel':                                "_s.state_code in {{states}}",
    'reel_topic':
        "_s.reel_id in (select reel_id from gold.reel where state_code in {{states}})",
    'reel_area':
        "_s.reel_id in (select reel_id from gold.reel where state_code in {{states}})",
    'census_tract_zip':                    "_s.state_code in {{states}}",
    'zip_census_area':                     "_s.state_code in {{states}}",
    'meeting_roll_call_item':              "_s.state_code in {{states}}",
    'meeting_roll_call':
        "_s.roll_call_item_id in (select roll_call_item_id from gold.meeting_roll_call_item where state_code in {{states}})",
    'meeting_roll_call_topic':
        "_s.roll_call_item_id in (select roll_call_item_id from gold.meeting_roll_call_item where state_code in {{states}})",
    'public_service_link':                 "_s.state_code in {{states}}",
    'resident_money_program':              "_s.state_code in {{states}}",
    'meeting_participation':               "_s.state_code in {{states}}",
    'proposition_meeting_reading':         "_s.state_code in {{states}}",
    'proposition_place_summary':           "_s.state_code in {{states}}",
    'proposition_area_summary':            "(_s.state_code is null or _s.state_code in {{states}})",
    'meeting_reading':                     "_s.state_code in {{states}}",
    'meeting_reading_vote':                "_s.state_code in {{states}}",
    'meeting_reading_side':                "_s.state_code in {{states}}",
    'meeting_reading_turn':                "_s.state_code in {{states}}",
    'meeting_reading_mention':             "_s.state_code in {{states}}",
    'meeting_place_tract':                 "_s.state_code in {{states}}",
    'meeting_entity_mention':              "_s.state_code in {{states}}",
    'meeting_decision_item':               "_s.state_code in {{states}}",
    'land_use_request':                    "_s.state_code in {{states}}",
    'land_use_request_argument':
        "_s.event_decision_id in (select event_decision_id from gold.land_use_request where state_code in {{states}})",
    'topic_place_reading':                 "_s.state_code in {{states}}",
    'topic_meeting_reading':               "_s.state_code in {{states}}",
    'topic_question_contest':              "_s.state_code in {{states}}",
    'meeting_reading_side_reason':         "_s.state_code in {{states}}",
    'topic_place_reason':                  "(_s.state_code is null or _s.state_code in {{states}})",
    'topic_place_reason_person':           "_s.state_code in {{states}}",
    'leader_question_argument':            "_s.state_code in {{states}}",
    'meeting_video_kind':
        "_s.video_id in (select video_id from gold.topic_transcript_link where state_code in {{states}} "
        "union select video_id from gold.data_center_meeting_mention where state_code in {{states}})",
    'student_event_video':
        "_s.video_id in (select video_id from gold.topic_transcript_link where state_code in {{states}})",
    'recorded_meeting_year':               "_s.state_code in {{states}}",
    'jurisdiction_contact':                "_s.state_code in {{states}}",
    'recorded_meeting_quarter':            "_s.state_code in {{states}}",
    'recorded_meeting_county':             "_s.state_code in {{states}}",
    'legislative_item':                    "_s.state_code in {{states}}",
    'local_legislation':                   "_s.state_code in {{states}}",
    'local_legislation_action':
        "_s.local_legislation_id in (select local_legislation_id from gold.local_legislation where state_code in {{states}})",
    'meeting_body_type':                   "_s.state_code in {{states}}",
    'trending_term':                       "(_s.state_code in {{states}} or _s.state_code is null)",
    'trending_term_evidence':              "_s.state_code in {{states}}",
    'topic_meeting_year':                  "_s.state_code in {{states}}",
    'topic_outcome_count':                 "(_s.state_code is null or _s.state_code in {{states}})",
    'data_center_public_comment':          "_s.state_code in {{states}}",
    'data_center_decision':                "_s.state_code in {{states}}",
    'topic_decision':                      "_s.state_code in {{states}}",
    'data_center_hearing_verified':        "_s.state_code in {{states}}",
    'decision_place_label':                "_s.state_code in {{states}}",
    'event_decision_home':                 "_s.state_code in {{states}}",
    'decision_nearby_data_center_site':    "_s.state_code in {{states}}",
    'decision_company_mention':
        "_s.event_decision_id in (select event_decision_id from gold.event_decision "
        "where state_code in {{states}})",
    'recent_transcribed_meeting':          "_s.state_code in {{states}}",
    'place_transcribed_meeting':           "_s.state_code in {{states}}",
    'place_platform_meeting':              "_s.state_code in {{states}}",
    'meeting_official_document':           "_s.state_code in {{states}}",
    'weekly_edition':
        "_s.jurisdiction_id in (select jurisdiction_id from gold.jurisdictions where state_code in {{states}})",
    'weekly_edition_item':
        "_s.jurisdiction_id in (select jurisdiction_id from gold.jurisdictions where state_code in {{states}})",
    'weekly_edition_live_item':
        "_s.jurisdiction_id in (select jurisdiction_id from gold.jurisdictions where state_code in {{states}})",
    'meeting_vote':                        "_s.state_code in {{states}}",
    'meeting_headline':
        "_s.video_id in (select video_id from gold.event_youtube_with_jurisdiction where state_code in {{states}})",
    'meeting_passage_speaker':
        "_s.video_id in (select video_id from gold.meeting_speaker_intro where state_code in {{states}})",
    'data_center_project':                 "(_s.state_code in {{states}} or _s.state_code is null)",
    'data_center_project_company':
        "_s.project_id in (select project_id from gold.data_center_project "
        "where state_code in {{states}} or state_code is null)",
    'data_center_project_jurisdiction':
        "_s.project_id in (select project_id from gold.data_center_project "
        "where state_code in {{states}} or state_code is null)",
    'data_center_project_figure':
        "_s.project_id in (select project_id from gold.data_center_project "
        "where state_code in {{states}} or state_code is null)",
    'data_center_project_mention':
        "_s.project_id in (select project_id from gold.data_center_project "
        "where state_code in {{states}} or state_code is null)",
    'data_center_community_event':         "(_s.state_code in {{states}} or _s.state_code is null)",
    'ballot_measure_data_center':          "_s.state_code in {{states}}",
    'data_center_community_action':        "(_s.state_code in {{states}} or _s.state_code = 'US')",
    'data_center_community_action_source':
        "_s.action_key in (select action_key from gold.data_center_community_action "
        "where state_code in {{states}} or state_code = 'US')",
    'data_center_community_event_source':
        "_s.community_event_id in (select community_event_id from gold.data_center_community_event "
        "where state_code in {{states}} or state_code is null)",
    'data_center_community_event_recording':
        "_s.community_event_id in (select community_event_id from gold.data_center_community_event "
        "where state_code in {{states}} or state_code is null)",
    'data_center_community_event_passage':
        "_s.community_event_id in (select community_event_id from gold.data_center_community_event "
        "where state_code in {{states}} or state_code is null)"
} -%}
{#- bill_sponsorship is DROPPED from serving entirely (removed from `served`):
    it has no state column and even scoped to the kept-bill set it is ~53 MB,
    which the under-500 MB budget can't afford. The sponsorship graph stays in
    gold (private warehouse); the public API does not read it. -#}


{%- set served = [
    'event', 'event_meeting', 'event_meeting_type', 'event_documents', 'event_meeting_document',
    'event_document_lexicon',
    'meeting_document', 'event_analysis_provenance', 'event_decision', 'event_decision_place', 'decision_speakers',
    'event_uncontested_item',
    'event_place_geocoded', 'event_financial_item', 'event_bill', 'event_topic',
    'contact_official', 'person_government', 'jurisdictions', 'civic_jurisdiction',
    'jurisdiction_county_crosswalk', 'jurisdiction_county', 'jurisdiction_contact',
    'jurisdiction_document', 'jurisdiction_finance', 'jurisdiction_finance_category',
    'jurisdiction_meeting_source', 'jurisdiction_meeting_source_history',
    'federal_award', 'jurisdiction_federal_funding', 'cdbg_allocation', 'cdbg_activity_summary',
    'opioid_settlement_spending',
    'jurisdiction_public_payroll', 'jurisdiction_public_payroll_latest',
    'jurisdiction_property_tax_rate', 'state_sales_tax_rate',
    'opportunity_atlas_mobility', 'opportunity_atlas_mobility_national',
    'jurisdiction_mapping_analysis',
    'jurisdiction_state_aggregate', 'jurisdiction_minutes_publish_lag',
    'grant', 'grant_opportunity', 'grants_workforce_keyword', 'funder_topic_state', 'foundation_application_info', 'tag', 'rpt_bill_map_aggregate',
    'bills',
    'cpi_annual',
    'item_interestingness', 'item_flags', 'nonprofit_sector_revenue',
    'topic_money_and_talk', 'place_money_and_talk', 'civicsearch_topic', 'place_nickname', 'place_loc_name',
    'meeting_internet_archive',
    'browse_transcript_count', 'browse_directory_summary',
    'browse_entity_state_transcript_count',
    'browse_entity_place_transcript_count',
    'mdm_organization', 'mdm_organization_nonprofit', 'mdm_bridge_org_jurisdiction',
    'mdm_bridge_event_analysis',
    'policy_question', 'canonical_argument', 'question_instance', 'instance_argument',
    'policy_question_relation', 'policy_question_trend', 'question_transcript_link',
    'meeting_browse', 'meeting_topic_link', 'meeting_question_link',
    'topic_transcript_link',
    'topic_document_link',
    'event_meeting_jurisdiction',
    'topic_summary_link',
    'meeting_headline',
    'meeting_vote',
    'viral_meeting_signal',
    'alpr_camera',
    'nearby_place',
    'outdoor_place',
    'special_districts',
    'homeless_resource',
    'continuum_of_care', 'continuum_of_care_jurisdiction',
    'business_program',
    'care_location',
    'fatal_crash',
    'entertainment_location',
    'public_safety_station',
    'facility_care_link',
    'hospital_ed_time',
    'hospital',
    'place_law_area',
    'council_district',
    'legislative_district', 'legislative_district_member',
    'place_topic_contact',
    'job_resource',
    'county_health_care_access',
    'decision_clip', 'decision_clip_topic',
    'reel', 'reel_topic', 'reel_area', 'reel_still', 'census_tract_zip', 'zip_census_area',
    'meeting_roll_call_item', 'meeting_roll_call', 'meeting_roll_call_topic',
    'public_service_link',
    'resident_money_program',
    'zip_centroid',
    'community_place',
    'zip_jurisdiction_overlap',
    'zip_special_district_overlap',
    'census_block_group',
    'job_claim', 'data_center_site', 'data_center_site_structure', 'hospital_structure', 'data_center_site_footprint', 'data_center_site_timeline', 'data_center_agenda_item', 'area_concern',
    'data_center_meeting_mention',
    'data_center_meeting_position', 'data_center_public_comment', 'data_center_decision',
    'data_center_hearing_verified',
    'decision_place_label', 'event_decision_home', 'decision_company_mention', 'decision_nearby_data_center_site',
    'recent_transcribed_meeting',
    'place_transcribed_meeting', 'place_platform_meeting', 'meeting_official_document',
    'mdm_organization_data_center', 'data_center_project', 'data_center_project_company',
    'data_center_project_jurisdiction', 'data_center_project_figure', 'data_center_project_mention',
    'data_center_community_event', 'data_center_community_event_source',
    'data_center_community_event_recording', 'data_center_community_event_passage',
    'ballot_measure_data_center', 'data_center_community_action', 'data_center_community_action_source',
    'mdm_organization_short_term_rental', 'short_term_rental_company_mention',
    'data_center_employment', 'data_center_job_source',
    'meeting_policy_question_jev',
    'topic_company', 'topic_company_mention',
    'topic_legislation_bill', 'topic_legislation_category',
    'public_school',
    'topic_upcoming', 'upcoming_meeting', 'meeting_participation', 'meeting_bill_link', 'ballot_measure_result', 'ballot_measure_topic_link',
    'topic_organization_serving', 'topic_organization_count', 'organization_event', 'local_event',
    'organization_meeting_mention',
    'conference', 'conference_topic_link', 'alpr_local_group', 'place_photo',
    'company_grant', 'patient_assistance_grant',
    'organization_profile',
    'business', 'business_mention',
    'person_government_term',
    'data_center_meeting_lean',
    'topic_meeting_lean',
    'topic_place_meeting',
    'meeting_video_jurisdiction',
    'meeting_openpublica', 'openpublica_meeting_vote', 'data_center_openpublica_comment',
    'meeting_source_map',
    'proposition_meeting_reading', 'proposition_place_summary', 'proposition_area_summary',
    'meeting_reading', 'meeting_reading_vote', 'meeting_reading_side', 'meeting_reading_turn', 'meeting_reading_mention', 'meeting_decision_item', 'land_use_request', 'land_use_request_argument', 'meeting_place_tract', 'meeting_entity_mention', 'topic_place_reading', 'topic_meeting_reading',
    'topic_question',
    'topic_question_contest',
    'topic_question_reason', 'meeting_reading_side_reason', 'topic_place_reason', 'topic_place_reason_person',
    'leader_question_argument',
    'meeting_video_kind',
    'student_event_video',
    'recorded_meeting_year',
    'recorded_meeting_quarter',
    'recorded_meeting_county',
    'legislative_item',
    'local_legislation',
    'local_legislation_action',
    'meeting_body_type',
    'topic_meeting_year',
    'topic_meeting',
    'topic_outcome_count',
    'segmented_meeting', 'meeting_speaker_position', 'meeting_comment', 'data_center_comment', 'data_center_comment_place',
    'meeting_passage_speaker', 'meeting_speaker_topic_side',
    'topic_place_ranking', 'topic_place_comment', 'topic_decision',
    'survey_measure', 'survey_area_estimate', 'survey_zcta_estimate',
    'research_work', 'research_author', 'research_work_author', 'research_work_use',
    'topic_heat_year', 'topic_top_concern',
    'governing_body', 'meeting_body', 'body_membership', 'council_member_term', 'body_recent_speaker', 'body_member_speaking',
    'trending_term', 'trending_term_evidence',
    'news_story', 'place_local_news', 'place_local_news_check',
    'weekly_edition', 'weekly_edition_item', 'weekly_edition_live_item'
] -%}

{#- Per-relation column projections. Anything not listed here is published as a
    full SELECT * pass-through. Use this to drop/redact PII before it reaches the
    public API. Applies to BOTH modes (view body / table body). -#}
{#- Private homes (#5560): event_place_geocoded, event_decision, event_decision_place, event_decision_home,
    decision_place_label and item_interestingness show a home by its Census tract, never its address or its own point.
    The bodies are in macros/served_home_area.sql. gold.event_place_home holds the addresses as slugs: never serve it. -#}
{#- Neon size trims (#493):
    * event_place_geocoded: only rows with coordinates. The decisions map and
      alerts read only latitude is not null; the ~84k ungeocoded mentions were
      31.6 MB of Neon's 512 MB.
    * event_decision: without the four diagram_* columns (13.1 MB on Neon), which
      no API route or page reads. An explicit list, so a new gold column must be
      added to served_event_decision to be served.
    * rpt_bill_map_aggregate, jurisdiction_finance_category (#557): only the columns
      trending.py and local_finance.py read; the id, code, rank, sample-title and
      load-time columns were never read (about 30 + 15 MB on Neon).
    * event_meeting_document (#557, #556): no stored content_tsv (search matches the
      same expression instead). Full body text only for documents that mention a data
      center (meeting_document_served_content_sql, indexed by ensure_search_indexes); the rest get left(content, 800)
      so Legistar agenda/minutes (~37 MB of body) fit the Neon budget (~15 MB target). -#}
{#- Speaker / comment slimming (#1389): gold keeps the full marts (the private API reads them), public serves only
    what api/routes/topics.py and api/routes/data_center_*.py read, so the Neon copy stays small.
    * meeting_comment: topics.py `com` CTE reads topic-named, named, adult public comments only
      (video_id, comment_index, speaker_display_name, topic_ids, jurisdiction); no comment text exists on the mart.
    * meeting_speaker_position: the data-center metrics and drill read only speakers who have a
      data_center_comment row; long cue_texts, counters and versions stay in gold.
    * meeting_speaker_turn: nothing reads it, so it is not published (see `served`).
    * meeting_speaker_topic_side (#1391): only the counted columns the caption facts read (topic, place, side, heat);
      not_sure readings are never counted, so they stay in gold. -#}
{#- meeting_body (#1486): gold keeps every matched meeting (168k rows); public serves, per body, the latest 25 meetings from the last 12 months (and always the latest 1, so a quiet body is
    not empty) and only the seven columns api/routes/governing_bodies.py reads. video_url is NULL when it is the plain YouTube
    watch link for video_id (the API rebuilds it). Totals per body stay in governing_body.meeting_count. -#}
{#- trending_term (#1399): gold keeps every scope x term; public serves only is_served (the top
    trending_served_per_sort of each sort per scope) and only the columns api/routes/trending_terms.py reads; the
    evidence keeps its key but drops its title and video_url (every row is a YouTube recording; the API builds the link from video_id).
    Together they stay under 3 MB. -#}
{%- set projections = {
    'meeting_reading_side':
        'select meeting_reading_side_id, video_id, prompt_version, proposition_slug, topic_id, side, quote_served, '
        'reason_words_served, quote_name_filter, turn_id, '
        'start_seconds, speaker_label, speaker_group, speaker_display, speaker_roster_confirmed, jurisdiction_id, '
        'state_code, state, video_url, loaded_at, person_id from gold.meeting_reading_side',
    'meeting_reading_side_reason':
        'select meeting_reading_side_id, reason_rank, video_id, proposition_slug, side, reason_kind, reason_id, '
        'family_slug, other_text, off_topic_slug, evidence_quote_served, evidence_turn_id, evidence_start_seconds, '
        'speaker_check, state_code, list_version, classifier_version, model, tagged_at, cause, moral_evaluation, '
        'representing_organization, representative_role, org_evidence_quote_served, master_org_id '
        'from gold.meeting_reading_side_reason',
    'trending_term':
        'select trending_term_id, scope_code, state_code, term_key, term, year_a, year_b, meetings_a, meetings_b, '
        'recorded_a, recorded_b, share_a, share_b, rise, n_meetings, n_jurisdictions, latest_meeting_date, '
        'hot_score, is_sensitive, rank_rising, rank_hot, rank_volume, is_served '
        'from gold.trending_term where is_served',
    'trending_term_evidence':
        'select trending_term_evidence_id, term_key, video_id, meeting_date, state_code, jurisdiction_name, excerpt, '
        'excerpt_source, start_seconds, speaker_display_name from gold.trending_term_evidence',
    'contact_official':
        'select id, full_name, title, jurisdiction, state_code, state, party, '
        'district, office, '
        'case when is_current is not false and email !~* $fm$@(gmail|googlemail|yahoo|ymail|hotmail|aol|outlook|icloud|me|mac|live|msn|comcast|att|sbcglobal|bellsouth|verizon|protonmail|proton)[.]$fm$ then email end as email, '
        'case when is_current is not false then phone end as phone, photo_url, '
        'biography, is_current, website_url, '
        'case when is_current is not false then email_source_url end as email_source_url from gold.contact_official',
    'person_government':
        'select person_id, master_person_id, full_name, title, jurisdiction, '
        'jurisdiction_id, office, state_code, state, party, district, '
        'null::text as email, email_sha256, null::text as phone, photo_url, '
        'biography, website_url, is_current from gold.person_government',
    'event_place_geocoded': served_event_place_geocoded(),
    'event_decision': served_event_decision(),
    'event_decision_place': served_event_decision_place(),
    'event_decision_home': served_event_decision_home(),
    'decision_place_label': served_decision_place_label(),
    'item_interestingness': served_item_interestingness(),
    'rpt_bill_map_aggregate':
        'select jurisdiction_id, state_code, subject, bill_count, recent_bill_count '
        'from gold.rpt_bill_map_aggregate',
    'jurisdiction_finance_category':
        'select jurisdiction_finance_id, category, amount, share_pct '
        'from gold.jurisdiction_finance_category',
    'event_meeting_document':
        'select event_meeting_document_id, event_meeting_id, jurisdiction_id, jurisdiction_type, census_geoid, '
        'state_code, state, document_type, document_url, doc_date, body_name, meeting_title, '
        ~ meeting_document_served_content_sql() ~ ' as content, '
        'word_count, source, created_at from gold.event_meeting_document',
    'meeting_comment':
        'select meeting_comment_id, video_id, meeting_date, jurisdiction_id, jurisdiction_name, state_code, state, '
        'comment_index, speaker_display_name, same_name_number, speaker_key, is_public_comment, possible_minor, topic_ids '
        'from gold.meeting_comment '
        'where is_public_comment and not coalesce(possible_minor, false) and speaker_display_name is not null '
        'and cardinality(topic_ids) > 0 '
        'and video_id in (select video_id from gold.topic_transcript_link)',
    'meeting_speaker_position':
        'select meeting_speaker_id, video_id, meeting_date, jurisdiction_id, jurisdiction_name, state_code, state, '
        'speaker_number, speaker_label, speaker_named, speaker_role, is_public_comment, possible_minor, '
        'segment_count, possible_name, attribution_method, attribution_confidence, attribution_tier, '
        'attribution_evidence, heat, heat_method, heat_confidence, stance_shape, shape_cue_text '
        'from gold.meeting_speaker_position '
        'where meeting_speaker_id in (select meeting_speaker_id from gold.data_center_comment)',
    'meeting_speaker_topic_side':
        'select meeting_speaker_id, topic_id, video_id, meeting_date, jurisdiction_id, jurisdiction_name, state_code, '
        'side, side_confidence, side_method, side_version, heat, heat_confidence '
        'from gold.meeting_speaker_topic_side where side <> \'not_sure\'',
    'meeting_body':
        'select governing_body_id, meeting_body_id, meeting_title, meeting_date, video_id, '
        'case when video_url = \'https://www.youtube.com/watch?v=\' || video_id then null else video_url end as video_url, '
        'event_meeting_id '
        'from (select mb.*, row_number() over (partition by governing_body_id '
        'order by meeting_date desc nulls last, meeting_body_id) as rn from gold.meeting_body mb) r '
        'where rn <= 25 and (rn <= 1 or meeting_date >= current_date - interval \'12 months\')'
} -%}

{#- ===================================================================
    NEON SERVING SCOPE (materialize mode only). These bodies reproduce, in
    plain SQL against gold, the EXACT `target.name == 'neon'` predicates in
    the dbt models / sync loaders — DO NOT invent new filters here:

      * event                -> models/marts/event.sql (analyzed_video_ids from
                                event_meeting; video_id parsed from video_url /
                                datasource_id exactly as mdm_bridge_event_analysis).
      * event_documents      -> models/marts/event_documents.sql (analyzed-scoped;
                                content + content_tsv NULLed, segments slimmed) and
                                hosting/neon/sync_event_documents_to_neon.py
                                (_ANALYZED_SCOPE_SQL).
      * mdm_organization     -> models/marts/serving_mdm_organization.sql
                                (top-2 orgs per jurisdiction by revenue).
      * mdm_organization_nonprofit / mdm_bridge_org_jurisdiction
                             -> serving_mdm_organization_nonprofit.sql /
                                serving_mdm_bridge_org_jurisdiction.sql
                                (inner-joined to the kept org set).
      * grant                -> serving_grant.sql (keep if either endpoint is a
                                kept org).

    A shared CTE chain is defined once (analyzed video ids; the kept-org set) and
    referenced by the bodies that need it.
    =================================================================== -#}

{%- set analyzed_cte -%}
with analyzed_video_ids as (
    select distinct nullif(trim(video_id), '') as video_id
    from gold.event_meeting
    where nullif(trim(video_id), '') is not null
)
{%- endset -%}

{#- kept-org CTE: top-2 orgs per jurisdiction by revenue/income/assets. -#}
{%- set kept_org_cte -%}
with org_revenue as (
    select
        b.jurisdiction_id,
        b.master_org_id,
        coalesce(np.revenue, np.income, np.assets, 0) as size_metric
    from gold.mdm_bridge_org_jurisdiction b
    left join gold.mdm_organization_nonprofit np
        on np.master_org_id = b.master_org_id
),
ranked as (
    select
        jurisdiction_id,
        master_org_id,
        row_number() over (
            partition by jurisdiction_id
            order by size_metric desc, master_org_id
        ) as juris_rank
    from org_revenue
),
kept_org_ids as (
    -- top-2 orgs per jurisdiction (was 10): shrinks grant + the 3 org-graph
    -- tables (mdm_organization, mdm_organization_nonprofit,
    -- mdm_bridge_org_jurisdiction) together to fit the serving layer under the
    -- Neon 512 MB free-tier cap. Measured launch-scoped total: ~498 MB at top-2
    -- (grant ~189 MB, the single largest table, is dominated by a handful of
    -- mega-grant orgs that survive any top-N cut — top-1 saves only ~34 MB while
    -- over-thinning the org graph to a single org per jurisdiction, so top-2 is
    -- the best size/coverage balance).
    select distinct master_org_id from ranked where juris_rank <= 2
)
{%- endset -%}

{#- Weekly editions in materialize mode (#3515): only the last N weeks (var weekly_edition_serving_weeks, default 52)
    are copied. Every week back to 2006 is 1.26M editions (~141 MB) and 3.27M lines (~1.4 GB) locally (2026-12-13),
    far over Neon's 0.5 GB budget; 52 weeks is 682,070 lines. Both tables use the same cut-off, so every served line
    keeps its edition (FK) and the API's previous/next links stay inside the window. The full archive stays in gold;
    view mode serves it all. -#}
{%- set edition_weeks = var('weekly_edition_serving_weeks', 52) | int -%}
{%- set edition_window = "week_start >= (date_trunc('week', current_date) - interval '" ~ edition_weeks ~ " weeks')::date" -%}

{#- Neon-scoped table bodies. Keys present here override the default
    `select * from gold.x` / the projection for materialize mode only. -#}
{%- set neon_bodies = {
    'weekly_edition':
        "select * from gold.weekly_edition where " ~ edition_window ~ " /* #3515: last " ~ edition_weeks ~ " weeks on Neon */",
    'weekly_edition_item':
        "select * from gold.weekly_edition_item where " ~ edition_window ~ " /* #3515: last " ~ edition_weeks ~ " weeks on Neon */",
    'meeting_openpublica':
        "select * from gold.meeting_openpublica where false /* #2190: ~200 MB of Open Publica summaries; kept out of Neon (0.5 GB budget) until the owner decides */",
    'meeting_place_tract':
        "select * from gold.meeting_place_tract where false /* #5463: holds Open Publica rows; off Neon until the owner decides */",
    'meeting_entity_mention':
        "select * from gold.meeting_entity_mention where false /* #5463: holds Open Publica rows; off Neon until the owner decides */",
    'openpublica_meeting_vote':
        "select * from gold.openpublica_meeting_vote where false /* #3285: Open Publica stays off Neon with meeting_openpublica (#2190) */",
    'data_center_openpublica_comment':
        "select * from gold.data_center_openpublica_comment where false /* #2984: Open Publica stays off Neon with meeting_openpublica (#2190) */",
    'event':
        analyzed_cte ~ "
select c.*
from gold.event c
where coalesce(
        case
            when c.video_url like '%youtube.com%' or c.video_url like '%youtu.be%'
            then regexp_replace(
                     regexp_replace(c.video_url, '.*[?&]v=([^&]+).*', '\\1'),
                     '.*youtu\\.be/([^?]+).*', '\\1')
        end,
        case
            when c.source in ('youtube', 'localview')
            then nullif(trim(c.datasource_id), '')
        end
      ) in (select video_id from analyzed_video_ids)",
    'event_documents':
        analyzed_cte ~ "
select
    event_document_id, event_id, document_type, document_source, video_id,
    -- Transcript full-text search MUST work on the serving layer. We KEEP the raw
    -- `content` (the document search leg matches with
    -- to_tsvector('english', content) @@ websearch_to_tsquery(...) and builds its
    -- match-evidence snippet with ts_headline('english', content, ...)), but DROP
    -- the materialized `content_tsv` column (~85 MB): the FTS GIN index is now an
    -- EXPRESSION index over to_tsvector('english', content) (see
    -- table_indexes['event_documents']), so the planner still index-matches and
    -- ts_headline snippets are unchanged. content_excerpt stays as the cheap
    -- display field. Affordable because launch+analyzed scope cuts this to a few
    -- thousand rows — see the launch_predicates wrap.
    content,
    left(content, 300) as content_excerpt,
    content_length, word_count, language, is_auto_generated,
    -- segments DROPPED on the serving layer (~94 MB): the slimmed {s,t} array
    -- still carries the full transcript text, duplicating `content`. FTS +
    -- ts_headline snippets run off content, so search is unaffected; only
    -- transcript-grain timestamp scrubbing is lost in the served copy.
    null::jsonb as segments,
    event_title, event_date, jurisdiction_name, jurisdiction_type,
    state_code, state, city, video_url, created_at
from gold.event_documents
where nullif(trim(video_id), '') in (select video_id from analyzed_video_ids)",
    'mdm_organization':
        kept_org_cte ~ "
select o.* from gold.mdm_organization o
inner join kept_org_ids k on k.master_org_id = o.master_org_id",
    'mdm_organization_nonprofit':
        kept_org_cte ~ "
select np.* from gold.mdm_organization_nonprofit np
inner join kept_org_ids k on k.master_org_id = np.master_org_id",
    'mdm_bridge_org_jurisdiction':
        kept_org_cte ~ "
select b.* from gold.mdm_bridge_org_jurisdiction b
inner join kept_org_ids k on k.master_org_id = b.master_org_id",
    'grant':
        kept_org_cte ~ "
select g.* from gold.\"grant\" g
where exists (select 1 from kept_org_ids k where k.master_org_id = g.grantor_master_org_id)
   or exists (select 1 from kept_org_ids k where k.master_org_id = g.grantee_master_org_id)",
    'bills':
        "select bill_uid, ocd_bill_id, identifier, title, session_identifier, session_name, ocd_jurisdiction_id, state_code, jurisdiction_id, latest_action_date, latest_action_description, year from gold.bills where year >= 2023"
} -%}

{#- Essential serving indexes to recreate on the standalone public tables
    (materialize mode). These exist on the gold base tables today and the API
    relies on them; a SELECT * view borrows gold's, but a standalone table must
    own its own. PK first (named *_pkey), then secondary / FTS / trigram. -#}
{%- set table_indexes = {
    'weekly_edition': [
        'create unique index if not exists weekly_edition_pkey on public.weekly_edition (jurisdiction_id, week_start)'
    ],
    'weekly_edition_item': [
        'create unique index if not exists weekly_edition_item_pkey on public.weekly_edition_item (weekly_edition_item_id)',
        'create index if not exists weekly_edition_item_edition_idx on public.weekly_edition_item (jurisdiction_id, week_start, section, rank_in_section)'
    ],
    'weekly_edition_live_item': [
        'create unique index if not exists weekly_edition_live_item_pkey on public.weekly_edition_live_item (weekly_edition_live_item_id)',
        'create index if not exists weekly_edition_live_item_edition_idx on public.weekly_edition_live_item (jurisdiction_id, week_start, section, rank_in_section)'
    ],
    'meeting_body': [
        'create unique index if not exists meeting_body_pkey on public.meeting_body (meeting_body_id)',
        'create index if not exists meeting_body_governing_body_idx on public.meeting_body (governing_body_id, meeting_date desc)'
    ],
    'event': [
        'create unique index if not exists event_pkey on public.event (event_id)',
        "create index if not exists event_event_date_idx on public.event (event_date)",
        "create index if not exists event_state_code_idx on public.event (state_code, state)",
        "create index if not exists event_jurisdiction_id_idx on public.event (jurisdiction_id)",
        "create index if not exists event_video_url_idx on public.event (video_url)",
        "create index if not exists event_title_fts_idx on public.event using gin (to_tsvector('english', event_title))",
        "create index if not exists event_jurisdiction_trgm_idx on public.event using gin (jurisdiction_name gin_trgm_ops)"
    ],
    'event_documents': [
        'create unique index if not exists event_documents_pkey on public.event_documents (event_document_id)',
        'create index if not exists event_documents_video_id_idx on public.event_documents (video_id)',
        'create index if not exists event_documents_event_id_idx on public.event_documents (event_id)',
        'create index if not exists event_documents_state_code_idx on public.event_documents (state_code)',
        "create index if not exists event_documents_content_fts_idx on public.event_documents using gin (to_tsvector('english', content))"
    ],
    'event_decision_home': [
        'create unique index if not exists event_decision_home_pkey on public.event_decision_home (event_decision_id)'
    ],
    'event_decision': [
        'create index if not exists event_decision_state_code_idx on public.event_decision (state_code)',
        'create index if not exists event_decision_search_tsv_idx on public.event_decision using gin (search_tsv)'
    ],
    'organization_profile': [
        'create unique index if not exists organization_profile_pkey on public.organization_profile (master_org_id)'
    ],
    'mdm_organization': [
        'create unique index if not exists mdm_organization_pkey on public.mdm_organization (master_org_id)',
        "create index if not exists mdm_organization_org_name_fts_idx on public.mdm_organization using gin (to_tsvector('english', org_name))",
        'create index if not exists mdm_organization_org_name_norm_idx on public.mdm_organization (org_name_norm)',
        'create index if not exists mdm_organization_state_code_idx on public.mdm_organization (state_code)'
    ],
    'mdm_organization_nonprofit': [
        'create index if not exists mdm_organization_nonprofit_master_org_id_idx on public.mdm_organization_nonprofit (master_org_id)'
    ],
    'mdm_bridge_org_jurisdiction': [
        'create index if not exists mdm_bridge_org_jurisdiction_jurisdiction_id_idx on public.mdm_bridge_org_jurisdiction (jurisdiction_id)',
        'create index if not exists mdm_bridge_org_jurisdiction_master_org_id_idx on public.mdm_bridge_org_jurisdiction (master_org_id)'
    ],
    'grant': [
        'create index if not exists grant_grantor_master_org_id_idx on public."grant" (grantor_master_org_id)',
        'create index if not exists grant_grantee_master_org_id_idx on public."grant" (grantee_master_org_id)',
        'create index if not exists grant_grantee_state_code_idx on public."grant" (grantee_state_code)',
        'create index if not exists grant_grantee_name_trgm_idx on public."grant" using gin (grantee_name gin_trgm_ops)',
        'create index if not exists grant_grantor_name_trgm_idx on public."grant" using gin (grantor_name gin_trgm_ops)'
    ],
    'item_interestingness': [
        'create index if not exists item_interestingness_event_decision_id_idx on public.item_interestingness (event_decision_id)',
        'create index if not exists item_interestingness_jurisdiction_id_idx on public.item_interestingness (jurisdiction_id)'
    ],
    'bills': [
        'create unique index if not exists bills_pkey on public.bills (bill_uid)',
        'create index if not exists bills_state_code_idx on public.bills (state_code)',
        "create index if not exists bills_title_fts_idx on public.bills using gin (to_tsvector('english', coalesce(title, '')))"
    ],
    'contact_official': [
        "create index if not exists contact_official_full_name_trgm_idx on public.contact_official using gin (full_name gin_trgm_ops)"
    ],
    'person_government': [
        "create index if not exists person_government_full_name_trgm_idx on public.person_government using gin (full_name gin_trgm_ops)"
    ]
} -%}

{%- set created = [] -%}
{%- set redacted = [] -%}
{%- set skipped = [] -%}

{%- if mode == 'materialize' -%}
  {#- Standalone Neon-scoped TABLES. public no longer references gold. -#}
  {%- do run_query("create extension if not exists pg_trgm") -%}
  {%- for name in served -%}
    {%- set q = '"' ~ name ~ '"' -%}
    {%- set chk = run_query("select to_regclass('gold." ~ q ~ "') as r") -%}
    {%- if chk and chk.rows and chk.rows[0][0] is not none -%}
      {%- set body = neon_bodies.get(name, projections.get(name, "select * from gold." ~ q)) -%}
      {#- Launch-scope wrap (on top of the neon body). No-op when scope off. -#}
      {%- if launch_scope and (name in launch_predicates) -%}
        {%- set pred = launch_predicates[name] | replace('{{geoids}}', geoid_in_list) | replace('{{states}}', state_in_list) -%}
        {%- set body = "select * from (" ~ body ~ "\n) _s where " ~ pred -%}
      {%- endif -%}
      {#- Idempotent: drop any prior view OR table, then rebuild. -#}
      {%- do run_query("drop view if exists public." ~ q ~ " cascade") -%}
      {%- do run_query("drop table if exists public." ~ q ~ " cascade") -%}
      {%- do run_query("create table public." ~ q ~ " as " ~ body) -%}
      {%- for idx in table_indexes.get(name, []) -%}
        {%- do run_query(idx) -%}
      {%- endfor -%}
      {%- do run_query("analyze public." ~ q) -%}
      {%- do grant_public_reader_relation(name) -%}
      {%- if name in projections -%}{%- do redacted.append(name) -%}{%- else -%}{%- do created.append(name) -%}{%- endif -%}
    {%- else -%}
      {%- do skipped.append(name) -%}
    {%- endif -%}
  {%- endfor -%}
  {{ log("publish_public_serving[materialize]: built " ~ (created | length + redacted | length) ~ " standalone public table(s), Neon-scoped, no gold dependency" ~ (" | PII-light projection: " ~ (redacted | join(', ')) if redacted else '') ~ (" | skipped (gold relation absent): " ~ (skipped | join(', ')) if skipped else ''), info=true) }}
{%- else -%}
  {#- DEFAULT: thin views over gold (dev). -#}
  {%- for name in served -%}
    {%- set q = '"' ~ name ~ '"' -%}
    {%- set chk = run_query("select to_regclass('gold." ~ q ~ "') as r") -%}
    {%- if chk and chk.rows and chk.rows[0][0] is not none -%}
      {%- set body = projections.get(name, "select * from gold." ~ q) -%}
      {#- Launch-scope wrap. No-op when scope off. -#}
      {%- if launch_scope and (name in launch_predicates) -%}
        {%- set pred = launch_predicates[name] | replace('{{geoids}}', geoid_in_list) | replace('{{states}}', state_in_list) -%}
        {%- set body = "select * from (" ~ body ~ "\n) _s where " ~ pred -%}
      {%- endif -%}
      {#- Idempotent: a prior materialize run may have left a TABLE here. Only
          DROP TABLE when the public relation is actually a base table — issuing
          `drop table` against an existing VIEW raises
          "<x> is not a table. HINT: Use DROP VIEW to remove a view." and aborts
          the on-run-end hook. A pre-existing view is handled by the subsequent
          CREATE OR REPLACE VIEW (no drop needed). -#}
      {%- set kind = run_query("select c.relkind from pg_class c join pg_namespace n on n.oid = c.relnamespace where n.nspname = 'public' and c.relname = '" ~ name ~ "'") -%}
      {%- if kind and kind.rows and kind.rows[0][0] in ('r', 'p') -%}
        {%- do run_query("drop table if exists public." ~ q ~ " cascade") -%}
        {%- do run_query("create or replace view public." ~ q ~ " as " ~ body) -%}
      {%- else -%}
        {#- Try atomic CREATE OR REPLACE VIEW first so readers never see the view vanish (#940).
            Only if columns narrowed/changed type (SQLSTATE 42P16, e.g. #493 projections) drop and
            recreate inside one DO block (single transaction, still atomic to readers). -#}
        {%- set pub_sql -%}
do $pub_view$
begin
    execute 'create or replace view public.' || quote_ident('{{ name }}') || ' as ' || $pub_view_body${{ body }}$pub_view_body$;
exception
    when invalid_table_definition then
        execute 'drop view if exists public.' || quote_ident('{{ name }}');
        execute 'create view public.' || quote_ident('{{ name }}') || ' as ' || $pub_view_body${{ body }}$pub_view_body$;
end
$pub_view$;
        {%- endset -%}
        {%- do run_query(pub_sql) -%}
      {%- endif -%}
      {%- do grant_public_reader_relation(name) -%}
      {%- if name in projections -%}{%- do redacted.append(name) -%}{%- else -%}{%- do created.append(name) -%}{%- endif -%}
    {%- else -%}
      {%- do skipped.append(name) -%}
    {%- endif -%}
  {%- endfor -%}
  {{ log("publish_public_serving[view]: published " ~ (created | length + redacted | length) ~ " public view(s)" ~ (" | PII-light projection: " ~ (redacted | join(', ')) if redacted else '') ~ (" | skipped (gold relation absent): " ~ (skipped | join(', ')) if skipped else ''), info=true) }}
{%- endif -%}

{%- do return('') -%}
{% endmacro %}
