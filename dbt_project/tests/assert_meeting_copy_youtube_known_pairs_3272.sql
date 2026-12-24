-- #3272: pairs of YouTube videos with one government, date and title, read by hand on 2026-12-23. The first 14 are one
-- recording uploaded twice or clipped (the closest calls of 120 checked: their shared passages come in the same order);
-- the other 12 open as different meetings (a council and a library board, March 1 and March 15). Fails when the first
-- are counted apart or the others are merged. A pair with a video we no longer hold is skipped.

with known (a_id, b_id, is_one_meeting) as (
    values
    ('Kmzgy4hd4WU', 'MAPJxRF4hvI', true),
    ('I-OWo4f4s40', 'QWERmaRqhHk', true),
    ('-OPweV5z0aQ', 'DEruWRDhgqY', true),
    ('XTOpBo4hj-M', 'YJw0NpfW7Po', true),
    ('hSw8QQedhIs', 'gD7FnBTIOTw', true),
    ('TFcEXrZhASo', 'y9H5FnTMmg8', true),
    ('Pc59saf1RPk', 'NKGkljXw45U', true),
    ('x90TGcFP_xA', 'DH57K_O5I5g', true),
    ('hd0cKD5szZA', 'FPJrOtRzDNA', true),
    ('oBEldD6Mz3c', 'prYeO_VvlZo', true),
    ('T1WComIW1NM', 'byboRBB1h2g', true),
    ('YBPlKMI9yHw', 'CXLDzPdDDAQ', true),
    ('gY2MIDHRGSM', 'JwayvUoOKQc', true),
    ('uurxte5MxNY', 'M3XEgP6nO6I', true),
    ('Gdo1oOV0S1M', 'vsmVF3d11Nc', false),
    ('ZNS4LfOhqho', 'nCGkQH_Ttnk', false),
    ('8IV4xp02F5I', 'nQSKpbny8ME', false),
    ('dXzYo67gRdw', 'uUVYjD5_618', false),
    ('-xelxNDPLVc', 'oWsT0_0kXxk', false),
    ('8N2VJwiqvvE', 'oOs3EJ7nfe4', false),
    ('GOo4EdKBnzk', 'xemJ5u9eeXo', false),
    ('NqEudHU9OVU', 'g8iDa7cx6Vo', false),
    ('-pkDFOLqLhY', 'SFU6NEnbBAY', false),
    ('mJZcpDL9g6Q', 'yI8h4m6wrVU', false),
    ('iG_p575aql8', 'vLoxdSPHS5c', false),
    ('5jiHn3ktGss', 'mQhReyBd7MM', false)
)

select n.a_id, n.b_id, n.is_one_meeting, a.meeting_key as a_key, b.meeting_key as b_key
from known as n
join {{ ref('meeting_source_map') }} as a on a.source_id = n.a_id
join {{ ref('meeting_source_map') }} as b on b.source_id = n.b_id
where (a.meeting_key = b.meeting_key) <> n.is_one_meeting
