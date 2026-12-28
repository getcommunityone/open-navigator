// One reel, full height: the clip, its caption and the actions. The video is YouTube's own player, loaded only when the
// reader presses Play, and nothing covers it: swipes start on the space above and below it. One row above the video
// holds the outcome with its vote, Save and Follow (#5475).
import { useRef, type PointerEvent } from 'react'
import { Link } from 'react-router-dom'
import { Check, ChevronDown, ExternalLink, Play, Share2, UserPlus, X } from 'lucide-react'
import { youtubeClipEmbedUrl } from '../../lib/youtubeEmbed'
import { formatTimestamp } from '../../lib/timestamp'
import { formatRelativeDate } from '../../utils/relativeDate'
import { outcomeLabel, outcomeTone, type OutcomeTone } from '../../utils/decisionOutcome'
import { swipeAction, voteTally, type Reel, type Swipe } from '../../utils/reels'
import SaveDecisionButton from '../SaveDecisionButton'

const side = 'flex min-h-[44px] min-w-[44px] flex-col items-center justify-center gap-1 text-xs font-semibold text-white'
const pill = 'inline-flex min-h-[44px] min-w-0 items-center gap-1.5 rounded-full px-3 text-sm font-semibold'

/** The colours of the decision cards' outcome chip (components/place/StoryCard.css). */
const TONE: Record<OutcomeTone, string> = {
  approved: 'bg-[#bbf7d0] text-[#14532d]',
  held: 'bg-[#fde68a] text-[#451a03]',
  denied: 'bg-[#fecaca] text-[#7f1d1d]',
  neutral: 'bg-[#e7e5e4] text-[#1c1917]',
}

