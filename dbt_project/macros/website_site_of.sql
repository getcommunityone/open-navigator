{#- The site an address belongs to: its host without www., or host and page on a host many places share (#5738). -#}
{%- macro website_site_of(url) -%}
regexp_replace(
    {%- set bare = "regexp_replace(lower(btrim(" ~ url ~ ")), '^(?:[a-z][a-z0-9+.-]*://)?(?:[^/@]*@)?(?:www\.)?', '')" %}
    case
        -- Many places share one of these hosts, each on its own page: the page is the site.
        when {{ bare }} ~ '^(sites\.google\.com|[a-z.]*facebook\.com|[a-z]{2}\.gov)/[^?#]'
            then regexp_replace({{ bare }}, '[?#].*$', '')
        else regexp_replace({{ bare }}, '[/:?#].*$', '')
    end, '/+$', '')
{%- endmacro %}
