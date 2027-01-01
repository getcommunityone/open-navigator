/*
    gold.meeting_reading_side_reason — why a public speaker was for or against a topic question (#3566). Grain: one row per
    (meeting_reading_side_id, reason_rank), at most 2 ranks per side, from the side's latest tag
    (stg_meeting_side_reason). Only sides meeting_reading_side still serves are kept (a side dropped there, for a flagged
    turn or a newer read, drops here too).

    The classifier (python -m llm.claude.side_reasons) reads the speaker's served turns (public.meeting_reading_turn),
    never audio, and never re-judges the side. reason_kind:
      * reason           a reason on the question's and side's list (reason_id set);
      * other            a reason not on the list (other_text, at most 8 words, for curating the list);
      * no_reason_given  the speaker took the side and gave no reason;
      * off_topic        the speech is not about the question (off_topic_slug), never shown.
    A reason_id that is not on this question's and side's list becomes other, so the foreign key always holds.

    evidence_quote is the classifier's quote, checked verbatim against the turns; it stays in gold. evidence_quote_served
    is the copy the public view serves: only when the quote is found word for word in the served turn text
    (meeting_reading_turn.text, already name-filtered) and holds no "[name]" redaction (quotes are held back whole,
    #3191). speaker_check: resident, applicant_or_agent, official_or_staff or unclear; applicants are shown on their own
    line, never as residents (owner, 2026-12-14).

    #3595: cause (step 2 of a frame: what the speaker says causes the problem, or what the policy will cause) and
    moral_evaluation (step 3: the speaker's judgment, one short plain sentence in their direction) are side-level and
    repeat on each rank. The classifier keeps them only when the main reason's evidence quote is verbatim in the turns;
    here they are kept only when that rank 1 quote is also served (evidence_quote_served) and they hold no bracketed
    redaction such as "[name]", so a card never shows a judgment whose evidence the public view can't show.

    PK : (meeting_reading_side_id, reason_rank)
    FK : meeting_reading_side_id -> meeting_reading_side; reason_id -> topic_question_reason (null unless reason_kind = reason)
*/

with tag as (
    select * from {{ ref('stg_meeting_side_reason') }}
    where reason_rank between 1 and 2
),

side as (
    select meeting_reading_side_id, video_id, proposition_slug, side, state_code, speaker_group
    from {{ ref('meeting_reading_side') }}
),

turn as (
    select video_id, turn_id, text, start_seconds from {{ ref('meeting_reading_turn') }}
),

checked as (
    select
        t.*,
        s.state_code,
        s.speaker_group,
        r.reason_id                                                     as listed_reason_id,
        r.family_slug,
        tt.text                                                         as turn_text,
        tt.start_seconds                                                as turn_start_seconds,
        ot.text                                                         as org_turn_text
    from tag as t
    join side as s
        on s.meeting_reading_side_id = t.meeting_reading_side_id
       and s.proposition_slug = t.proposition_slug and s.side = t.side
    left join {{ ref('topic_question_reason') }} as r
        on r.reason_id = t.reason_id and r.proposition_slug = t.proposition_slug and r.side = t.side
    left join turn as tt on tt.video_id = t.video_id and tt.turn_id = t.evidence_turn_id
    left join turn as ot on ot.video_id = t.video_id and ot.turn_id = t.org_evidence_turn_id
),

served as (
    select
        c.*,
        (case
            when c.evidence_quote is not null and c.turn_text is not null
             and strpos(c.turn_text, c.evidence_quote) > 0
             and c.evidence_quote not like '%[name]%'
            then c.evidence_quote
        end) as quote_served,
        (case
            when c.org_evidence_quote is not null and c.org_turn_text is not null
             and strpos(c.org_turn_text, c.org_evidence_quote) > 0
             and c.org_evidence_quote not like '%[name]%'
             and c.speaker_check <> 'official_or_staff'
             and c.speaker_group <> 'official'
            then c.org_evidence_quote
        end) as org_quote_served
    from checked as c
),

