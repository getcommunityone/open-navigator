{% macro news_gate(src) %}
{#-
    The headline gate for news_story (#1834). `src` is a relation or CTE with one row per candidate story and the columns
    news_story_id, title, url, topic_slug, state_code. Returns each row with one boolean per rule; a row is servable when
    none is true. Conservative: it errs toward withholding. Rules (design page, step 6):
      f_url      the link is not http(s)
      f_term     a word of news_withhold_terms is in the headline (an individual person or incident)
      f_name     a word of news_given_names is in the headline (hyphens split; words that are also ordinary words
                 excepted), unless a roster official of the story's state is named in full ("first last") with that
                 word as the first name, or a reviewed public figure (trending_term_public_figure) is, or the word is
                 directly followed by County, Parish or Borough and the story's state is known ("Walker County";
                 #3211), or the word is part of a city or town name of the story's state (public jurisdictions) that sits
                 in a place phrase: preceded by "city of" or "town of", or directly followed by city, council,
                 commission, mayor, board, police, schools, planning, zoning or school board (#3251, #5796; "Jackson council" passes, "Jackson Smith"
                 does not). Words inside a phrase of news_non_person_names (a business or building, "Rural King", #5295; a
                 holiday, "Christmas Eve", #5928; a space in a phrase also matches an apostrophe)
                 are not read; the same word elsewhere in the headline still is. Same rules as core_lib.privacy.news_gate.
      f_initial  an initial before a space ("J. Smith", "John A. Smith"), not inside "U.S." or "D.C."
      f_caps     the headline is mostly capital letters
      f_school   the topic is about schools (slug has school, education or student): no headline is served
    A bare surname is not caught by any rule; a headline with a bare surname and nothing else can pass.
-#}
with src as (
    select * from {{ src }}
),

non_person as (
    -- null when the seed is empty; the coalesce below then reads the whole headline
    select '\m(' || replace(string_agg(phrase, '|'), ' ', '[ ''’]') || ')\M' as re
    from {{ ref('news_non_person_names') }}
),

tok as (
    select s.news_story_id, t.w
    from src as s
    cross join non_person as np
    cross join lateral (
        select distinct w
        from unnest(regexp_split_to_array(
            coalesce(regexp_replace(lower(s.title), np.re, ' ', 'g'), lower(s.title)), '[^a-z]+'
        )) as u(w)
        where w <> ''
    ) as t
),

hit as (
    select tok.news_story_id, tok.w
    from tok
    join {{ ref('news_given_names') }} as g on g.name = tok.w
    where tok.w not in (select name from {{ ref('news_given_name_ordinary_words') }})
),

place as (
    select distinct
        upper(j.state_code) as state_code,
        trim(regexp_replace(lower(j.name), '[^a-z]+', ' ', 'g')) as name_norm
    from {{ ref('jurisdictions') }} as j
    where j.jurisdiction_type in ('city', 'town') and j.state_code is not null and j.name is not null
),

official as (
    select
        upper(p.state_code) as state_code,
        lower((regexp_match(trim(regexp_replace(p.full_name, '[^A-Za-z'' -]', ' ', 'g')), '^([A-Za-z'']+)'))[1]) as first_name,
        lower((regexp_match(trim(regexp_replace(p.full_name, '[^A-Za-z'' -]', ' ', 'g')), '([A-Za-z'']+)$'))[1]) as last_name
    from {{ ref('person_government') }} as p
    where p.full_name is not null and coalesce(p.is_current, true)
),

name_hit as (
    select distinct h.news_story_id
    from hit as h
    join src as s on s.news_story_id = h.news_story_id
    where not (s.state_code is not null and s.title ~* ('\m' || h.w || '\s+(county|parish|borough)\M'))
      and not exists (
            select 1 from place as pl
            where s.state_code is not null
              and pl.state_code = upper(s.state_code)
              and pl.name_norm <> ''
              and pl.name_norm ~ ('(^| )' || h.w || '( |$)')
              and (' ' || trim(regexp_replace(lower(s.title), '[^a-z]+', ' ', 'g')) || ' ') ~
                  (' ((city of|town of) ' || pl.name_norm || '|' || pl.name_norm
                   || ' (city|council|commission|mayor|board|police|schools|planning|zoning|school board)) ')
        )
      and not exists (
            select 1 from official as o
            where o.state_code = upper(s.state_code)
              and o.first_name = h.w
              and o.last_name is not null and o.last_name <> o.first_name
              and s.title ~* ('\m' || o.first_name || '\s+(\w+\s+)?' || o.last_name || '\M')
        )
      and not exists (
            select 1 from {{ ref('trending_term_public_figure') }} as f
            where f.term ~ '^[a-z ]+$'
              and s.title ~* ('\m' || f.term || '\M')
              and h.w = any(string_to_array(f.term, ' '))
        )
),

terms as (
    select
        (select string_agg(term, '|') from {{ ref('news_withhold_terms') }} where not case_sensitive)  as ci_re,
        (select string_agg(term, '|') from {{ ref('news_withhold_terms') }} where case_sensitive)      as cs_re
)

select
    s.news_story_id,
    s.title,
    s.url,
    s.topic_slug,
    s.state_code,
    not coalesce(s.url ~* '^https?://', false)                                                         as f_url,
    (s.title ~* ('\m(' || terms.ci_re || ')\M') or s.title ~ ('\m(' || terms.cs_re || ')\M'))           as f_term,
    (nh.news_story_id is not null)                                                                     as f_name,
    (s.title ~ '(^|[^A-Za-z.])[A-Z]\.\s')                                                              as f_initial,
    (length(regexp_replace(s.title, '[^A-Z]', '', 'g'))::numeric
        / greatest(length(regexp_replace(s.title, '[^A-Za-z]', '', 'g')), 1) > 0.5)                    as f_caps,
    (s.topic_slug ~* '(school|education|student)')                                                     as f_school
from src as s
cross join terms
left join name_hit as nh on nh.news_story_id = s.news_story_id
{% endmacro %}
