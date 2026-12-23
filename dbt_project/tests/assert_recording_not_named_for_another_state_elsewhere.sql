{{ config(severity='warn', tags=['data_centers', 'youtube', 'jurisdictions']) }}

/*
#3329: the same check as assert_recording_not_named_for_another_state, for every state that one leaves out. On 2026-12-23 it
found four whole channels under the wrong state: Lowell, Michigan under Arkansas; Commerce, Texas under Colorado; Sunbury,
Pennsylvania under Ohio; and Washington County, Arkansas under Washington, DC (1,899 videos).

A warning, not an error: a meeting that talks about another state's city is flagged too, and one of those must not stop a
nightly build. Review each row and add it to a seed, as the other test says.

Output: one row per flagged recording.
*/

{%- set check_states = var('other_state_check_states', ['AL']) %}
{%- set listed %}({% for s in check_states %}'{{ s }}'{% if not loop.last %}, {% endif %}{% endfor %}){% endset %}

{{ recordings_naming_another_state("state_code is not null and state_code not in " ~ listed) }}