org_kept as (
    select
        s.*,
        (case
            when s.org_quote_served is not null
             and s.representing_organization is not null
             and s.representing_organization not like '%[%'
             and s.speaker_check <> 'official_or_staff'
             and s.speaker_group <> 'official'
            then left(s.representing_organization, 120)
        end) as org_name_kept,
        (case
            when s.org_quote_served is not null
             and s.representing_organization is not null
             and s.representing_organization not like '%[%'
             and s.speaker_check <> 'official_or_staff'
             and s.speaker_group <> 'official'
            then s.representative_role
        end) as org_role_kept
    from served as s
),

org_norm as (
    select o.*, {{ normalize_org_name('o.org_name_kept') }} as org_name_norm
    from org_kept as o
),

distinct_org_norms as (
    select distinct org_name_norm
    from org_norm
    where org_name_norm is not null
),

mdm_scoped as (
    select m.master_org_id, m.org_name_norm, m.state_code, m.org_type, m.ein
    from {{ ref('mdm_organization') }} as m
    join distinct_org_norms as d on d.org_name_norm = m.org_name_norm
),

org_by_state as (
    select org_name_norm, state_code, min(master_org_id) as master_org_id, count(*) as n
    from mdm_scoped
    where state_code is not null
    group by org_name_norm, state_code
),

irs_nonprofit as (
    select org_name_norm, min(master_org_id) as master_org_id, count(*) as n
    from mdm_scoped
    where org_type = 'nonprofit' and ein is not null
    group by org_name_norm
),

framed as (
    select
        s.*,
        bool_or(s.reason_rank = 1 and s.reason_kind in ('reason', 'other') and s.quote_served is not null)
            over (partition by s.meeting_reading_side_id) as frame_evidence_served,
        coalesce(
            case when obs.n = 1 then obs.master_org_id end,
            case when np.n = 1 then np.master_org_id end
        ) as matched_master_org_id
    from org_norm as s
    left join org_by_state as obs on obs.org_name_norm = s.org_name_norm and obs.state_code = s.state_code
    left join irs_nonprofit as np on np.org_name_norm = s.org_name_norm
)

select
    c.meeting_reading_side_id::text                                         as meeting_reading_side_id,
    c.reason_rank::integer                                                  as reason_rank,
    c.video_id::text                                                        as video_id,
    c.proposition_slug::text                                                as proposition_slug,
    c.side::text                                                            as side,
    (case
        when c.reason_kind = 'reason' and c.listed_reason_id is null then 'other'
        when c.reason_kind in ('reason', 'other', 'no_reason_given', 'off_topic') then c.reason_kind
        else 'other'
    end)::text                                                              as reason_kind,
    (case when c.reason_kind = 'reason' then c.listed_reason_id end)::text  as reason_id,
    (case when c.reason_kind = 'reason' then c.family_slug end)::text       as family_slug,
    (case when c.reason_kind = 'other' then left(c.other_text, 120) end)::text as other_text,
    (case when c.reason_kind = 'off_topic' then c.off_topic_slug end)::text as off_topic_slug,
    c.evidence_quote::text                                                  as evidence_quote,
    c.quote_served::text                                                    as evidence_quote_served,
    c.evidence_turn_id::text                                                as evidence_turn_id,
    coalesce(c.turn_start_seconds, c.evidence_start_seconds)::integer      as evidence_start_seconds,
    (case
        when c.speaker_check in ('resident', 'applicant_or_agent', 'official_or_staff', 'unclear') then c.speaker_check
        else 'unclear'
    end)::text                                                              as speaker_check,
    c.state_code::text                                                      as state_code,
    c.list_version::integer                                                 as list_version,
    c.classifier_version::text                                              as classifier_version,
    c.model::text                                                           as model,
    c.tagged_at::timestamptz                                                as tagged_at,
    (case
        when c.frame_evidence_served and c.cause not like '%[%' then left(c.cause, 240)
    end)::text                                                              as cause,
    (case
        when c.frame_evidence_served and c.moral_evaluation not like '%[%' then left(c.moral_evaluation, 240)
    end)::text                                                              as moral_evaluation,
    c.org_name_kept::text                                                   as representing_organization,
    c.org_role_kept::text                                                   as representative_role,
    c.org_evidence_quote::text                                              as org_evidence_quote,
    c.org_quote_served::text                                                as org_evidence_quote_served,
    c.matched_master_org_id::text                                           as master_org_id
from framed as c
