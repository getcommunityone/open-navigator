{{ config(tags=['data_quality', 'policy-analysis']) }}

-- A recorded meeting decision cannot be dated in the future (typo years like
-- 2926-03-16 on Dover, MA video ZOemQ_WclcI, #1998) or before 1990 (typo
-- years like 1010-08-24 on 6Ny1baTqiKI). event_youtube_with_jurisdiction
-- replaces out-of-range bronze dates with a plausible published_at day or NULL.

select
    event_policy_decision_id,
    video_id,
    event_date,
    headline
from {{ ref('event_policy_decision') }}
where event_date is not null
  and (event_date > current_date + 1 or event_date < date '1990-01-01')
