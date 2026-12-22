{{ config(severity='error') }}

/*
#4565: "WEMS Winter Concert Assembly", a school concert, was served on the homepage as a recent meeting, because
recent_transcribed_meeting never read the one "not a meeting" model (int_not_a_meeting_recording, #3009).

Fails (one row per problem) when:
  * a served recent_transcribed_meeting row is a video int_not_a_meeting_recording holds;
  * a served meeting_title names a school or community event with no meeting word (the event_title rule);
  * the event_title rule would drop a known meeting title, or keep a known event title (fixed strings, so this part
    checks the rule even on an empty warehouse).
*/

with served_not_a_meeting as (
    select 'not_a_meeting_recording' as problem, r.video_id, r.meeting_title as title
    from {{ ref('recent_transcribed_meeting') }} as r
    where r.video_id in (select video_id from {{ ref('int_not_a_meeting_recording') }})
),

served_event_title as (
    select 'event_title_served' as problem, r.video_id, r.meeting_title as title
    from {{ ref('recent_transcribed_meeting') }} as r
    where coalesce(r.meeting_title, '') ~* '{{ event_title_regex() }}'
      and coalesce(r.meeting_title, '') !~* '{{ event_title_meeting_word_regex() }}'
),

examples (title, is_meeting) as (
    values
        ('WEMS Winter Concert Assembly', false),
        ('Les Bois Junior High School Holiday Music Assembly', false),
        ('BHS Veterans Day Assembly 2026', false),
        ('DeKalb Police 143rd Academy Graduation', false),
        ('Assembly Meeting', true),
        ('Village Board - 14 December 2026', true),
        ('Board of Education Regular Meeting - Student Recognition', true),
        ('City Council - Veterans Day Proclamation', true),
        ('FY28 Budget Hearing', true)
),

rule_wrong as (
    select
        case when is_meeting then 'meeting_title_dropped' else 'event_title_kept' end as problem,
        null::text as video_id,
        title
    from examples
    where (title ~* '{{ event_title_regex() }}' and title !~* '{{ event_title_meeting_word_regex() }}') = is_meeting
)

select * from served_not_a_meeting
union all
select * from served_event_title
union all
select * from rule_wrong
