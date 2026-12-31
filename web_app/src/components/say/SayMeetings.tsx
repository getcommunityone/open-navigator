// The meetings behind one subject or company (#5567): which ones, how many speakers, and where to hear one of them.
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { Play } from 'lucide-react'
import { fetchDataCenterCommentMeetings, type DataCenterCommentMeetings } from '../../api/dataCenters'
import { clockTime } from '../../lib/youtubeEmbed'
import { meetingPageHref } from '../../lib/meetingHref'
import { fmt } from '../../utils/stanceGame'
import LoadError from '../loading/LoadError'
import PanelSkeleton from '../loading/PanelSkeleton'
import { quoteDate } from '../stance/quoteCardUtils'
import { COMMENT_YEAR, count } from './sayWords'

const FIRST = 6
const LIMIT = 50
const FOCUS = 'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700'
export const MORE = `inline-flex min-h-[44px] items-center rounded-lg border border-stone-300 bg-white px-4 text-sm font-semibold text-teal-800 hover:bg-teal-50 ${FOCUS}`

export function SayMeetingsView({ data }: { data: DataCenterCommentMeetings }) {
  const [all, setAll] = useState(false)
  const items = data.items ?? []
  const shown = all ? items : items.slice(0, FIRST)
  return (
    <div data-testid="wps-meetings">
      <p className="m-0 text-sm text-stone-700">
        <strong className="text-stone-900">{data.label}</strong>: {count(data.total_speakers ?? 0, 'speaker')} at {count(data.total_meetings ?? 0, 'meeting')}. Most speakers first.
      </p>
      <ul className="m-0 mt-1 list-none divide-y divide-stone-200 p-0">
        {shown.map((m) => {
          const where = [m.jurisdiction_name, m.state_code].filter(Boolean).join(', ') || 'Public meeting'
          const href = meetingPageHref({ videoId: m.video_id, startSeconds: m.start_seconds })
          const words = (
            <>
              <span className="min-w-0">
                <span className="block font-semibold text-stone-900">{where}</span>
                <span className="block text-[13px] text-stone-600">{[quoteDate(m.meeting_date), `${fmt(m.speakers)} of ${count(m.speakers_total, 'speaker')}`].filter(Boolean).join(' · ')}</span>
              </span>
              {href && (
                <span className="inline-flex flex-none items-center gap-1 text-sm font-semibold text-teal-800">
                  <Play size={13} fill="currentColor" aria-hidden="true" />
                  {m.start_seconds ? `Hear one at ${clockTime(m.start_seconds)}` : 'Open the meeting'}
                </span>
              )}
            </>
          )
          const box = 'flex min-h-[52px] items-center justify-between gap-3 px-1 py-2 text-inherit no-underline max-[479px]:flex-col max-[479px]:items-start max-[479px]:gap-1'
          return <li key={m.video_id}>{href ? <Link to={href} className={`${box} rounded hover:bg-teal-50 ${FOCUS}`}>{words}</Link> : <div className={box}>{words}</div>}</li>
        })}
      </ul>
      {!all && items.length > FIRST && (
        <button type="button" className={`mt-2 ${MORE}`} onClick={() => setAll(true)}>
          Show {items.length - FIRST} more meetings
        </button>
      )}
      {all && (data.total_meetings ?? 0) > items.length && <p className="m-0 mt-2 text-[13px] text-stone-600">These are the {items.length} with the most speakers, of {fmt(data.total_meetings ?? 0)}.</p>}
    </div>
  )
}

/** `townId`: the meetings of that town's own governments, as the bar counts them (#5831). */
export default function SayMeetings({ kind, itemKey, state, townId = null }: { kind: 'concern' | 'company'; itemKey: string; state: string | null; townId?: string | null }) {
  const place = townId ?? state ?? ''
  const q = useQuery({
    queryKey: ['say-meetings', kind, itemKey, COMMENT_YEAR, place],
    queryFn: () => fetchDataCenterCommentMeetings({ kind, key: itemKey, year: COMMENT_YEAR, state, townId, limit: LIMIT }),
    staleTime: 10 * 60_000,
    retry: 1,
  })
  if (q.isPending) return <PanelSkeleton what="the meetings" minHeight={300} />
  if (q.isError) return <LoadError what="the meetings" onRetry={() => void q.refetch()} />
  // A new list starts closed: a longer list opened for one subject doesn't carry over to the next.
  return <SayMeetingsView key={`${kind}-${itemKey}-${place}`} data={q.data} />
}
