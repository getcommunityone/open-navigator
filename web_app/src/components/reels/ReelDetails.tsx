// "Details" on a reel (#5520): the rest of the record in a sheet over the card, so the reader keeps their place in Reels.
import { useId, useState } from 'react'
import { Link } from 'react-router-dom'
import { Check, ChevronRight, EyeOff, Share2, UserPlus, X } from 'lucide-react'
import { formatTimestamp } from '../../lib/timestamp'
import { outcomeLabel } from '../../utils/decisionOutcome'
import { CLIP_DATE, topicSaid, voteTally, type Reel } from '../../utils/reels'
import { formatDateOnly } from '../../lib/dates'
import { townPath } from '../../utils/townPaths'
import NeutralLineNote from '../NeutralLineNote'
import SaveDecisionButton from '../SaveDecisionButton'
import FromThisMeeting from './FromThisMeeting'
import SaidInClip from './SaidInClip'
import { useSheet } from './useSheet'

const row = 'flex min-h-[44px] items-center justify-between gap-3 border-t border-stone-200 py-2 text-[15px] font-semibold text-teal-900 hover:underline'
const action = 'inline-flex min-h-[44px] flex-1 items-center justify-center gap-2 rounded-lg border border-stone-300 bg-white px-3 text-sm font-semibold text-stone-900 hover:bg-stone-50'

