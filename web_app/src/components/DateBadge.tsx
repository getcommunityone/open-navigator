// One date badge for the meeting lists (#5402): month, a large day number and the weekday, so the month is never in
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
      className={`flex w-14 shrink-0 flex-col items-center self-start rounded-lg py-1.5 leading-none tabular-nums ${
        muted ? 'bg-stone-200 text-stone-700' : 'bg-gray-900 text-white'
      } ${className}`}
    >
      <span className="sr-only">{parts.full}</span>
      <span aria-hidden="true" className="text-[11px] font-bold uppercase tracking-wider">{parts.month}</span>
      <span aria-hidden="true" className="my-0.5 text-2xl font-bold">{parts.day}</span>
      <span aria-hidden="true" className="text-[11px] font-semibold uppercase tracking-wider">{parts.weekday}</span>
    </time>
  )
}
