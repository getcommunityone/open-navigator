{{
    config(
        materialized='table',
        tags=['intermediate', 'civic', 'interestingness'],
        indexes=[
            {'columns': ['event_decision_id'], 'unique': True},
            {'columns': ['meeting_id']},
        ]
    )
}}

/*
int_civic__decision_place — the government each decision belongs to (#3472).

GRAIN: one row per event_decision_id (latest extraction), the same set
int_civic__item_signals scores.

The decision's meeting already knows its government, so it is taken from the
meeting first and matched by name only as a last resort. Precedence:

  1. meeting_video  public.meeting_video_jurisdiction: the government the meeting's
                    recording (event_meeting.video_id) is attached to.
  2. meeting        event_meeting.jurisdiction, when it is a valid jurisdictions id.
  3. name_match     the meeting's and the decision's free-text labels
                    (event_meeting.jurisdiction when it is not an id,
                    event_meeting.jurisdiction_name, event_decision.jurisdiction_name):
                    a geoid suffix ("municipality_0177256", "county_13227") or the
                    place name ("City of Vader, Washington", "Platteville, WI",
                    "sherborn_ma", "Dover-Sherborn Regional School District").
                    jurisdiction_label_alias adds a reviewed key when the directory
                    name is shorter than the meeting label (#3505).

The most specific government wins; towns, townships and school districts are never
rolled up to a county (owner, 2026-12-13):
  * When 1 and 2 name different governments and one is a county while the other is a
    city, town or school district in the same state that lies in that county
    (jurisdiction_county_crosswalk; a shared name counts only when the crosswalk has no
    county for the place), the more specific one wins, unless the body that met names a
    county ("St. Clair County Board of Commissioners" filed under St. Clair city): then
    the county is kept and the meeting is listed for review.
  * When one is a place that is not itself a government (a census place) governed by
    the other (jurisdictions.governing_jurisdiction_id, e.g. the Dover CDP inside the
    town of Dover, MA), the government wins.
  * Any other disagreement keeps 1 and lists the meeting in decision_place_review.
  * When 1 or 2 gives a county and the meeting's own labels (event_meeting.jurisdiction
    text or jurisdiction_name, not the decision's text) name one city, town or school
    district in that county, that place wins (source name_match): "City of Brockton,
    Massachusetts" on a school committee meeting whose video names Plymouth County. Not
    when the body that met names a county ("Kootenai, Idaho" on the Kootenai County
    Board of Commissioners stays on the county).
  * Any resolved census place that a town or consolidated city governs is replaced by
    that government (governing_basis town_or_township / consolidated_city / same_area_city). A place
    the county governs is kept as it is: never the county.
  * A name match never lands on a county unless the label itself says county, and a
    label that matches more than one government is left unmatched (ambiguous_name).
  * A label naming a different state than the meeting is filed under
    ("City of Dover, New Hampshire" on an MA meeting) is never name-matched; the
    meeting is listed for review (state_conflict).

state_code follows the resolved government; when nothing resolves it falls back to the
decision's own state_code, then the meeting's.

review_reason (meeting level, read by decision_place_review), first that applies:
  state_conflict          a meeting label names another state than the meeting's;
  meeting_video_disagree  1 and 2 name different governments that are not the same place,
                          or a county body met where one of them names a place in it;
  ambiguous_name          no source resolved and a label matched several governments;
  unmatched               no source resolved and no label matched.
*/

with decisions as (
    select distinct on (event_decision_id)
        event_decision_id,
        analysis_id,
        nullif(btrim(jurisdiction_name), '') as decision_jurisdiction_name,
        nullif(btrim(state_code), '')        as decision_state_code
    from {{ ref('event_decision') }}
    order by event_decision_id, extracted_at desc
),

meetings as (
    select
        em.event_meeting_id,
        nullif(btrim(em.video_id), '')          as video_id,
        nullif(btrim(em.state_code), '')        as meeting_state_code,
        nullif(btrim(em.jurisdiction), '')      as meeting_jurisdiction,
        nullif(btrim(em.jurisdiction_name), '') as meeting_jurisdiction_name,
        coalesce(em.body_name ~* '(^|[^a-z])count(y|ies)([^a-z]|$)', false) as body_names_county
    from {{ ref('event_meeting') }} as em
    where em.event_meeting_id in (select analysis_id from decisions)
),