export default function ReelDetails({ reel, following = false, onFollow, onSaved, onClose, onSkip, onMoment }: {
  reel: Reel
  following?: boolean
  /** Follows the clip's town and stays on the clip. None for a clip whose record names no town. */
  onFollow?: () => void
  onSaved?: (saved: boolean) => void
  onClose: () => void
  onSkip: () => void
  /** Plays another moment of the same meeting (#5590). */
  onMoment?: (reel: Reel) => void
}) {
  const titleId = useId()
  const [copied, setCopied] = useState(false)
  const { panel } = useSheet(onClose)
  const share = () => {
    const url = new URL(reel.decisionUrl ?? reel.meetingUrl, window.location.origin).toString()
    // A closed share sheet or a refused clipboard shares nothing, and nothing is claimed.
    if (navigator.share) void navigator.share({ title: reel.headline, url }).catch(() => {})
    else void navigator.clipboard?.writeText(url).then(() => setCopied(true), () => {})
  }
  const outcome = outcomeLabel(reel.outcome)
  const tally = voteTally(reel.voteYes, reel.voteNo)
  const said = reel.kind === 'topic' ? topicSaid(reel) : null
  return (
    <div className="fixed inset-0 z-[70] flex items-end justify-center bg-black/60 p-3 sm:items-center" onClick={onClose}>
      <div
        ref={panel}
        role="dialog"
        aria-modal="true"
        tabIndex={-1}
        aria-labelledby={titleId}
        data-testid="reel-details"
        onClick={(e) => e.stopPropagation()}
        className="max-h-[calc(100dvh-24px)] w-full max-w-md overflow-y-auto overscroll-contain rounded-2xl bg-white p-5 text-stone-900 shadow-2xl focus:outline-none"
      >
        <div className="flex items-start justify-between gap-3">
          <p className="pt-2.5 text-sm font-semibold text-teal-800">{[reel.place, formatDateOnly(reel.date, CLIP_DATE)].filter(Boolean).join(' · ')}</p>
          <button type="button" onClick={onClose} aria-label="Close details" className="grid h-11 w-11 shrink-0 place-items-center rounded-full bg-stone-100 hover:bg-stone-200">
            <X size={20} aria-hidden="true" />
          </button>
        </div>
        <h2 id={titleId} className="mt-1 font-display text-2xl font-bold leading-tight">{reel.headline}</h2>
        <p className="mt-1 text-sm text-stone-600">
          {reel.kind === 'topic'
            ? 'This is the minute of the recording where the topic comes up most, found by matching words in the captions.'
            : reel.kind === 'viral'
              ? 'Full segment from the official public meeting recording.'
              : reel.kind === 'side'
                ? 'One side’s full statement from the official recording of the meeting. Next plays the other side.'
                : 'Summary of what the meeting decided. Check it against the recording.'}
        </p>
        <div className="mt-3 flex flex-wrap items-center gap-2" data-testid="reel-keep">
          {/* Topic and viral clips have no decision page: they are saved as the meeting's page, at that second. */}
          <SaveDecisionButton entry={{ id: reel.kind === 'decision' ? reel.id : reel.meetingUrl.slice(1), headline: reel.headline, place: reel.place, date: reel.date }} onChange={onSaved} />
          {onFollow &&
            (following ? (
              <span className="inline-flex min-h-[44px] items-center gap-1.5 px-2 text-sm font-semibold text-teal-900" data-testid="reel-following">
                <Check size={16} aria-hidden="true" />Following {reel.townName}
              </span>
            ) : (
              <button type="button" onClick={onFollow} aria-label={`Follow ${reel.townName}`} className="inline-flex min-h-[44px] items-center gap-1.5 rounded-full bg-[#0f766e] px-4 text-sm font-semibold text-white hover:bg-[#115e59]">
                <UserPlus size={16} aria-hidden="true" />Follow {reel.townName}
              </button>
            ))}
        </div>
        {onFollow && !following && <p className="mt-1 text-sm text-stone-600">Following {reel.townName} turns on its weekly email</p>}
        {reel.summary && <p className="mt-2 text-[17px] leading-snug" data-testid="reel-summary">{reel.summary}</p>}
        {(reel.bodyName || outcome || said) && (
          <p className="mt-3 text-[15px]">
            {[reel.bodyName, outcome && [outcome, tally].filter(Boolean).join(' '), reel.decidedDate && `Decided ${formatDateOnly(reel.decidedDate, CLIP_DATE)}`, said].filter(Boolean).join(' · ')}
          </p>
        )}
        <p className="mt-1 text-sm text-stone-600">This clip is {reel.end - reel.start < 90 ? `${reel.end - reel.start} seconds` : `about ${Math.round((reel.end - reel.start) / 60)} minutes`}, from {formatTimestamp(reel.start)} in the recording.</p>
        {reel.kind === 'viral' && reel.viralViewCount != null && (
          <p className="mt-1 text-sm text-stone-600" data-testid="reel-viral-views">
            Reported views on shared post: {reel.viralViewCount.toLocaleString('en-US')}
            {reel.viralCheckedDate ? ` (checked ${formatDateOnly(reel.viralCheckedDate, CLIP_DATE)})` : ''}.
          </p>
        )}
        <SaidInClip reel={reel} />
        <nav aria-label="More about this clip" className="mt-4 border-b border-stone-200">
          <Link to={reel.meetingUrl} className={row}>Full meeting, from this moment <ChevronRight size={18} aria-hidden="true" /></Link>
          {reel.kind === 'viral' && reel.viralSourceUrl && (
            <a href={reel.viralSourceUrl} target="_blank" rel="noopener noreferrer" className={row}>
              View the viral post <ChevronRight size={18} aria-hidden="true" />
            </a>
          )}
          {reel.decisionUrl && <Link to={reel.decisionUrl} className={row}>The decision and its sources <ChevronRight size={18} aria-hidden="true" /></Link>}
          {reel.jurisdictionId && reel.townName && (
            <Link to={townPath(reel.jurisdictionId)} className={row}>More from {reel.townName} <ChevronRight size={18} aria-hidden="true" /></Link>
          )}
        </nav>
        <div className="mt-4 flex gap-2">
          <button type="button" className={action} onClick={share}><Share2 size={18} aria-hidden="true" />Share</button>
          <button type="button" className={action} onClick={onSkip}><EyeOff size={18} aria-hidden="true" />Not for me</button>
        </div>
        <p role="status" className="text-center text-sm font-semibold text-teal-800">{copied && <span className="mt-2 block">Link copied</span>}</p>
        {onMoment && reel.meetingId !== null && <FromThisMeeting reel={reel} onPlay={onMoment} />}
        <NeutralLineNote className="mt-4 text-xs leading-snug text-stone-600" />
      </div>
    </div>
  )
}
