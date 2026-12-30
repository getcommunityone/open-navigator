// One meeting's clips (`GET /api/reels/meetings/{id}`), for the panel beside the clip, Details and the Topic map: asked once.
import { useQuery } from '@tanstack/react-query'
import { fetchMeetingMap } from '../../api/reelMap'

/** With no meeting page (`null`), nothing is asked. */
export const useMeetingMap = (meetingId: number | null) =>
  useQuery({
    queryKey: ['reels', 'meeting-map', meetingId],
    queryFn: () => fetchMeetingMap(meetingId!),
    enabled: meetingId !== null,
    staleTime: 10 * 60_000,
    retry: 1,
  })
