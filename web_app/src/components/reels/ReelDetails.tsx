// "Details" on a reel (#5520): the rest of the record in a sheet over the card, so the reader keeps their place in Reels.
import { useEffect, useId, useRef, useState, type KeyboardEvent } from 'react'
import { Link } from 'react-router-dom'
import { ChevronRight, EyeOff, Share2, X } from 'lucide-react'
import { formatTimestamp } from '../../lib/timestamp'
import { outcomeLabel } from '../../utils/decisionOutcome'
import { CLIP_DATE, voteTally, type Reel } from '../../utils/reels'
import { formatDateOnly } from '../../lib/dates'
import { townPath } from '../../utils/townPaths'
import NeutralLineNote from '../NeutralLineNote'

const row = 'flex min-h-[44px] items-center justify-between gap-3 border-t border-stone-200 py-2 text-[15px] font-semibold text-teal-900 hover:underline'
const action = 'inline-flex min-h-[44px] flex-1 items-center justify-center gap-2 rounded-lg border border-stone-300 bg-white px-3 text-sm font-semibold text-stone-900 hover:bg-stone-50'

export default function ReelDetails({ reel, onClose, onSkip }: { reel: Reel; onClose: () => void; onSkip: () => void }) {
  const titleId = useId()
  const [copied, setCopied] = useState(false)
  const panel = useRef<HTMLDivElement>(null)
  // The keyboard starts on Close and goes back to the Details button when the sheet shuts.
  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null
    panel.current?.querySelector<HTMLElement>('button')?.focus()
    return () => opener?.focus()
  }, [])
  const keys = (e: KeyboardEvent) => {
    // The page moves between clips on the arrow keys; in the sheet they scroll it.
    e.stopPropagation()
    if (e.key === 'Escape') return onClose()
    if (e.key !== 'Tab' || !panel.current) return
    const stops = Array.from(panel.current.querySelectorAll<HTMLElement>('a[href], button'))
    const first = stops[0]
    const last = stops[stops.length - 1]
    if (e.shiftKey && (document.activeElement === first || document.activeElement === panel.current)) {
      e.preventDefault()
      last?.focus()
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault()
      first?.focus()
    }
  }
  const share = () => {
    const url = new URL(reel.decisionUrl, window.location.origin).toString()
    // A closed share sheet or a refused clipboard shares nothing, and nothing is claimed.
    if (navigator.share) void navigator.share({ title: reel.headline, url }).catch(() => {})
    else void navigator.clipboard?.writeText(url).then(() => setCopied(true), () => {})
  }
  const outcome = outcomeLabel(reel.outcome)
  const tally = voteTally(reel.voteYes, reel.voteNo)
  return (
    <div className="fixed inset-0 z-[70] flex items-end justify-center bg-black/60 p-3 sm:items-center" onClick={onClose} onKeyDown={keys}>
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
        <p className="mt-1 text-sm text-stone-600">AI summary of what the meeting decided. Check it against the recording.</p>
        {(reel.bodyName || outcome) && (
          <p className="mt-3 text-[15px]">
            {[reel.bodyName, outcome && [outcome, tally].filter(Boolean).join(' ')].filter(Boolean).join(' · ')}
          </p>
        )}
        <p className="mt-1 text-sm text-stone-600">This clip is {reel.end - reel.start} seconds, from {formatTimestamp(reel.start)} in the recording.</p>
        <nav aria-label="More about this clip" className="mt-4 border-b border-stone-200">
          <Link to={reel.meetingUrl} className={row}>Full meeting, from this moment <ChevronRight size={18} aria-hidden="true" /></Link>
          <Link to={reel.decisionUrl} className={row}>The decision and its sources <ChevronRight size={18} aria-hidden="true" /></Link>
          {reel.jurisdictionId && reel.townName && (
            <Link to={townPath(reel.jurisdictionId)} className={row}>More from {reel.townName} <ChevronRight size={18} aria-hidden="true" /></Link>
          )}
        </nav>
        <div className="mt-4 flex gap-2">
          <button type="button" className={action} onClick={share}><Share2 size={18} aria-hidden="true" />Share</button>
          <button type="button" className={action} onClick={onSkip}><EyeOff size={18} aria-hidden="true" />Not for me</button>
        </div>
        <p role="status" className="text-center text-sm font-semibold text-teal-800">{copied && <span className="mt-2 block">Link copied</span>}</p>
        <NeutralLineNote className="mt-4 text-xs leading-snug text-stone-600" />
      </div>
    </div>
  )
}
