// "From this meeting" in a clip's Details (#5590): the meeting's other moments, on a phone too. Pressing one plays it.
import { useId } from 'react'
import { Play } from 'lucide-react'
import { themeLabel } from '../../lib/themeLabel'
import { formatTimestamp } from '../../lib/timestamp'
import { numbered } from '../../utils/meetingTrack'
import type { Reel } from '../../utils/reels'
import LoadError from '../loading/LoadError'
import PanelSkeleton from '../loading/PanelSkeleton'
import { NO_DECISION_CLIPS, ONLY_CLIP } from './MeetingPanel'
import { useMeetingMap } from './useMeetingMap'

export default function FromThisMeeting({ reel, onPlay }: { reel: Reel; onPlay: (reel: Reel) => void }) {
  const titleId = useId()
  const { data, isPending, refetch } = useMeetingMap(reel.meetingId)
  const all = numbered(data?.moments ?? [])
  const others = all.filter((m) => m.reel.id !== reel.id)
  return (
    <section aria-labelledby={titleId} className="mt-5" data-testid="from-this-meeting">
      <h3 id={titleId} className="m-0 text-[17px] font-bold">From this meeting</h3>
      {reel.kind === 'topic' && data === null ? (
        <p className="m-0 mt-1 text-[15px] text-stone-700">{NO_DECISION_CLIPS}</p>
      ) : isPending ? (
        <PanelSkeleton what="the other moments" minHeight={104} />
      ) : all.length === 0 ? (
        <LoadError what="the other moments" onRetry={() => void refetch()} />
      ) : others.length === 0 ? (
        <p className="m-0 mt-1 text-[15px] text-stone-700">{ONLY_CLIP}</p>
      ) : (
        <ul className="m-0 mt-1 list-none p-0">
          {others.map(({ reel: m }) => (
            <li key={m.id} className="border-t border-stone-200">
              <button type="button" onClick={() => onPlay(m)} data-testid="other-moment" className="flex min-h-[52px] w-full items-center gap-3 py-2 text-left hover:bg-stone-50">
                <Play size={16} fill="currentColor" aria-hidden="true" className="shrink-0 text-teal-800" />
                <span className="min-w-0">
                  <span className="block text-[15px] font-semibold leading-snug text-stone-900">{m.headline}</span>
                  <span className="block text-sm leading-snug text-stone-600">
                    <span className="sr-only">Plays from </span>
                    {[formatTimestamp(m.start), themeLabel(m.theme)].filter(Boolean).join(' · ')}
                  </span>
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  )
}
