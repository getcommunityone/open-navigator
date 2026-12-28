-- #5465: a meeting's summary and its decision must not disagree about whether a veto was overridden.
-- A word screen: it catches only a flat contradiction said in these words.
-- In each text, "the veto stayed" wins over "override": "the motion to override the veto failed" names the motion
-- and then says it failed.
with re as (
    select
        -- the veto stayed (includes a failed override)
        '(overrode nothing|failed to override|\m(did not|didn''t|does not|declined to|unable to|could not|not) override\M|\mnot overridden\M|\moverrid[a-z]*\M[^.,;]{0,40}\m(failed|fails)\M|\m(keep|keeps|kept|sustain|sustains|sustained|uphold|upholds|upheld)\M[^.,;]{0,30}\mveto|\mveto\M[^.,;]{0,30}\m(kept|sustained|upheld|stands|stood)\M)'::text
            as kept_re,
        -- "not sustained" and "not upheld" mean the opposite
        '\m(not|never)\s+(kept|sustained|upheld)\M'::text as kept_negated_re,
        -- the veto was overridden; up to three words (a title and a name, say) may stand before "veto"
        '(\mveto (was |is )?overridden|\m(overrode|to override|overriding|overrides)\M (the |a |an )?([a-z''’.]+ ){0,3}veto|\mveto\M[^.,;]{0,30}\mnot (sustained|upheld)\M)'::text
            as overrode_re
),

veto as (
    select
        m.event_meeting_id,
        d.decision_id,
        m.meeting_summary,
        d.outcome,
        concat_ws('. ', d.outcome, d.headline, d.decision_statement) as decision_text
    from {{ ref('event_meeting') }} m
    join {{ ref('event_decision') }} d on d.analysis_id = m.event_meeting_id
    where concat_ws('. ', d.outcome, d.headline, d.decision_statement) ~* '\mveto'
),

kept as (
    select
        veto.*,
        (meeting_summary ~* re.kept_re and meeting_summary !~* re.kept_negated_re) as summary_kept,
        (
            (decision_text ~* re.kept_re and decision_text !~* re.kept_negated_re)
            -- "Failed" on a motion to override: the veto stayed
            or (outcome ~* '^\s*(failed|fails|denied|defeated|rejected|not approved)' and decision_text ~* '\moverrid')
        ) as decision_kept,
        re.overrode_re
    from veto
    cross join re
),

said as (
    select
        *,
        (not summary_kept and meeting_summary ~* overrode_re) as summary_overrode,
        (not decision_kept and decision_text ~* overrode_re) as decision_overrode
    from kept
)

select event_meeting_id, decision_id, meeting_summary, decision_text
from said
where (decision_overrode and summary_kept)
   or (decision_kept and summary_overrode)
