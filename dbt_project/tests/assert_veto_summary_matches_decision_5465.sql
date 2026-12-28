-- #5465: a meeting's summary and its decision must not disagree about whether a veto was overridden.
-- A word screen: it catches only a flat contradiction said in these words.
with veto as (
    select
        m.event_meeting_id,
        d.decision_id,
        m.meeting_summary,
        concat_ws('. ', d.outcome, d.headline, d.decision_statement) as decision_text
    from {{ ref('event_meeting') }} m
    join {{ ref('event_decision') }} d on d.analysis_id = m.event_meeting_id
    where concat_ws('. ', d.outcome, d.headline, d.decision_statement) ~* '\mveto'
),

said as (
    select
        *,
        -- the veto stayed (includes a failed override)
        meeting_summary ~* '(overrode nothing|failed to override|override[^.]{0,40}\m(failed|fails)\M|\m(kept|sustained|upheld)\M[^.]{0,30}\mveto|\mveto\M[^.]{0,30}\m(kept|sustained|upheld|stands)\M)'
            as summary_kept,
        meeting_summary ~* '(\mveto (was )?overridden|(overrode|to override|overriding) (the |a )?((mayor|governor)''s )?veto)'
            as summary_overrode,
        decision_text ~* '(failed to override|override[^.]{0,40}\m(failed|fails)\M|\m(sustained|upheld)\M[^.]{0,30}\mveto|\mveto\M[^.]{0,30}\m(sustained|upheld|stands)\M)'
            as decision_kept,
        decision_text ~* '(\mveto (was )?overridden|(overrode|to override|overriding) (the |a )?((mayor|governor)''s )?veto)'
            as decision_overrode
    from veto
)

select event_meeting_id, decision_id, meeting_summary, decision_text
from said
where (decision_overrode and not decision_kept and summary_kept)
   or (decision_kept and summary_overrode and not summary_kept)
