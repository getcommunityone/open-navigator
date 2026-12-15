{# The PK (jurisdiction_id, week_start) comes from the enforced contract in _schema_weekly_edition.yml, so there is no
   separate unique index entry for it here: it built a second, identical index (#3663). #}
{{
    config(
        materialized='incremental',
        incremental_strategy='append',
        full_refresh=false,
        on_schema_change='append_new_columns',
        contract={'enforced': true},
        tags=['marts', 'serving', 'editions'],
        indexes=[
            {'columns': ['week_start']},
            {'columns': ['published_at']},
        ]
    )
}}

/*
    weekly_edition: "This week in <place>", one edition per government per week (#3511,
    web_docs/docs/development/weekly-edition-design.md).

    GRAIN: one row per (jurisdiction_id, week_start). PK: both. FK jurisdiction_id -> jurisdictions.
    week_start is the Monday; the week runs Monday to Sunday.

    PUBLISHED EDITIONS DON'T CHANGE. This model is incremental, append-only and never full-refreshed
    (full_refresh=false, so even `dbt run --full-refresh` keeps it): each run appends the editions in
    int_weekly_edition__spine it doesn't hold yet, which is normally last week's, and never updates a stored row.
    The first build publishes, from the data as it stands, every week with a recorded meeting back to each place's
    first one, and every week from the launch week on, quiet or not (int_weekly_edition__spine, #3518).
    A table rather than a snapshot, because a snapshot keeps every version of a row that changes, and an edition is
    never meant to change: there is nothing to version, only weeks to add.

    Counts, all from int_weekly_edition__source over the edition's members (int_weekly_edition__member: the place
    itself, or for a county roll-up the county and every place in it):
      meeting_count          recorded meetings that week
      decision_count         scored decisions found that week (all of them; the edition lists up to 10 per
                             government)
      pending_analysis_count recorded meetings that week with no analysis yet
      upcoming_count         agenda items, hearings and meetings in the week after (topic_upcoming, as held when
                             the edition is published; older weeks have none, because topic_upcoming keeps only
                             what is still ahead)
      topic_count            topics that came up that week, one per government and topic (a roll-up counts a
                             topic once for each of its governments it came up in); weekly_edition_item lists only
                             the edition_topic_limit (10) most-discussed of them (#3518)
      is_quiet               no recorded meeting that week
    published_at is when the run that appended the edition started.
*/

with spine as (
    select s.jurisdiction_id, s.week_start, s.edition_kind, s.display_name
    from {{ ref('int_weekly_edition__spine') }} as s
    {% if is_incremental() %}
    where not exists (
        select 1 from {{ this }} as e
        where e.jurisdiction_id = s.jurisdiction_id and e.week_start = s.week_start
    )
    {% endif %}
),

counted as (
    select
        sp.jurisdiction_id,
        sp.week_start,
        count(*) filter (where src.source_kind = 'meeting')                                  as meeting_count,
        count(*) filter (where src.source_kind = 'decision')                                 as decision_count,
        count(*) filter (where src.source_kind = 'meeting' and src.decision_count is null)   as pending_analysis_count,
        count(*) filter (where src.source_kind = 'upcoming')                                 as upcoming_count,
        count(*) filter (where src.source_kind = 'topic')                                    as topic_count
    from spine as sp
    inner join {{ ref('int_weekly_edition__member') }} as m on m.edition_jurisdiction_id = sp.jurisdiction_id
    inner join {{ ref('int_weekly_edition__source') }} as src
        on src.jurisdiction_id = m.member_jurisdiction_id and src.week_start = sp.week_start
    group by sp.jurisdiction_id, sp.week_start
)

select
    sp.jurisdiction_id::text                                    as jurisdiction_id,
    sp.week_start::date                                         as week_start,
    sp.edition_kind::text                                       as edition_kind,
    sp.display_name::text                                       as display_name,
    coalesce(c.meeting_count, 0)::integer                       as meeting_count,
    coalesce(c.decision_count, 0)::integer                      as decision_count,
    coalesce(c.pending_analysis_count, 0)::integer              as pending_analysis_count,
    coalesce(c.upcoming_count, 0)::integer                      as upcoming_count,
    coalesce(c.topic_count, 0)::integer                         as topic_count,
    (coalesce(c.meeting_count, 0) = 0)::boolean                 as is_quiet,
    '{{ run_started_at }}'::timestamptz                         as published_at
from spine as sp
left join counted as c on c.jurisdiction_id = sp.jurisdiction_id and c.week_start = sp.week_start
