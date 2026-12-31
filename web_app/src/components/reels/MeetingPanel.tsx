// "The whole meeting" (#5590): from 1,024 px, everything we have from the clip's meeting beside it: where and when, a line
// of numbered marks, and the same moments as a list. The clip on screen is marked in both, with its decision's sentence.
// Only the list scrolls: the line stays in view, and its marks don't move from under the pointer that presses them.
import { useEffect, useMemo, useRef } from 'react'
import { Link } from 'react-router-dom'
import { ChevronRight, Play } from 'lucide-react'
import { formatDateOnly } from '../../lib/dates'
import { outcomeLabel, outcomeTone } from '../../utils/decisionOutcome'
import { themeLabel } from '../../lib/themeLabel'
import { formatTimestamp } from '../../lib/timestamp'
import { numbered } from '../../utils/meetingTrack'
import { moments as momentCount } from '../../utils/reelMap'
import { CLIP_DATE, voteTally, type Reel } from '../../utils/reels'
import { townPath } from '../../utils/townPaths'
import LoadError from '../loading/LoadError'
import PanelSkeleton from '../loading/PanelSkeleton'
import { TONE_CLASS } from '../record/recordText'
import MeetingTrack from './MeetingTrack'
import { DARK_LOADING } from './map/mapColors'
import SaidInClip from './SaidInClip'
import { useMeetingMap } from './useMeetingMap'

const link = 'inline-flex min-h-[44px] items-center gap-1 rounded-full border border-stone-400 px-4 text-[15px] font-bold text-white hover:bg-[#292524]'

export const ONLY_CLIP = 'This is the only decision clip we have from this meeting.'
/** A topic clip can come from a recording with no decision clip, or with no meeting page at all. */
export const NO_DECISION_CLIPS = 'We have no decision clips from this meeting.'

/** The result on the record, with its vote when both sides were counted. */
function Result({ reel }: { reel: Reel }) {
  const outcome = outcomeLabel(reel.outcome)
  const tally = voteTally(reel.voteYes, reel.voteNo)
  if (!outcome) return null
  return (
    <p className="m-0 flex flex-wrap items-center gap-2 px-2.5 pb-2 pl-[50px] text-[15px] font-semibold text-stone-100" data-testid="panel-result">
      <span className={`rounded-md px-2 py-0.5 text-sm font-bold ${TONE_CLASS[outcomeTone(reel.outcome)]}`}>{outcome}</span>
      {tally && `${tally} vote`}
    </p>
  )
}

function UpNext({ clips, onPlay }: { clips: readonly Reel[]; onPlay: (reel: Reel) => void }) {
  return (
    <section aria-labelledby="up-next" data-testid="up-next">
      <h3 id="up-next" className="m-0 text-[17px] font-bold">Next clips</h3>
      <ul className="m-0 mt-1 list-none p-0">
        {clips.map((c) => (
          <li key={c.id} className="border-t border-stone-700">
            <button type="button" onClick={() => onPlay(c)} data-testid="up-next-clip" className="flex min-h-[52px] w-full items-center gap-3 px-2.5 py-2 text-left hover:bg-[#292524]">
              <Play size={16} fill="currentColor" aria-hidden="true" className="shrink-0 text-teal-300" />
              <span className="min-w-0">
                <span className="line-clamp-2 text-[15px] font-bold leading-snug">{c.headline}</span>
                <span className="block text-sm leading-snug text-stone-300">{[c.place, formatDateOnly(c.date, CLIP_DATE), themeLabel(c.theme)].filter(Boolean).join(' · ')}</span>
              </span>
            </button>
          </li>
        ))}
      </ul>
    </section>
  )
}

const NO_CLIPS: readonly Reel[] = []

