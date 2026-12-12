/*
    public.meeting_reading_mention — what each turn of a Pass 2 read meeting mentions: places, roads and addresses,
    named features (parks, lakes ...), organizations and businesses, projects, roster officials and people (#3264, feeds
    the place page #3354). Grain: one row per (video_id, turn_id, mention_kind, served text). Found by code, free
    (llm.mentions.extract); bronze_meeting_mention keeps every mention whole.

    PRIVACY (AGENTS.md "Privacy and data ethics"):
      * Only mentions in a turn that meeting_reading_turn serves (the inner join): flagged turns, a flagged private
        speaker's turns and student turns have no row, so none of their mentions are served.
      * official: served only when the roster of the meeting's own government matched it (matched_id not null); the
        served name is the roster's.
      * person (not matched to an official): "First L." (titles cut, both words capitalised) or dropped; never the full
        name. Dropped in a turn whose text the name filter held back.
      * road_address spoken by a public/unknown speaker loses the house number (a resident's own address).
      * organization, place, project: as heard (matched_text, the gazetteer's spelling, in its own column).
    No enrichment of any person.

    PK : meeting_reading_mention_id
    FK : (video_id, turn_id) -> meeting_reading_turn; jurisdiction_id -> jurisdictions
*/

with m as (
    select
        s.*,
        regexp_replace(
            s.mention_text,
            '^(?:(?:mr|mrs|ms|dr|mayor|councilor|councilman|councilwoman|councilmember|council member|councilperson|commissioner|chairman|chairwoman|chair|president|vice president|pro tem|sheriff|judge|senator|representative|pastor|reverend|rev|chief|attorney|clerk)\.?\s+)+',
            '', 'i'
        ) as bare_name
    from {{ ref('stg_meeting_mention') }} as s
),

served as (
    select
        m.video_id, m.turn_id, m.mention_kind, m.match_method, m.matched_id, m.start_seconds,
        t.jurisdiction_id, t.state_code, t.state,
        case
            when m.mention_kind = 'official' then case when m.matched_id is not null then m.matched_text end
            when m.mention_kind = 'person' then
                case
                    when t.text_filter = 'held_back' then null
                    when m.bare_name ~ '^[A-Z][A-Za-z''’\-]+\s+(?:[A-Z][A-Za-z''’\-]*\.?\s+)*[A-Z][A-Za-z''’\-]+$'
                    then initcap(split_part(m.bare_name, ' ', 1)) || ' '
                         || upper(left(regexp_replace(m.bare_name, '^.*\s', ''), 1)) || '.'
                end
            when m.mention_kind = 'road_address' and t.speaker_role not in ('official', 'staff')
                then regexp_replace(m.mention_text, '^\d+\s+', '')
            else m.mention_text
        end as mention_text,
        case when m.mention_kind in ('person') then null else m.matched_text end as matched_text,
        case when m.mention_kind in ('person') then null else m.matched_id end as matched_id_served
    from m
    join {{ ref('meeting_reading_turn') }} as t
      on t.video_id = m.video_id and t.turn_id = m.turn_id and t.transcript_id = m.transcript_id
    where m.mention_kind in ('place', 'road_address', 'organization', 'project', 'official', 'person')
),

kept as (
    select
        s.*,
        row_number() over (
            partition by s.video_id, s.turn_id, s.mention_kind, lower(s.mention_text) order by s.match_method
        ) as rn
    from served as s
    where s.mention_text is not null
)

select
    md5(k.video_id || '|' || k.turn_id || '|' || k.mention_kind || '|' || lower(k.mention_text))::text
                                                  as meeting_reading_mention_id,
    k.video_id::text                              as video_id,
    k.turn_id::text                               as turn_id,
    k.start_seconds::integer                      as start_seconds,
    k.mention_text::text                          as mention_text,
    k.mention_kind::text                          as mention_kind,
    k.matched_id_served::text                     as matched_id,
    k.matched_text::text                          as matched_text,
    k.match_method::text                          as match_method,
    k.jurisdiction_id::text                       as jurisdiction_id,
    k.state_code::text                            as state_code,
    k.state::text                                 as state
from kept as k
where k.rn = 1
