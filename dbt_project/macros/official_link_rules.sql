{#-
    Rules for the government links behind public_service_link (#5588). Each returns one SQL expression.

    web_host(url)            the host of an http(s) address, lower case, without "www."; null for anything else. The host is
                             what follows any "name@" part, so https://library.municode.com@example.org is example.org.
    host_is_on(host, site)   true when host is site or a name under it. The dot matters: notecode360.com and
                             ecode360.com.example.org are not on ecode360.com.
    place_letters(name)      a place's name as letters only, without its type word: "St. Louis County" -> "stlouis",
                             so it can be looked for in an address (saint, mount and fort read as st, mt and ft).
    link_label(text)         a link's words: lower case, "&" as "and", without "(opens in a new tab)".
    link_name(text)          a link's words as a reader sees them, without "(opens in a new tab)", arrows and icons.
    without_tracking(url)    the address without the parts that follow a person or a visit (a mailing's code for one
                             inbox, an ad click, a session or bot-check number) and without a "name@" before the host.
                             Every other part stays as it was.
-#}

{% macro web_host(url) -%}
regexp_replace(
    rtrim(substring(lower(btrim({{ url }})) from '^https?://(?:[^/?#@]*@)?([^/?#:@]+)'), '.'),
    '^www[0-9]*\.', ''
)
{%- endmacro %}


{% macro host_is_on(host, site) -%}
({{ host }} = {{ site }} or right({{ host }}, length({{ site }}) + 1) = '.' || {{ site }})
{%- endmacro %}


{% macro place_letters(name) -%}
replace(replace(replace(
    regexp_replace(
        regexp_replace(
            replace(lower({{ name }}), '_', ' '),
            '\m(county|parish|borough|municipality|charter|city|town|village|township|consolidated|unified|metropolitan|government|balance|and)\M',
            ' ', 'g'
        ),
        '[^a-z]', '', 'g'
    ),
    'saint', 'st'), 'mount', 'mt'), 'fort', 'ft')
{%- endmacro %}


{% macro link_label(text) -%}
btrim(regexp_replace(
    regexp_replace(
        replace(replace(lower(coalesce({{ text }}, '')), '&', ' and '), '_', ' '),
        '\(?\m(link )?opens? (in|a|external)\M.*$|\(external[^)]*\)?', ' ', 'g'
    ),
    '[^a-z0-9]+', ' ', 'g'
))
{%- endmacro %}


{% macro link_name(text) -%}
nullif(regexp_replace(
    regexp_replace(
        {{ text }},
        '\s*\(?\m(link )?opens?[ _](in|a|external)(\M|_).*$|\s*\((external|exit)[^)]*\)', '', 'gi'
    ),
    '^[^[:alnum:]]+|[^[:alnum:])]+$', '', 'g'
), '')
{%- endmacro %}


{% macro without_tracking(url) -%}
regexp_replace(
    regexp_replace(
        regexp_replace(
            regexp_replace({{ url }}, '^(https?://)[^/?#@]*@', '\1', 'i'),
            '([?&])(utm_[a-z_]+|fbclid|gclid|msclkid|mc_[ce]id|_cldee|recipientid|esid|cfid|cftoken|jsessionid|phpsessid|__cf_chl_[a-z_]+)=[^&#]*',
            '\1', 'gi'
        ),
        '([?&])&+', '\1', 'g'
    ),
    '[?&]+(#|$)', '\1'
)
{%- endmacro %}
