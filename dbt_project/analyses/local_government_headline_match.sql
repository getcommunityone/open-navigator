/*
    How the free word rule local_government_headline agrees with Jev on every headline Jev has answered (#5673).
    precision: of the headlines the rule takes, the share Jev also said yes to. recall: of Jev's yeses, the share the
    rule takes. 'held-out half' is the half not used to write the rule (by the last hex digit of md5(url)); a changed
    rule should be judged on a fresh split. Read-only. Run:

        dbt compile --select local_government_headline_match
        psql "$LOCAL_DATABASE_URL" -f target/compiled/open_navigator_dbt/analyses/local_government_headline_match.sql
*/

with answered as (
    select
        s.source,
        md5(s.url)                                                  as url_key,
        sc.is_local_government_action                               as jev,
        regexp_replace(btrim(s.title), '^\W*Patch (AM|PM):\s*', '') as title
    from {{ ref('stg_jev__news_headline_screen') }} as sc
    join {{ ref('stg_news_item') }} as s on s.news_item_id = sc.news_item_id
    where nullif(btrim(s.title), '') is not null
),

judged as (
    select
        source,
        jev,
        case ('x' || substr(url_key, 32, 1))::bit(4)::int % 2 when 0 then 'tune half' else 'held-out half' end as half,
        {{ local_government_headline('title') }} as rule
    from answered
),

grouped as (
    select 'all' as headlines_of, jev, rule from judged
    union all
    select half, jev, rule from judged
    union all
    select source, jev, rule from judged
)

select
    headlines_of,
    count(*)                             as headlines,
    count(*) filter (where jev)          as jev_yes,
    count(*) filter (where rule)         as rule_yes,
    round(count(*) filter (where rule and jev)::numeric / nullif(count(*) filter (where rule), 0), 3) as precision,
    round(count(*) filter (where rule and jev)::numeric / nullif(count(*) filter (where jev), 0), 3)  as recall
from grouped
group by headlines_of
order by headlines_of
