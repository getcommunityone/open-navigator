{{ config(severity='error', tags=['data_centers', 'youtube', 'jurisdictions']) }}

/*
#3008: recordings of other governments were filed under Alabama places (Jackson County, Michigan under Jackson County,
Alabama; Montgomery County, Indiana; Douglas County, Georgia; Coffee County, Tennessee; Tennessee Valley Authority board
meetings under Scottsboro). The reviewed fixes live in the seed youtube_channel_attribution_override.

This test fails when a served data center recording, filed under a state in var other_state_check_states, has captions
that name another state far more often than the filed state. The rule is in the macro recordings_naming_another_state.

An error only for the states in the var (Alabama). assert_recording_not_named_for_another_state_elsewhere warns about the
rest. Fix a failure with a reviewed seed row: in youtube_channel_attribution_override when the filing is wrong, in
reviewed_other_state_mention when it is right. Never widen the rule.

Output: one row per flagged recording.
*/

{%- set check_states = var('other_state_check_states', ['AL']) %}
{%- set listed %}({% for s in check_states %}'{{ s }}'{% if not loop.last %}, {% endif %}{% endfor %}){% endset %}

{{ recordings_naming_another_state("state_code in " ~ listed) }}
