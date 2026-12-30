// One date badge for the meeting lists (#5402): a light tile with the month on a teal strip (owner, 2026-12-29, #5628), a large day number and the weekday, so the month is never in
// doubt, with the full date and year for screen readers. A record's date is a calendar day, so it is read and written in
// UTC and can't move a day with the reader's time zone.
import { badgeDateParts } from '../utils/badgeDate'

interface Props {
  /** `YYYY-MM-DD` (a longer timestamp is read by its date part). No date, or not a real one, draws nothing. */
  date: string | null | undefined
  /** A canceled meeting's badge is greyed; the word "Canceled" stays beside it. */
  muted?: boolean
  className?: string
}

export default function DateBadge({ date, muted = false, className = '' }: Props) {
  const parts = badgeDateParts(date)
  if (!parts) return null
  return (
    <time
      dateTime={parts.iso}
      data-testid="date-badge"
      className={`flex w-14 shrink-0 flex-col items-center self-start overflow-hidden rounded-lg border bg-white pb-1.5 leading-none tabular-nums ${
        muted ? 'border-stone-300 text-stone-600' : 'border-teal-200 text-teal-950'
      } ${className}`}
    >
      <span className="sr-only">{parts.full}</span>
      <span aria-hidden="true" className={`w-full py-1 text-center text-[11px] font-bold tracking-wide ${muted ? 'bg-stone-200 text-stone-700' : 'bg-teal-700 text-white'}`}>
        {parts.month}
      </span>
      <span aria-hidden="true" className="mb-0.5 mt-1.5 text-2xl font-bold">{parts.day}</span>
      <span aria-hidden="true" className="text-[11px] font-semibold tracking-wide text-stone-600">{parts.weekday}</span>
    </time>
  )
}
