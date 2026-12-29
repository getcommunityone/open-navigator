// At the end of a meeting's page: the town's other latest meetings, the list its own page shows (#5402, #5569).
import { useQuery } from '@tanstack/react-query'
import { fetchMeetings } from '../../api/meetings'
import LatestMeetingsList from '../place/LatestMeetingsList'

export default function MoreMeetings({ placeId, placeName, meetingId }: { placeId: string; placeName: string; meetingId?: number | null }) {
  const { data } = useQuery({
    queryKey: ['record-more-meetings', placeId],
    queryFn: () => fetchMeetings({ jurisdictionId: placeId, sort: 'recent', limit: 8 }).then((r) => r.items),
    staleTime: 5 * 60 * 1000,
    retry: false,
  })
  if (!data) return null
  return (
    <div className="mb-6 mt-6" data-testid="more-meetings">
      <LatestMeetingsList
        meetings={data}
        place={{ jurisdiction_id: placeId, name: placeName }}
        skip={data.filter((m) => meetingId != null && m.meeting_id === meetingId)}
      />
    </div>
  )
}
