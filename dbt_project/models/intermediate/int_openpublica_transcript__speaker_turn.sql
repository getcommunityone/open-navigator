{{ config(
    materialized='incremental',
    unique_key=['meeting_id', 'turn_index'],
    incremental_strategy='merge',
    on_schema_change='fail',
    contract={'enforced': true}
) }}

/*
    #2968: who speaks when in each Open Publica transcript that carries speaker numbers. PRIVATE: speaker_name is the
    full name. A served model shortens everyone who isn't an official to "First L." and never reads this directly.

    GRAIN: one row per (meeting_id, turn_index). A change of speaker number starts a turn.

    The text isn't copied here: it stays in bronze, found by meeting and segment ids. Names come from
    bronze.bronze_openpublica_speaker_name (llm.openpublica.speaker_names), where each has passed a check that the
    transcript's own words point to that voice.

    Incremental by meeting. A transcript doesn't change once it is fetched, so a run reads the meetings not here yet,
    and those whose names changed since they were last written (names_as_of).
*/

with

named as (
    select meeting_id, max(named_at) as names_as_of
    from {{ source('bronze', 'bronze_openpublica_speaker_name') }}
    group by meeting_id
),

{% if is_incremental() %}
written as (
    select meeting_id, min(names_as_of) as names_as_of
    from {{ this }}
    group by meeting_id
),
{% endif %}

labelled as (
    select t.meeting_id, t.raw -> 'segments' as segments, coalesce(n.names_as_of, '-infinity') as names_as_of
    from {{ source('bronze', 'bronze_openpublica_transcript') }} t
    inner join {{ ref('stg_openpublica__meetings') }} m on m.meeting_id = t.meeting_id
    left join named n on n.meeting_id = t.meeting_id
    {% if is_incremental() %}
    left join written w on w.meeting_id = t.meeting_id
    {% endif %}
    where t.metadata ? 'diarization'
      and jsonb_typeof(t.raw -> 'segments') = 'array'
    {% if is_incremental() %}
      and (w.meeting_id is null or n.names_as_of > w.names_as_of)
    {% endif %}
),

-- One meeting at a time, so the sort never spans the whole warehouse.
turn as (
    select l.meeting_id, l.names_as_of, r.*
    from labelled l
    cross join lateral (
        select
            row_number() over (order by min(g.position))    as turn_index,
            g.speaker_number,
            min(g.start_seconds)                            as start_seconds,
            max(g.end_seconds)                              as end_seconds,
            array_agg(g.segment_id order by g.position)     as segment_ids
        from (
            select
                s.*,
                s.position - row_number() over (partition by s.speaker_number order by s.position) as run
            from (
                select
                    row_number() over (order by (e.value ->> 'start')::numeric, e.ordinality)    as position,
                    coalesce((e.value ->> 'id')::integer, (e.ordinality - 1)::integer)           as segment_id,
                    -- 5 in most files, "SPEAKER_05" in some
                    substring(e.value ->> 'speaker' from '[0-9]+')::integer                      as speaker_number,
                    round((e.value ->> 'start')::numeric, 2)                                     as start_seconds,
                    round((e.value ->> 'end')::numeric, 2)                                       as end_seconds
                from jsonb_array_elements(l.segments) with ordinality as e(value, ordinality)
                where e.value ->> 'speaker' ~ '[0-9]'
                  and e.value ->> 'start' ~ '^[0-9]+(\.[0-9]+)?$'
                  and btrim(coalesce(e.value ->> 'text', '')) <> ''
            ) s
        ) g
        group by g.speaker_number, g.run
    ) r
)

select
    t.meeting_id::text                                                          as meeting_id,
    t.turn_index::integer                                                       as turn_index,
    t.speaker_number::integer                                                   as speaker_number,
    t.start_seconds::numeric                                                    as start_seconds,
    t.end_seconds::numeric                                                      as end_seconds,
    t.segment_ids::integer[]                                                    as segment_ids,
    nullif(concat_ws(' ', n.first_name, n.last_name), '')::text                 as speaker_name,
    n.speaker_role::text                                                        as speaker_role,
    n.name_basis::text                                                          as name_basis,
    n.evidence_quote::text                                                      as name_evidence_quote,
    n.name_source::text                                                         as name_source,
    t.names_as_of::timestamptz                                                  as names_as_of
from turn t
left join {{ source('bronze', 'bronze_openpublica_speaker_name') }} n
    on n.meeting_id = t.meeting_id and n.speaker_number = t.speaker_number and n.is_current
