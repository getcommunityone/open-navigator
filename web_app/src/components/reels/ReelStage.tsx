// One reel as a full card (#5520): the recording's still fills it, with the place, the headline and the vote on top and
// Previous, Details and Next at the bottom. The video is YouTube's own player, loaded only when the reader presses Play,
// and nothing covers it. The outcome with its vote, Save and Follow are one row at the top of the card (#5475). Map,
// Officials, Topics and Timeline open the Topic map of the clip's meeting (#5525).
import { useRef, useState, type PointerEvent } from 'react'
import { Link } from 'react-router-dom'
import { ArrowLeft, ArrowRight, Check, Play, UserPlus } from 'lucide-react'
import { youtubeClipEmbedUrl } from '../../lib/youtubeEmbed'
import { formatDateOnly } from '../../lib/dates'
import { formatTimestamp } from '../../lib/timestamp'
import { outcomeLabel, outcomeTone, type OutcomeTone } from '../../utils/decisionOutcome'
import { CLIP_DATE, swipeAction, voteTally, type Reel, type Swipe } from '../../utils/reels'
import { MAP_TAB_LABEL, MAP_TABS, type MapTab } from '../../utils/reelMap'
import SaveDecisionButton from '../SaveDecisionButton'
import ReelDetails from './ReelDetails'
import ReelStill from './ReelStill'
import { TAB_ICON } from './map/tabIcons'

const pill = 'inline-flex min-h-[44px] min-w-0 items-center gap-1.5 rounded-full px-3 text-sm font-semibold'
const step = 'inline-flex min-h-[44px] items-center justify-center gap-1.5 rounded-full text-[15px] font-bold text-white'
const quiet = 'bg-[#292524] hover:bg-[#44403c] disabled:cursor-default disabled:text-stone-400 disabled:hover:bg-[#292524]'

/** The colours of the decision cards' outcome chip (components/place/StoryCard.css). */
const TONE: Record<OutcomeTone, string> = {
  approved: 'bg-[#bbf7d0] text-[#14532d]',
  held: 'bg-[#fde68a] text-[#451a03]',
  denied: 'bg-[#fecaca] text-[#7f1d1d]',
  neutral: 'bg-[#e7e5e4] text-[#1c1917]',
}