states as (
    select upper(state_code) as state_code, lower(name) as state_name
    from {{ ref('jurisdictions') }}
    where jurisdiction_type = 'state'
),

-- every government below the state, with the keys the rules compare on
juris as (
    select
        j.jurisdiction_id,
        j.jurisdiction_type,
        upper(j.state_code)                                   as state_code,
        j.geoid,
        (j.is_government or j.jurisdiction_type = 'school_district') as is_government,
        case
            when not j.is_government
                 and j.governing_basis in ('town_or_township', 'consolidated_city', 'same_area_city')
            then j.governing_jurisdiction_id
        end                                                   as governing_jurisdiction_id,
        {{ meeting_jurisdiction_label_key('j.name') }}        as name_key,
        cw.county_fips
    from {{ ref('jurisdictions') }} as j
    left join {{ ref('jurisdiction_county_crosswalk') }} as cw
        on cw.geoid = j.geoid
       and j.jurisdiction_type in ('city', 'town')
    where j.jurisdiction_type <> 'state'
),

-- a census place a town or consolidated city governs -> that government
juris_government as (
    select
        j.jurisdiction_id,
        coalesce(g.jurisdiction_id, j.jurisdiction_id) as government_id
    from juris as j
    left join juris as g on g.jurisdiction_id = j.governing_jurisdiction_id
),

-- 1 + 2: the meeting's own sources, one row per meeting
meeting_sources as (
    select
        m.*,
        v.jurisdiction_id   as video_jurisdiction_id,
        v.jurisdiction_type as v_type,
        v.state_code        as v_state,
        v.geoid             as v_geoid,
        v.name_key          as v_key,
        v.county_fips       as v_county_fips,
        v.governing_jurisdiction_id as v_governing,
        mj.jurisdiction_id   as meeting_jurisdiction_id,
        mj.jurisdiction_type as m_type,
        mj.state_code        as m_state,
        mj.geoid             as m_geoid,
        mj.name_key          as m_key,
        mj.county_fips       as m_county_fips,
        mj.governing_jurisdiction_id as m_governing
    from meetings as m
    left join {{ ref('meeting_video_jurisdiction') }} as mvj on mvj.video_id = m.video_id
    left join juris as v  on v.jurisdiction_id  = mvj.jurisdiction_id
    left join juris as mj on mj.jurisdiction_id = m.meeting_jurisdiction
),

-- pair facts the rules read: a county and a place below it, and whether the body that
-- met is a county body ("Kootenai County Board of Commissioners", "County Commission")
meeting_pairs as (
    select
        ms.*,
        -- a place lies in a county: the crosswalk says so, or (when the crosswalk has no
        -- county for it) the two share a name
        coalesce(v_type = 'county' and m_type in ('city', 'town', 'school_district') and m_state = v_state
                 and coalesce(m_county_fips = v_geoid, m_key = v_key), false)  as video_is_county_of_meeting,
        coalesce(m_type = 'county' and v_type in ('city', 'town', 'school_district') and m_state = v_state
                 and coalesce(v_county_fips = m_geoid, m_key = v_key), false)  as meeting_is_county_of_video
    from meeting_sources as ms
),

meeting_resolved as (
    select
        mp.*,
        case
            when video_jurisdiction_id is null and meeting_jurisdiction_id is null then null
            when video_jurisdiction_id is null then 'meeting'
            when meeting_jurisdiction_id is null or meeting_jurisdiction_id = video_jurisdiction_id then 'meeting_video'
            -- a county and a place in it: the place wins, unless a county body met
            when video_is_county_of_meeting then case when body_names_county then 'meeting_video' else 'meeting' end
            when meeting_is_county_of_video then case when body_names_county then 'meeting' else 'meeting_video' end
            -- one is a census place the other governs: the government wins
            when m_governing = video_jurisdiction_id then 'meeting_video'
            when v_governing = meeting_jurisdiction_id then 'meeting'
            else 'meeting_video'
        end as meeting_source,
        (
            video_jurisdiction_id is not null
            and meeting_jurisdiction_id is not null
            and meeting_jurisdiction_id <> video_jurisdiction_id
            and (
                -- a county body met but one source names a place: kept on the county, listed
                ((video_is_county_of_meeting or meeting_is_county_of_video) and body_names_county)
                or (
                    not video_is_county_of_meeting
                    and not meeting_is_county_of_video
                    and m_governing is distinct from video_jurisdiction_id
                    and v_governing is distinct from meeting_jurisdiction_id
                )
            )
        ) as is_meeting_video_disagreement
    from meeting_pairs as mp
),

