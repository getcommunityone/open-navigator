-- Open Publica vs our analysis on the meetings both have (#2236).
-- One row per Open Publica meeting whose YouTube video is also in our archive (meeting_openpublica.in_our_archive).
-- Free: no model calls, only counts over output both sides already produced. Write-up:
-- web_docs/docs/development/openpublica-vs-our-analysis.md
--
-- op_outcomes counts the bullets under the "### Key Outcomes" heading of Open Publica's summary (76 of 78 summaries
-- had one on 2026-12-06). Topics are not compared: the two sides use different topic lists.
--
-- Run: dbt compile --select compare_openpublica_vs_our_analysis, then run the compiled SQL with psql.

with pairs as (
    select
        m.meeting_id,
        m.our_event_meeting_id as event_meeting_id,
        m.jurisdiction_name,
        m.state_code,
        m.meeting_date,
        m.summary as op_summary,
        p.analysis_tier
    from {{ ref('meeting_openpublica') }} m
    left join {{ ref('event_analysis_provenance') }} p on p.analysis_id = m.our_event_meeting_id
    where m.in_our_archive
),

ours as (
    select
        analysis_id as event_meeting_id,
        count(*) as our_decisions,
        count(*) filter (where vote_tally is not null and vote_tally <> '{}'::jsonb) as our_vote_tallies
    from {{ ref('event_decision') }}
    group by 1
)

select
    p.meeting_id,
    p.event_meeting_id,
    p.jurisdiction_name,
    p.state_code,
    p.meeting_date,
    p.analysis_tier,
    length(e.meeting_summary) as our_summary_chars,
    length(p.op_summary) as op_summary_chars,
    coalesce(o.our_decisions, 0) as our_decisions,
    coalesce(o.our_vote_tallies, 0) as our_vote_tallies,
    (
        select count(*)
        from regexp_matches(
            coalesce(substring(p.op_summary from '### Key Outcomes(.*?)(\n### |$)'), ''), '\n- ', 'g'
        )
    ) as op_outcomes,
    p.op_summary ~* '### Public Comment' as op_has_public_comment,
    t.status as op_transcript_status
from pairs p
join {{ ref('event_meeting') }} e on e.event_meeting_id = p.event_meeting_id
left join ours o on o.event_meeting_id = p.event_meeting_id
left join {{ source('bronze', 'bronze_openpublica_transcript') }} t on t.meeting_id = p.meeting_id
