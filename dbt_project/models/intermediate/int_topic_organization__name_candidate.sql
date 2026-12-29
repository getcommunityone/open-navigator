{%- set common_share = 0.02 -%}
{%- set common_share_two_words = 0.001 -%}
{{ config(
    materialized='table',
    indexes=[{'columns': ['master_org_id'], 'type': 'btree', 'unique': true}],
    pre_hook=["set local jit = off", "set local work_mem = '128MB'", "set local enable_mergejoin = off"],
    tags=['intermediate', 'topic', 'organization']
) }}

/*
    The nonprofits whose name can be looked for in meetings (#1364). One row per master_org_id (the key).

    Split from int_topic_organization__named_in_meeting: reading every nonprofit's name and counting every passage's words
    takes minutes and barely changes from day to day, while the match runs each night. Rebuild it when the organizations
    are rebuilt or a topic is added; an older copy only misses new organizations.

    A candidate's cleaned name (Inc, Corp, The ... left out) is at least 12 characters and two indexed words long, is held
    by no other nonprofit in its state, and has at least one word that is not common in topic passages (in 2% of them or
    fewer; 0.1% for a two-word name), so "Health Services" or "People Place" never match. It is based in a city with a
    topic meeting, or already tied to a topic by a rule (int_topic_organization__rule_match).

    rare_lexeme is the name's rarest word across topic passages (topic_passage, plus topic_transcript_link's evidence
    passages): the word its passages are looked up by.
*/

with

topic_city as (
    select distinct k.state_code, lower(nullif(trim(k.city), '')) as city
    from {{ ref('topic_transcript_link') }} as k
    where k.state_code is not null and nullif(trim(k.city), '') is not null
),

-- In how many passages each word occurs (a tsvector holds a word once).
lex_df as (
    select w.lexeme, sum(w.n) as n
    from (
        select x.lexeme, count(*) as n
        from {{ ref('topic_passage') }} as p
        cross join lateral unnest(p.passage_tsv) as x
        group by x.lexeme
        union all
        select x.lexeme, count(*) as n
        from {{ ref('topic_transcript_link') }} as k
        cross join lateral unnest(to_tsvector('english', regexp_replace(k.evidence_passage, '</?mark>', '', 'g'))) as x
        where k.state_code is not null and k.evidence_passage is not null
        group by x.lexeme
    ) as w
    group by w.lexeme
),

n_passages as (
    select (
        (select count(*) from {{ ref('topic_passage') }})
        + (select count(*) from {{ ref('topic_transcript_link') }} where state_code is not null and evidence_passage is not null)
    )::numeric as n
),

rule_linked as (
    select distinct topic_id, master_org_id from {{ ref('int_topic_organization__rule_match') }}
),

nonprofit as (
    select
        o.master_org_id,
        o.state_code,
        o.city_norm,
        o.org_name,
        trim(regexp_replace(
            regexp_replace(lower(o.org_name), '\m(inc|incorporated|corp|corporation|co|ltd|llc|the)\M', ' ', 'g'),
            '[^a-z0-9]+', ' ', 'g'))                                     as clean
    from {{ ref('mdm_organization') }} as o
    inner join {{ ref('mdm_organization_nonprofit') }} as n on n.master_org_id = o.master_org_id
    where o.state_code is not null and o.org_name is not null
),

-- Only an organization in a city with a topic meeting, or tied to a topic by a rule, can match, so the rest are left out
-- before their names are read. Whether a name is the only one in its state is still counted over every nonprofit.
unique_name as (
    select x.*, array(select l.lexeme from unnest(to_tsvector('english', x.clean)) as l) as lex
    from (
        select *, count(*) over (partition by state_code, clean) as n_same
        from nonprofit
    ) as x
    where x.n_same = 1 and length(x.clean) >= 12
      and (exists (select 1 from topic_city as tc where tc.state_code = x.state_code and tc.city = x.city_norm)
           or x.master_org_id in (select master_org_id from rule_linked))
),

-- Each candidate's rarest word across topic passages: the key passages are looked up by.
org_lex as (
    select u.master_org_id, l.lexeme
    from unique_name as u
    cross join lateral unnest(u.lex) as l(lexeme)
    where cardinality(u.lex) >= 2
),

org_rare as (
    select distinct on (ol.master_org_id) ol.master_org_id, ol.lexeme, coalesce(df.n, 0) as n
    from org_lex as ol
    left join lex_df as df on df.lexeme = ol.lexeme
    order by ol.master_org_id, coalesce(df.n, 0), ol.lexeme
),

-- A two-word name ("Moving Forward", "Working Together") needs a much rarer word than a longer one.
candidate as (
    select u.master_org_id, u.state_code, u.city_norm, u.org_name, u.clean, r.lexeme as rare_lexeme
    from unique_name as u
    inner join org_rare as r on r.master_org_id = u.master_org_id
    cross join n_passages as np
    where r.n between 1 and greatest(1, np.n * (case when cardinality(u.lex) = 2 then {{ common_share_two_words }} else {{ common_share }} end))
)

select
    master_org_id::text as master_org_id,
    state_code::text    as state_code,
    city_norm::text     as city_norm,
    org_name::text      as org_name,
    clean::text         as clean,
    rare_lexeme::text   as rare_lexeme
from candidate