-- 3: free-text labels, one row per (decision, label)
labels as (
    select d.event_decision_id, d.analysis_id, l.label_order, l.raw_label,
           coalesce(m.meeting_state_code, d.decision_state_code) as filed_state_code
    from decisions as d
    join meeting_resolved as m on m.event_meeting_id = d.analysis_id
    cross join lateral (
        values
            (1, case when m.meeting_jurisdiction_id is null then m.meeting_jurisdiction end),
            (2, m.meeting_jurisdiction_name),
            (3, d.decision_jurisdiction_name)
    ) as l(label_order, raw_label)
    where l.raw_label is not null
),

labels_parsed as (
    select
        l.*,
        s.state_code                                          as label_state_code,
        case
            when s.state_code is null then
                case when l.is_slug then replace(l.raw_label, '_', ' ') else l.raw_label end
            when l.is_slug then
                left(replace(l.raw_label, '_', ' '), length(l.raw_label) - s.suffix_length)
            else regexp_replace(l.raw_label, ',[^,]*$', '')
        end                                                   as place_text
    from (
        select
            labels.*,
            (raw_label ~ '^[A-Za-z0-9_]+$' and raw_label like '%\_%') as is_slug
        from labels
    ) as l
    -- the state a label names: ", Washington" / ", WI" after the last comma, or a
    -- trailing "_ma" / "_massachusetts" token on a slug (longest state name wins)
    left join lateral (
        select st.state_code, length(st.suffix) as suffix_length
        from (
            select state_code, state_name as suffix from states
            union all
            select state_code, lower(state_code) from states
        ) as st
        where (not l.is_slug and lower(btrim(substring(l.raw_label from ',([^,]*)$'))) = st.suffix)
           or (l.is_slug and lower(replace(l.raw_label, '_', ' ')) like '% ' || st.suffix)
        order by length(st.suffix) desc
        limit 1
    ) as s on true
),

label_keys as (
    select
        lp.*,
        (lp.label_state_code is not null and lp.filed_state_code is not null
         and lp.label_state_code <> upper(lp.filed_state_code))        as is_state_conflict,
        upper(coalesce(lp.filed_state_code, lp.label_state_code))      as match_state_code,
        {{ meeting_jurisdiction_label_key('lp.place_text') }}          as label_key,
        {{ meeting_jurisdiction_label_type_hint('lp.place_text') }}    as type_hint,
        case when lp.is_slug then substring(lp.raw_label from '_([0-9]{5}|[0-9]{7}|[0-9]{10})$') end as label_geoid,
        case when lp.is_slug then lower(regexp_replace(lp.raw_label, '_[0-9]+$', '')) end           as slug_prefix
    from labels_parsed as lp
),

