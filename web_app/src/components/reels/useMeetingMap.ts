// One meeting's clips (`GET /api/reels/meetings/{id}`), for the panel beside the clip, Details and the Topic map: asked once.
import { useQuery } from '@tanstack/react-query'
import { fetchMeetingMap } from '../../api/reelMap'

export const useMeetingMap = (meetingId: number) =>
  useQuery({
    queryKey: ['reels', 'meeting-map', meetingId],
    queryFn: () => fetchMeetingMap(meetingId),
    staleTime: 10 * 60_000,
    retry: 1,
  })
