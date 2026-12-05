{% macro is_healthcare_org_name(name_expr) -%}
    /*
        True when an organization name unambiguously identifies a hospital,
        health system, medical center/clinic/group, urgent-care provider, or
        hospice — and does NOT name a place of worship, chaplaincy, fellowship,
        evangelism ministry, or spiritual-health group (#1227).

        HIFLD's "All Places of Worship" dataset pulls IRS 501(c)(3) group-
        exemption subordinates of religious denominations, which includes
        church-affiliated hospitals and health systems (Adventist Health System,
        Mercy Health, Providence Health & Services, Candler Hospital, etc.).
        Keeping those rows as `org_type = 'church'` / `org_subtype = 'place_of_worship'`
        puts health systems under "Places of worship" in search (#1221).
    */
    (
        coalesce({{ name_expr }}, '') ~* '\m(hospitals?|healthcare|health|medical\s+(?:center|clinic|group)|urgent\s+care|hospice)\M'
        and coalesce({{ name_expr }}, '') !~* '\m(church|churches|chapel|temple|mosque|synagogue|congregation|eglise|chaplain|chaplaincy|fellowship|evangelism|evangelistic|spirituality|spiritual\s+health)\M'
    )
{%- endmacro %}
