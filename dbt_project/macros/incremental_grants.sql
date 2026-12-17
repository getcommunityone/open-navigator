{#
  Helpers for the incremental grant tables (#4054): int_grants__line and grant.
#}

{% macro grant_line_rule_version() -%}
{#- Changes when a line must be classified again: the patterns seed, or `line_rules`. Raise `line_rules` by hand when the
    SQL in int_grants__line, is_same_charity or the staging cleaning changes a value without changing grant_id. -#}
{%- set line_rules = 1 -%}
(
    select '{{ line_rules }}:' || md5(coalesce(string_agg(p::text, '|' order by p.pattern_id), ''))
    from {{ ref('patient_assistance_pattern') }} p
)
{%- endmacro %}


{% macro drop_stale_grant_filings() %}
{#-
    In-transaction pre_hook of int_grants__line. Deletes the lines of every filing that is no longer the latest, whose
    lines changed, or that was classified by older rules. The model then reads the latest filings that have no lines, in
    the same transaction, so readers never see the gap.

    Stops, with nothing changed, when more than grant_max_removed_share (default 10%) of the filings are gone from bronze
    altogether: that is an unfinished or failed load, not 10% of the filings withdrawn.
-#}
  {% if execute and is_incremental() %}
    {%- set have = adapter.get_columns_in_relation(this) | map(attribute='name') | list -%}
    {%- if 'filing_key' not in have -%}
      {{ exceptions.raise_compiler_error(
           "int_grants__line was built before #4054 and has no filing_key. Build it from scratch once: see 'Grant tables' "
           ~ "in web_docs/docs/development/dbt-warehouse-performance.md") }}
    {%- endif -%}
    create temporary table grant_filing_held on commit drop as
        select filing_key, filing_hash, line_rule_version
        from {{ this }}
        group by 1, 2, 3;

    do $grant_filings$
    declare
        held bigint;
        gone bigint;
    begin
        select count(*), count(*) filter (where f.filing_key is null)
        into held, gone
        from grant_filing_held h
        left join {{ ref('int_grants__filing') }} f on f.filing_key = h.filing_key;
        if gone > held * {{ var('grant_max_removed_share', 0.10) }} then
            raise exception 'int_grants__line: % of % filings are gone from bronze. Check the grant load before building',
                gone, held;
        end if;
    end
    $grant_filings$;

    delete from {{ this }} t
    using grant_filing_held h
    where h.filing_key = t.filing_key
      and not exists (
          select 1
          from {{ ref('int_grants__filing') }} f
          where f.filing_key = h.filing_key
            and f.is_latest
            and f.content_hash = h.filing_hash
            and h.line_rule_version = {{ grant_line_rule_version() }}
      )
  {% else %}
    select 1
  {% endif %}
{% endmacro %}


{% macro drop_removed_grants() %}
{#-
    In-transaction post_hook of grant. Deletes the grants that should no longer be there: the line is gone or is now left
    out, or the grantor has no organization record any more. company_grant has a foreign key to grant, so its rows for
    those grants go first; it is rebuilt after grant anyway.

    Stops, and undoes the whole run, when that is more than grant_max_removed_share (default 10%) of the grants.
-#}
  {% if execute and is_incremental() %}
    {%- set company_grant = adapter.get_relation(
          database=this.database, schema=this.schema, identifier='company_grant') -%}
    create temporary table grant_removed on commit drop as
        select g.grant_id
        from {{ this }} g
        left join {{ ref('int_grants__line') }} l
            on l.grant_id = g.grant_id
            and not l.is_left_out_transfer
            and l.patient_assistance_rule_id is null
        left join {{ ref('mdm_organization_nonprofit') }} m on m.ein = g.grantor_ein
        where l.grant_id is null
           or m.ein is null;

    do $grant_removed$
    declare
        total bigint;
        removed bigint;
    begin
        select count(*) into total from {{ this }};
        select count(*) into removed from grant_removed;
        if removed > total * {{ var('grant_max_removed_share', 0.10) }} then
            raise exception 'grant: this run would remove % of % grants. Check int_grants__line and mdm_organization_nonprofit',
                removed, total;
        end if;
    end
    $grant_removed$;
    {% if company_grant is not none %}
    delete from {{ company_grant }} c using grant_removed r where r.grant_id = c.grant_id;
    {% endif %}
    delete from {{ this }} g using grant_removed r where r.grant_id = g.grant_id
  {% else %}
    select 1
  {% endif %}
{% endmacro %}