export default function ReelStage({ reel, playing, following, onPlay, onAction, onSaved }: {
  reel: Reel
  playing: boolean
  following: boolean
  onPlay: () => void
  /** `stay` keeps the reader on this clip: the Follow button follows and stays, a right swipe follows and moves on. */
  onAction: (action: Exclude<Swipe, null>, stay?: boolean) => void
  onSaved?: (saved: boolean) => void
}) {
  const from = useRef<{ x: number; y: number } | null>(null)
  const down = (e: PointerEvent) => {
    from.current = (e.target as HTMLElement).closest('a,button') ? null : { x: e.clientX, y: e.clientY }
  }
  const up = (e: PointerEvent) => {
    const start = from.current
    from.current = null
    if (!start) return
    const action = swipeAction(e.clientX - start.x, e.clientY - start.y)
    if (action) onAction(action)
  }
  const outcome = outcomeLabel(reel.outcome)
  const tally = voteTally(reel.voteYes, reel.voteNo)
  const summary = `AI summary: ${reel.headline}`
  // Following is for the clip's town; a clip whose record names none has no follow button.
  const town = reel.jurisdictionId ? reel.townName : null
  const share = () => {
    const url = new URL(reel.decisionUrl, window.location.origin).toString()
    // A closed share sheet or a refused clipboard shares nothing, and nothing is claimed.
    void (navigator.share ? navigator.share({ title: reel.headline, url }) : navigator.clipboard.writeText(url)).catch(() => {})
  }
  return (
    <article
      className="flex h-full select-none flex-col bg-stone-950 text-white"
      style={{ touchAction: 'none' }}
      onPointerDown={down}
      onPointerUp={up}
      aria-label={`Clip: ${summary}`}
      data-testid="reel"
    >
      <div className="min-h-0 flex-1" />
      {/* One row when it fits; a long outcome beside a long town name puts the buttons on a second line, so neither is cut. */}
      <div className="flex shrink-0 flex-wrap items-center gap-x-2 gap-y-1 px-4 pb-2" data-testid="reel-row">
        {outcome && (
          <div
            role="img"
            aria-label={`Outcome: ${outcome}${tally ? `, ${reel.voteYes} to ${reel.voteNo}` : ''}`}
            className="flex min-w-0 max-w-full items-center gap-2"
            data-testid="reel-outcome"
          >
            <span className={`line-clamp-1 min-w-0 rounded-full px-2 py-0.5 text-xs font-bold ${TONE[outcomeTone(reel.outcome)]}`}>{outcome}</span>
            {tally && <span className="shrink-0 text-sm font-bold">{tally}</span>}
          </div>
        )}
        <div className="ml-auto flex min-w-0 max-w-full items-center gap-2">
          <SaveDecisionButton entry={{ id: reel.id, headline: reel.headline, place: reel.place, date: reel.date }} dark onChange={onSaved} />
          {town &&
            (following ? (
              <span className={`${pill} border border-white/40 text-stone-200`} data-testid="reel-following">
                <Check size={16} aria-hidden="true" className="shrink-0" />
                <span className="line-clamp-1">Following {town}</span>
              </span>
            ) : (
              <button type="button" onClick={() => onAction('follow', true)} aria-label={`Follow ${town}`} className={`${pill} bg-[#0f766e] text-white`}>
                <UserPlus size={16} aria-hidden="true" className="shrink-0" />
                <span className="line-clamp-1">Follow {town}</span>
              </button>
            ))}
        </div>
      </div>
      <div className="relative aspect-video w-full shrink-0 bg-black">
        {playing ? (
          <iframe
            key={reel.id}
            title={`Video clip: ${summary}`}
            src={youtubeClipEmbedUrl(reel.videoId, reel.start, reel.end)}
            className="h-full w-full border-0"
            allow="autoplay; encrypted-media; picture-in-picture"
            allowFullScreen
          />
        ) : (
          <button type="button" onClick={onPlay} className="relative h-full w-full" aria-label={`Play clip from ${formatTimestamp(reel.start)}`}>
            <img src={`https://i.ytimg.com/vi/${encodeURIComponent(reel.videoId)}/hqdefault.jpg`} alt="" className="h-full w-full object-cover" />
            <span className="absolute inset-0 grid place-items-center">
              <span className="grid h-16 w-16 place-items-center rounded-full bg-black/70"><Play size={28} aria-hidden="true" /></span>
            </span>
          </button>
        )}
      </div>
      <div className="min-h-0 flex-1" />
      <div className="flex shrink-0 items-end gap-3 px-4 pt-3">
        <div className="min-w-0 flex-1 overflow-hidden">
          <p className="font-semibold">{[reel.place, reel.date ? formatRelativeDate(reel.date) : ''].filter(Boolean).join(' · ')}</p>
          {reel.bodyName && <p className="line-clamp-1 text-sm text-stone-300">{reel.bodyName}</p>}
          <Link to={reel.decisionUrl} className="line-clamp-2 text-sm underline-offset-2 hover:underline">{summary}</Link>
          <p className="mt-1 text-xs text-stone-400">{reel.end - reel.start} seconds, from {formatTimestamp(reel.start)}</p>
        </div>
        <div className="flex shrink-0 flex-col gap-3">
          <Link to={reel.meetingUrl} className={side}><ExternalLink size={22} aria-hidden="true" />Full meeting</Link>
          <button type="button" className={side} onClick={share}><Share2 size={22} aria-hidden="true" />Share</button>
        </div>
      </div>
      <div className="flex shrink-0 items-center justify-center gap-10 pt-3">
        <button type="button" onClick={() => onAction('skip')} aria-label="Skip: not interested" className="grid h-14 w-14 place-items-center rounded-full border-2 border-white">
          <X size={26} aria-hidden="true" />
        </button>
        <button type="button" onClick={() => onAction('next')} aria-label="Next clip" className="grid h-14 w-14 place-items-center rounded-full border-2 border-white">
          <ChevronDown size={26} aria-hidden="true" />
        </button>
      </div>
      <p className="shrink-0 px-4 py-2 text-center text-xs text-stone-400">
        {town ? `Swipe left to skip · right to follow ${town} (turns on its weekly email) · up for next` : 'Swipe left to skip · up for next'}
      </p>
    </article>
  )
}
