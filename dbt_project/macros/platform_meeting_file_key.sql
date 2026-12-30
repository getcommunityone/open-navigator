{#-
    platform_meeting_file_key (#5716): CivicPlus Agenda Center lists files, so a CivicPlus row's key is the file's own
    id (the "_MMDDYYYY-<number>" of its agenda or minutes URL), never its board. The copies of one file on a site's
    two addresses (with and without www, or an old and a new domain) share it; two files never do, so a board's regular
    meeting and work session on one day stay two. A URL with no such part leaves the row its own id.
    Used by place_platform_meeting (and its singular test) and upcoming_meeting.
-#}

{% macro platform_meeting_file_key(agenda_url, minutes_url, row_id) -%}
coalesce(
    'cp:' || substring({{ agenda_url }} from '_([0-9]{8}-[0-9]+)'),
    'cp:' || substring({{ minutes_url }} from '_([0-9]{8}-[0-9]+)'),
    'id:' || {{ row_id }})
{%- endmacro %}
