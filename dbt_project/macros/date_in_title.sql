{#-
    date_in_title(title_expr) -> date or null (#3218).

    The meeting date written in a recording's title: "April 28, 2026", "Apr. 28th 2026", "4.28.26", "04/28/2026",
    "2026-04-28". The first form found wins, in that order. A day the month doesn't have (2/30) or a year outside
    2000-2035 gives null, never a guess. A title date is evidence about a meeting, not proof: Open Publica writes its
    titles from its own date, which is often the posting day, so it is used only beside other evidence (#3218).
-#}
{% macro date_in_title(title_expr) %}
(
    select case
        when x.n is not null and x.n[3]::int between 2000 and 2035 and x.n[2]::int between 1 and 31
             and extract(month from to_date(x.n[3] || '-' || lower(left(x.n[1], 3)) || '-01', 'YYYY-mon-DD')
                                    + (x.n[2]::int - 1)) = extract(month from to_date(x.n[3] || '-' || lower(left(x.n[1], 3)) || '-01', 'YYYY-mon-DD'))
            then to_date(x.n[3] || '-' || lower(left(x.n[1], 3)) || '-01', 'YYYY-mon-DD') + (x.n[2]::int - 1)
        when x.i is not null and x.i[1]::int between 2000 and 2035 and x.i[2]::int between 1 and 12
             and x.i[3]::int between 1 and 31
             and extract(month from make_date(x.i[1]::int, x.i[2]::int, 1) + (x.i[3]::int - 1)) = x.i[2]::int
            then make_date(x.i[1]::int, x.i[2]::int, 1) + (x.i[3]::int - 1)
        when x.d is not null and x.d[1]::int between 1 and 12 and x.d[2]::int between 1 and 31
             and (case when length(x.d[3]) = 2 then 2000 + x.d[3]::int else x.d[3]::int end) between 2000 and 2035
             and extract(month from make_date(case when length(x.d[3]) = 2 then 2000 + x.d[3]::int else x.d[3]::int end,
                                              x.d[1]::int, 1) + (x.d[2]::int - 1)) = x.d[1]::int
            then make_date(case when length(x.d[3]) = 2 then 2000 + x.d[3]::int else x.d[3]::int end, x.d[1]::int, 1)
                 + (x.d[2]::int - 1)
    end
    from (
        select
            regexp_match({{ title_expr }},
                '(?<![a-z])(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s+([0-3]?[0-9])(?:st|nd|rd|th)?,?\s+(20[0-9]{2})(?![0-9])',
                'i') as n,
            regexp_match({{ title_expr }}, '(?<![0-9])(20[0-9]{2})-([01][0-9])-([0-3][0-9])(?![0-9])') as i,
            regexp_match({{ title_expr }}, '(?<![0-9.])([01]?[0-9])[./-]([0-3]?[0-9])[./-]((?:20)?[0-9]{2})(?![0-9])') as d
    ) as x
)
{% endmacro %}