/** `upNext`: the clips after this one in the reader's list. They stand here only when the meeting has nothing more (#5861). */
export default function MeetingPanel({ reel, onPlay, upNext = NO_CLIPS, onUpNext }: {
  reel: Reel
  onPlay: (reel: Reel) => void
  upNext?: readonly Reel[]
  onUpNext?: (reel: Reel) => void
}) {
  const { data, isPending, refetch } = useMeetingMap(reel.meetingId)
  const all = useMemo(() => numbered(data?.moments ?? []), [data])
  const none = reel.meetingId === null || (reel.kind === 'topic' && data === null)
  // One moment, or none of its own: the rest of the space is for what was said and what comes next.
  const alone = none || all.length === 1
  // A clip changed with Prev, Next or a mark can be out of the list's view.
  const row = useRef<HTMLLIElement>(null)
  useEffect(() => {
    row.current?.scrollIntoView?.({ block: 'nearest' })
  }, [reel.id, all])
  return (
    <section aria-labelledby="whole-meeting" data-testid="meeting-panel" className="flex min-w-0 flex-1 flex-col gap-4 pt-4 text-white">
      <div className="shrink-0">
        <h2 id="whole-meeting" className="font-display text-2xl font-bold leading-tight">The whole meeting</h2>
        <p className="mb-0 mt-1 text-[15px] text-stone-200" data-testid="meeting-head">
          {[reel.place, reel.bodyName, formatDateOnly(reel.date, CLIP_DATE), all.length > 0 && momentCount(all.length)].filter(Boolean).join(' · ')}
        </p>
      </div>
      <MeetingTrack moments={all} currentId={reel.id} onPlay={onPlay} className="shrink-0" />
      <div className="relative flex min-h-0 flex-1 flex-col gap-4 overflow-y-auto overscroll-contain pb-4 [scrollbar-color:#57534e_transparent]" data-testid="panel-list">
        {none ? (
          <p className="m-0 text-[15px] text-stone-200">{NO_DECISION_CLIPS}</p>
        ) : isPending ? (
          <PanelSkeleton className={DARK_LOADING} what="this meeting" minHeight={320} />
        ) : all.length === 0 ? (
          <LoadError className="!text-stone-200" what="this meeting’s clips" onRetry={() => void refetch()} />
        ) : (
          <>
            <ol aria-label="Moments of this meeting" className="m-0 flex list-none flex-col gap-1 p-0">
              {all.map(({ n, reel: m }) => {
                const on = m.id === reel.id
                return (
                  <li key={m.id} ref={on ? row : undefined} className={`rounded-r-lg border-l-[3px] ${on ? 'border-amber-300 bg-[#292524]' : 'border-transparent'}`}>
                    <button type="button" onClick={() => onPlay(m)} aria-current={on ? 'true' : undefined} data-testid="panel-moment" className="flex min-h-[52px] w-full items-center gap-3 rounded-r-lg px-2.5 py-1.5 text-left hover:bg-[#292524]">
                      <span className={`grid h-7 w-7 shrink-0 place-items-center rounded-full text-sm font-bold tabular-nums ${on ? 'bg-[#fcd34d] text-stone-900' : 'bg-[#44403c] text-white'}`} aria-hidden="true">{n}</span>
                      <span className="min-w-0">
                        <span className="block text-[15px] font-bold leading-snug">{m.headline}</span>
                        <span className="block text-sm leading-snug text-stone-300">
                          <span className="sr-only">Plays from </span>
                          {[formatTimestamp(m.start), themeLabel(m.theme)].filter(Boolean).join(' · ')}
                        </span>
                      </span>
                    </button>
                    {on && <Result reel={m} />}
                    {on && m.summary && (
                      <p className="m-0 px-2.5 pb-3 pl-[50px] text-[15px] leading-snug text-stone-100" data-testid="panel-summary">
                        <span className="mr-1.5 rounded bg-stone-950 px-1.5 py-0.5 text-[13px] font-semibold text-amber-300">Summary</span>
                        {m.summary}
                      </p>
                    )}
                  </li>
                )
              })}
            </ol>
          </>
        )}
        {alone && <SaidInClip key={reel.id} reel={reel} dark />}
        <div className="flex flex-wrap gap-2">
          <Link to={reel.meetingUrl} className={link}>Full meeting, from this moment <ChevronRight size={18} aria-hidden="true" /></Link>
          {reel.jurisdictionId && reel.townName && (
            <Link to={townPath(reel.jurisdictionId)} className={link}>More from {reel.townName} <ChevronRight size={18} aria-hidden="true" /></Link>
          )}
        </div>
        {alone && onUpNext && upNext.length > 0 && <UpNext clips={upNext} onPlay={onUpNext} />}
      </div>
    </section>
  )
}
