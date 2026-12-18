// A place's recordings when none is recent (#4221). Before this, such a place said it had no recorded meetings.
import { useState } from 'react'
import { Link } from 'react-router-dom'
import type { PlaceRecordings } from '../../api/placeSchools'
import { usePlaceRecordings } from '../../hooks/usePlaceSchools'
import { shortDate } from '../../utils/townPaths'

const MOST = 200
const RECENT_DAYS = 90

export function RecordingList({ data, placeName, onMore, today = new Date() }: {
  data: PlaceRecordings
  placeName: string
  onMore?: () => void
  today?: Date
}) {
  const newest = data.recordings[0]?.meeting_date
  const old = newest ? today.getTime() - new Date(`${newest}T12:00:00`).getTime() > RECENT_DAYS * 86_400_000 : false
  return (
    <section className="mt-4" aria-labelledby="past-recordings" data-testid="past-recordings">
      <h2 id="past-recordings" className="text-2xl font-bold text-gray-900">
        Recorded meetings
      </h2>
      <p className="mt-1 text-gray-700">
        We have {data.total.toLocaleString()} {data.total === 1 ? 'recording' : 'recordings'} for {placeName}{old ? ', and none from the last few months' : ''}.
      </p>
      <ul className="mt-3 divide-y divide-gray-100 overflow-hidden rounded-lg border border-gray-200 bg-white">
        {data.recordings.map((r) => (
          <li key={r.video_id}>
            <Link to={`/meetings/video/${encodeURIComponent(r.video_id)}`} className="block px-4 py-3 hover:bg-gray-50">
              <span className="font-medium text-gray-900">{r.title}</span>
              {r.meeting_date && <span className="block text-sm text-gray-600">{shortDate(r.meeting_date)}</span>}
            </Link>
          </li>
        ))}
      </ul>
      {onMore && (
        <button type="button" onClick={onMore} className="mt-3 rounded-full border border-gray-400 bg-white px-5 py-2 font-semibold text-gray-900 hover:bg-gray-50">
          Show more
        </button>
      )}
    </section>
  )
}

export default function PastRecordings({ jurisdictionId, placeName, fallback }: {
  jurisdictionId: string
  placeName: string
  /** Shown only once we know the place has no recording at all. */
  fallback: React.ReactNode
}) {
  const [limit, setLimit] = useState(20)
  const { data, isPending, isError } = usePlaceRecordings(jurisdictionId, true, limit)
  if (isPending) return null
  // A failed lookup is not proof of none, so it says neither.
  if (isError || !data) return <p className="mt-4 text-gray-700">We couldn't load this place's recordings. Please try again later.</p>
  if (data.total === 0) return <>{fallback}</>
  return <RecordingList data={data} placeName={placeName} onMore={data.recordings.length < Math.min(data.total, MOST) ? () => setLimit(MOST) : undefined} />
}