export default function ReelStage({ reel, playing, following, position = null, canPrevious = false, canNext = true, onPlay, onAction, onSaved, onMap }: {
  reel: Reel
  playing: boolean
  following: boolean
  /** "3 of 2,325", or null when the list has no total. */
  position?: string | null
  canPrevious?: boolean
  canNext?: boolean
  onPlay: () => void
  /** `stay` keeps the reader on this clip: the Follow button follows and stays, a right swipe follows and moves on. */
  onAction: (action: Exclude<Swipe, null>, stay?: boolean) => void
  onSaved?: (saved: boolean) => void
  onMap: (tab: MapTab) => void
}) {
  const [details, setDetails] = useState(false)
  const from = useRef<{ x: number; y: number; onPicture: boolean } | null>(null)
  const down = (e: PointerEvent) => {
    const at = e.target as HTMLElement
    const onPicture = !at.closest('[data-testid="reel-words"],[data-testid="reel-row"]')
    from.current = at.closest('a,button') ? null : { x: e.clientX, y: e.clientY, onPicture }
  }
  const up = (e: PointerEvent) => {
    const start = from.current
    from.current = null
    if (!start) return
    const [dx, dy] = [e.clientX - start.x, e.clientY - start.y]
    const action = swipeAction(dx, dy)
    if (action) onAction(action)
    // A tap on the picture plays it, as the button in its middle does.
    else if (!playing && start.onPicture && Math.hypot(dx, dy) < 10) onPlay()
  }
  const outcome = outcomeLabel(reel.outcome)
  const tally = voteTally(reel.voteYes, reel.voteNo)
  const summary = `AI summary: ${reel.headline}`
  // Following is for the clip's town; a clip whose record names none has no follow button.
  const town = reel.jurisdictionId ? reel.townName : null
  // On a short phone the buttons stay on the card and the words give way, sooner while the video takes its share of it.
  const shortHide = playing ? '[@media(max-height:720px)]:hidden' : '[@media(max-height:620px)]:hidden'
  return (
    <>
      <article
        className="relative flex h-full select-none flex-col overflow-hidden bg-stone-950 text-white md:rounded-2xl"
        style={{ touchAction: 'none' }}
        onPointerDown={down}
        onPointerUp={up}
        aria-label={`Clip: ${summary}`}
        data-testid="reel"
      >
        {!playing && <ReelStill videoId={reel.videoId} />}
        {/* One row when it fits; a long outcome beside a long town name puts the buttons on a second line, so neither is cut. */}
        <div className="relative flex shrink-0 flex-wrap items-center gap-x-2 gap-y-1 px-4 pb-2 pt-3" data-testid="reel-row">
          {outcome && (
            <div
              role="img"
              aria-label={`Outcome: ${outcome}${tally ? `, ${reel.voteYes} to ${reel.voteNo}` : ''}`}
              className="flex min-w-0 max-w-full items-center gap-2"
              data-testid="reel-outcome"
            >
              <span className={`line-clamp-1 min-w-0 rounded-full px-2.5 py-1 text-sm font-bold ${TONE[outcomeTone(reel.outcome)]}`}>{outcome}</span>
              {tally && <span className="shrink-0 text-base font-bold">{tally}</span>}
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
        {playing ? (
          <div className="relative my-auto aspect-video w-full shrink-0 bg-black">
            <iframe
              key={reel.id}
              title={`Video clip: ${summary}`}
              src={youtubeClipEmbedUrl(reel.videoId, reel.start, reel.end)}
              className="h-full w-full border-0"
              allow="autoplay; encrypted-media; picture-in-picture"
              allowFullScreen
            />
          </div>
        ) : (
          <div className="relative grid min-h-[72px] flex-1 place-items-center">
            <button
              type="button"
              onClick={onPlay}
              aria-label={`Play clip from ${formatTimestamp(reel.start)}`}
              className="grid h-16 w-16 place-items-center rounded-full border-2 border-white bg-[#0f766e] shadow-lg hover:bg-[#115e59]"
            >
              <Play size={28} fill="currentColor" aria-hidden="true" className="ml-1" />
            </button>
          </div>
        )}
        {/* Its own dark ground over the still, so the words read on a pale picture too. */}
        <div className={`relative shrink-0 ${playing ? 'pt-3' : 'bg-gradient-to-t from-black/90 via-black/75 via-75% to-transparent pt-12'}`} data-testid="reel-words">
          <div className="flex items-baseline justify-between gap-3 px-4 text-sm">
            <p className="min-w-0 font-semibold">{[reel.place, formatDateOnly(reel.date, CLIP_DATE)].filter(Boolean).join(' · ')}</p>
            {position && <p className="shrink-0 text-stone-200" data-testid="reel-position">{position}</p>}
          </div>
          <h2 className={`mt-1 px-4 font-display text-[26px] font-bold leading-[1.15] sm:text-[30px] ${playing ? 'line-clamp-2 [@media(max-height:720px)]:text-[20px] [@media(max-height:620px)]:line-clamp-1' : 'line-clamp-4 [@media(max-height:620px)]:line-clamp-2 [@media(max-height:620px)]:text-[20px]'}`}>
            <Link to={reel.decisionUrl} className="underline-offset-4 hover:underline">{reel.headline}</Link>
          </h2>
          <p className={`mx-4 mt-1.5 line-clamp-1 text-[15px] text-stone-200 ${shortHide}`}>{[reel.bodyName, 'AI summary'].filter(Boolean).join(' · ')}</p>
          <div role="group" aria-label="Topic map of this meeting" className="grid grid-cols-4 gap-1.5 px-4 pt-2.5" data-testid="reel-map-buttons">
            {MAP_TABS.map((t) => {
              const Icon = TAB_ICON[t]
              return (
                <button key={t} type="button" onClick={() => onMap(t)} aria-haspopup="dialog" className="flex min-h-[44px] flex-col items-center justify-center gap-0.5 rounded-lg border border-white/25 bg-black/50 text-[13px] font-semibold leading-none text-white hover:bg-[#292524]">
                  <Icon size={17} aria-hidden="true" />{MAP_TAB_LABEL[t]}
                </button>
              )
            })}
          </div>
          <div className="grid grid-cols-3 gap-2 px-4 pt-2 [@media(max-height:720px)]:pb-2">
            <button type="button" onClick={() => onAction('previous')} disabled={!canPrevious} aria-label="Prev: the clip before" className={`${step} ${quiet}`}>
              <ArrowLeft size={18} aria-hidden="true" />Prev
            </button>
            <button type="button" onClick={() => setDetails(true)} aria-haspopup="dialog" className={`${step} bg-[#0f766e] hover:bg-[#115e59]`}>Details</button>
            <button type="button" onClick={() => onAction('next')} disabled={!canNext} aria-label="Next clip" className={`${step} ${quiet}`}>
              Next<ArrowRight size={18} aria-hidden="true" />
            </button>
          </div>
          <p className={`px-4 py-2 text-center text-xs leading-snug text-stone-200 md:hidden ${shortHide}`}>
            {town ? `Swipe left to skip · right to follow ${town} (turns on its weekly email) · up for next` : 'Swipe left to skip · up for next'}
          </p>
          <p className="hidden px-4 py-2 text-center text-xs leading-snug text-stone-200 md:block">
            {town && <>Following {town} turns on its weekly email<br /></>}
            Up and down arrow keys change the clip · Space plays it · M opens the Topic map
          </p>
        </div>
      </article>
      {details && (
        <ReelDetails
          reel={reel}
          onClose={() => setDetails(false)}
          onSkip={() => {
            setDetails(false)
            onAction('skip')
          }}
        />
      )}
    </>
  )
}