-- candidate governments for each label
label_candidates as (
    -- a geoid suffix on an id-shaped label, in the filed state
    select lk.event_decision_id, lk.label_order, jg.government_id as jurisdiction_id,
           j.jurisdiction_type, 0 as tier
    from label_keys as lk
    join juris as j
      on j.geoid = lk.label_geoid
     and j.state_code = lk.match_state_code
     and case length(lk.label_geoid)
             when 5  then j.jurisdiction_type = 'county'
             when 10 then j.jurisdiction_type = 'town'
             else j.jurisdiction_type = case when lk.slug_prefix ~ '(school|district)'
                                             then 'school_district' else 'city' end
         end
    join juris_government as jg on jg.jurisdiction_id = j.jurisdiction_id
    where lk.label_geoid is not null and not lk.is_state_conflict

    union all

    -- the place name, in the filed state; a county only when the label says county
    select lk.event_decision_id, lk.label_order, jg.government_id,
           j.jurisdiction_type,
           case
               when lk.type_hint is not null and lk.type_hint = j.jurisdiction_type and j.is_government then 1
               when lk.type_hint is not null and lk.type_hint = j.jurisdiction_type then 2
               when j.is_government then 3
               else 4
           end as tier
    from label_keys as lk
    join juris as j
      on j.name_key = lk.label_key
     and j.state_code = lk.match_state_code
    join juris_government as jg on jg.jurisdiction_id = j.jurisdiction_id
    where lk.label_key is not null
      and lk.label_geoid is null
      and not lk.is_state_conflict
      and (j.jurisdiction_type <> 'county' or lk.type_hint = 'county')
      and (lk.type_hint is distinct from 'county' or j.jurisdiction_type = 'county')
      and (lk.type_hint is distinct from 'school_district' or j.jurisdiction_type = 'school_district')

    union all

    -- A reviewed label key for one district (#3505). The directory name can be
    -- shorter than the meeting label, or the meeting can misspell the place.
    -- The seed stores the key meeting_jurisdiction_label_key already produced.
    select lk.event_decision_id, lk.label_order, jg.government_id,
           j.jurisdiction_type,
           case
               when lk.type_hint is not null and lk.type_hint = j.jurisdiction_type and j.is_government then 1
               when lk.type_hint is not null and lk.type_hint = j.jurisdiction_type then 2
               when j.is_government then 3
               else 4
           end as tier
    from label_keys as lk
    join {{ ref('jurisdiction_label_alias') }} as a
      on a.label_key = lk.label_key
    join juris as j
      on j.geoid = a.nces_id
     and j.jurisdiction_type = 'school_district'
     and j.state_code = lk.match_state_code
    join juris_government as jg on jg.jurisdiction_id = j.jurisdiction_id
    where lk.label_key is not null
      and lk.label_geoid is null
      and not lk.is_state_conflict
      and lk.type_hint is distinct from 'county'
      and lk.type_hint is distinct from 'city'
      and lk.type_hint is distinct from 'town'
),

-- per label: its best tier; a label matches when that tier holds one government
label_match as (
    select
        event_decision_id,
        label_order,
        min(jurisdiction_id)                    as jurisdiction_id,
        min(jurisdiction_type)                  as jurisdiction_type,
        count(distinct jurisdiction_id)         as n_governments
    from (
        select lc.*, min(tier) over (partition by event_decision_id, label_order) as best_tier
        from label_candidates as lc
    ) as ranked
    where tier = best_tier
    group by 1, 2
),

-- per decision: the most specific unambiguous government the labels agree on
decision_name_match as (
    select
        event_decision_id,
        case
            when count(distinct jurisdiction_id) filter (where n_governments = 1 and jurisdiction_type <> 'county') = 1
                then min(jurisdiction_id) filter (where n_governments = 1 and jurisdiction_type <> 'county')
            when count(distinct jurisdiction_id) filter (where n_governments = 1 and jurisdiction_type <> 'county') = 0
                 and count(distinct jurisdiction_id) filter (where n_governments = 1 and jurisdiction_type = 'county') = 1
                then min(jurisdiction_id) filter (where n_governments = 1 and jurisdiction_type = 'county')
        end                                      as jurisdiction_id,
        bool_or(n_governments > 1)
            or count(distinct jurisdiction_id) filter (where n_governments = 1 and jurisdiction_type <> 'county') > 1
            or (count(distinct jurisdiction_id) filter (where n_governments = 1 and jurisdiction_type <> 'county') = 0
                and count(distinct jurisdiction_id) filter (where n_governments = 1 and jurisdiction_type = 'county') > 1)
                                                 as has_ambiguity
    from label_match
    group by 1
),

-- the meeting's own labels (not the decision's text) naming one place below the county:
-- refines a county from 1 or 2 when that place lies in it ("City of Brockton,
-- Massachusetts" on a meeting whose video names Plymouth County)
meeting_label_place as (
    select
        d.analysis_id                    as event_meeting_id,
        min(lm.jurisdiction_id)          as jurisdiction_id
    from label_match as lm
    join decisions as d on d.event_decision_id = lm.event_decision_id
    where lm.label_order in (1, 2)
      and lm.n_governments = 1
      and lm.jurisdiction_type <> 'county'
    group by 1
    having count(distinct lm.jurisdiction_id) = 1
),

decision_state_conflict as (
    select event_decision_id, bool_or(is_state_conflict) as is_state_conflict
    from label_keys
    group by 1
),

-- a meeting label (not the decision's own) naming another state flags the meeting
meeting_state_conflict as (
    select analysis_id as event_meeting_id, bool_or(is_state_conflict) as is_state_conflict
    from label_keys
    where label_order in (1, 2)
    group by 1
),

resolved as (
    select
        d.event_decision_id,
        d.analysis_id as meeting_id,
        d.decision_state_code,
        m.meeting_state_code,
        m.video_id,
        m.meeting_jurisdiction,
        m.video_jurisdiction_id,
        case
            when mlp_in_county.jurisdiction_id is not null then mlp_in_county.jurisdiction_id
            when m.meeting_source = 'meeting_video' then m.video_jurisdiction_id
            when m.meeting_source = 'meeting'       then m.meeting_jurisdiction_id
            when not coalesce(dsc.is_state_conflict, false) then nm.jurisdiction_id
        end as raw_jurisdiction_id,
        case
            when mlp_in_county.jurisdiction_id is not null then 'name_match'
            when m.meeting_source is not null then m.meeting_source
            when not coalesce(dsc.is_state_conflict, false) and nm.jurisdiction_id is not null then 'name_match'
        end as jurisdiction_source,
        m.is_meeting_video_disagreement,
        coalesce(msc.is_state_conflict, false) as is_meeting_state_conflict,
        coalesce(dsc.is_state_conflict, false) as is_decision_state_conflict,
        coalesce(nm.has_ambiguity, false)      as has_ambiguous_name
    from decisions as d
    left join meeting_resolved        as m   on m.event_meeting_id = d.analysis_id
    left join decision_name_match     as nm  on nm.event_decision_id = d.event_decision_id
    left join decision_state_conflict as dsc on dsc.event_decision_id = d.event_decision_id
    left join meeting_state_conflict  as msc on msc.event_meeting_id = d.analysis_id
    -- the county the meeting resolved to, and a place its own labels name inside it
    left join juris as mc
           on mc.jurisdiction_id = case m.meeting_source
                                       when 'meeting_video' then m.video_jurisdiction_id
                                       when 'meeting'       then m.meeting_jurisdiction_id
                                   end
          and mc.jurisdiction_type = 'county'
    left join lateral (
        select p.jurisdiction_id
        from meeting_label_place as mlp
        join juris as p on p.jurisdiction_id = mlp.jurisdiction_id
        where mlp.event_meeting_id = d.analysis_id
          and not coalesce(msc.is_state_conflict, false)
          and not m.body_names_county
          and coalesce(p.county_fips = mc.geoid, p.name_key = mc.name_key)
          and p.state_code = mc.state_code
    ) as mlp_in_county on mc.jurisdiction_id is not null
)

select
    r.event_decision_id::text                          as event_decision_id,
    r.meeting_id::integer                              as meeting_id,
    jg.government_id::text                             as jurisdiction_id,
    r.jurisdiction_source::text                        as jurisdiction_source,
    j.jurisdiction_type::text                          as jurisdiction_type,
    upper(coalesce(j.state_code, r.decision_state_code, r.meeting_state_code))::text as state_code,
    r.video_id::text                                   as video_id,
    r.meeting_jurisdiction::text                       as meeting_jurisdiction,
    r.video_jurisdiction_id::text                      as video_jurisdiction_id,
    upper(r.meeting_state_code)::text                  as meeting_state_code,
    case
        when r.is_meeting_state_conflict
             or (jg.government_id is null and r.is_decision_state_conflict) then 'state_conflict'
        when r.is_meeting_video_disagreement                                then 'meeting_video_disagree'
        when jg.government_id is null and r.has_ambiguous_name              then 'ambiguous_name'
        when jg.government_id is null                                       then 'unmatched'
    end::text                                          as review_reason
from resolved as r
left join juris_government as jg on jg.jurisdiction_id = r.raw_jurisdiction_id
left join juris            as j  on j.jurisdiction_id  = jg.government_id
