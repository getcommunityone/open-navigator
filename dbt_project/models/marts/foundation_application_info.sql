{{ config(materialized='table') }}

/*
    gold.foundation_application_info (#5230): how to ask a private foundation for money, from its newest Form 990-PF we
    hold. One row per foundation on the funders list (funder_topic_state) that files a 990-PF.

    accepts_unsolicited:
      false  the filing ticks "only makes contributions to preselected charitable organizations", or says in words that it
             doesn't accept unsolicited requests;
      true   the box is not ticked and the filing says what to send, by when, or what it funds;
      null   neither, or it speaks of invitations: we don't guess.

    Texts are the filing's own words. One that holds an email, a phone number or a person's name to write to is left out
    (pf_application_text), as are pointers to an attachment. A filing with entries that disagree (a program each) shows no
    deadline or restriction, and neither does one about scholarships for students, which isn't money for a nonprofit. A
    deadline that names a year is left out: it goes out of date.

    PK : foundation_ein
    FK : foundation_master_org_id -> mdm_organization
*/

with entry as (
    select
        *,
        concat_ws(' ', deadline_text, restriction_text, application_form_text) as all_text
    from {{ ref('stg_givingtuesday__pf_application') }}
),

flagged as (
    select
        *,
        all_text ~* '\m(not|no longer|nor)\M( \w+)? (accept|consider|solicit|review|fund|encourage)\w*\M[^.]{0,40}\m(unsolicited|applications?|proposals?|requests?|inquiries)\M'
            or all_text ~* '\munsolicited\M[^.]{0,60}\m(not|cannot|no longer)\M'
            or all_text ~* '\mno unsolicited\M' as refuses,
        all_text ~* '\minvit(ed|ation|ations|ationonly)\M|\mpre-?selected\M' as by_invitation,
        coalesce(all_text, '') ~* '\m(scholarships?|students?)\M' as for_students,
        coalesce(
            {{ pf_application_text('deadline_text') }},
            {{ pf_application_text('restriction_text') }},
            {{ pf_application_text('application_form_text') }}
        ) is not null
            or application_form_text ~* '\m(letter|application|proposal|request)' as says_something,
        case
            when deadline_text ~* '^\W*(none|no|no (set |specific |formal |submission |particular |stated |application |fixed )*(deadlines?|time|dates?))(\W+none)*\W*$' then 'No deadline'
            -- a deadline for one named year has passed or will: "MAY 31, 2025 FOR 2025 APPLICATIONS"
            when deadline_text ~ '\m20\d\d\M' then null
            else {{ pf_application_text('deadline_text') }}
        end as clean_deadline,
        {{ pf_application_text('restriction_text') }} as clean_restriction,
        {{ pf_application_text('application_form_text') }} as clean_form
    from entry
),

foundation as (
    select
        foundation_ein,
        max(tax_year)                                                           as tax_year,
        max(source_url)                                                         as source_url,
        max(fetched_on)                                                         as as_of,
        case
            when bool_or(only_preselected) or bool_and(coalesce(refuses, false)) then false
            when bool_or(coalesce(refuses, false) or coalesce(by_invitation, false)) then null
            when bool_or(coalesce(says_something, false)) then true
        end                                                                     as accepts_unsolicited,
        bool_or(for_students)                                                   as for_students,
        case when count(distinct coalesce(clean_deadline, '')) = 1 then max(clean_deadline) end       as deadline_text,
        case when count(distinct coalesce(clean_restriction, '')) = 1 then max(clean_restriction) end as restriction_text,
        case when count(distinct coalesce(clean_form, '')) = 1 then max(clean_form) end               as application_form_text
    from flagged
    group by foundation_ein
),

funder as (
    select grantor_ein, max(grantor_master_org_id) as master_org_id
    from {{ ref('funder_topic_state') }}
    group by grantor_ein
)

select
    f.foundation_ein::text                                                          as foundation_ein,
    o.master_org_id::text                                                           as foundation_master_org_id,
    f.accepts_unsolicited::boolean                                                  as accepts_unsolicited,
    (case when f.accepts_unsolicited and not f.for_students then f.deadline_text end)::text         as deadline_text,
    (case when f.accepts_unsolicited and not f.for_students then f.restriction_text end)::text      as restriction_text,
    (case when f.accepts_unsolicited and not f.for_students then f.application_form_text end)::text as application_form_text,
    f.tax_year::integer                                                             as tax_year,
    f.source_url::text                                                              as source_url,
    f.as_of::date                                                                   as as_of
from foundation as f
join funder as o on o.grantor_ein = f.foundation_ein
