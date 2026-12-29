// A town's next few days in one list (#5542, from the prototype of 2026-12-28): public meetings and events by date, each marked
// as one or the other. We hold no page for a coming meeting or an event, so its title is plain words and the source is a link
// of its own that says what it is (#4912).
import { useState } from 'react'
import { Link } from 'react-router-dom'
import type { PlaceIdentity } from '../../api/places'
import { badgeDateParts } from '../../utils/badgeDate'
import { nextUpFirst, type NextUpItem } from '../../utils/townFront'
import { townPath } from '../../utils/townPaths'
import DateBadge from '../DateBadge'

/** Rows before the reader asks for more, and the most the page lists; the tabs hold the rest. */
export const NEXT_UP_FIRST = 5
export const NEXT_UP_MOST = 15

const CHIP = { meeting: 'bg-[#0f766e] text-white', event: 'bg-amber-100 text-amber-950' }
const WORD = { meeting: 'Public meeting', event: 'Event' }

const all = 'inline-flex min-h-[44px] items-center font-semibold text-teal-800 hover:underline'

export default function NextUp({ items, place, today, meetings, events, eventsFailed = false }: {
  items: readonly NextUpItem[]
  place: Pick<PlaceIdentity, 'jurisdiction_id' | 'name'>
  today: string
  /** How many of each the town has coming up in all: the same counts its tabs show. Null: not known, so no number is said. */
  meetings: number | null
  events: number
  /** The events could not be loaded: said, never shown as none. */
  eventsFailed?: boolean
}) {
  const [more, setMore] = useState(false)
  if (items.length === 0 && events === 0 && !eventsFailed) return null
  const shown = nextUpFirst(items, more ? NEXT_UP_MOST : NEXT_UP_FIRST)
  return (
    <section aria-labelledby="coming-up" data-testid="coming-up">
      <h2 id="coming-up" className="m-0 border-b-2 border-gray-900 pb-2 font-display text-2xl font-bold text-gray-900">
        Coming up<span className="sr-only"> in {place.name}</span>
      </h2>
      {shown.length > 0 && (
        <ul className="m-0 list-none divide-y divide-gray-200 p-0">
          {shown.map((m, i) => {
            const sameDay = i > 0 && shown[i - 1]!.date === m.date
            return (
              <li key={`${m.kind}-${m.key}`} className="flex gap-3 py-3" data-testid="coming-up-row" data-kind={m.kind}>
                {/* One badge a day. The day is still read out for each row. */}
                <span className={sameDay ? 'w-14 shrink-0' : 'shrink-0'}>
                  {sameDay ? <time dateTime={m.date} className="sr-only">{badgeDateParts(m.date)?.full}</time> : <DateBadge date={m.date} muted={shown.every((x) => x.date !== m.date || x.canceled)} />}
                </span>
                <div className="min-w-0 flex-1">
                  <p className="m-0 flex flex-wrap items-center gap-x-2 gap-y-1 text-sm text-gray-600">
                    <span className={`rounded px-2 py-0.5 text-xs font-bold ${CHIP[m.kind]}`}>{WORD[m.kind]}</span>
                    {m.date === today && <span className="font-semibold text-gray-900">Today</span>}
                    {m.canceled && <span className="font-semibold text-red-800">Canceled</span>}
                  </p>
                  <h3 className="m-0 mt-1 text-base font-bold leading-snug text-gray-900">{m.title}</h3>
                  <p className="m-0 mt-0.5 flex flex-wrap items-center gap-x-3 text-sm text-gray-600">
                    {m.details.length > 0 && <span>{m.details.join(' · ')}</span>}
                    {m.href && (
                      <a href={m.href} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-[28px] items-center font-semibold text-teal-800 underline underline-offset-2">
                        {m.hrefLabel}<span className="sr-only">: {m.title}</span>
                      </a>
                    )}
                  </p>
                </div>
              </li>
            )
          })}
        </ul>
      )}
      {items.length > NEXT_UP_FIRST && (
        <button type="button" aria-expanded={more} onClick={() => setMore((v) => !v)} className={`${all} border-0 bg-transparent p-0`}>
          {more ? 'Show fewer' : `Show ${Math.min(items.length, NEXT_UP_MOST) - NEXT_UP_FIRST} more`}
        </button>
      )}
      {shown.some((m) => m.credit === 'ticketmaster') && (
        <p className="m-0 mt-1 text-sm text-gray-600" data-testid="town-events-ticketmaster">Some shows at public venues are listed from Ticketmaster.</p>
      )}
      {eventsFailed && <p role="alert" className="m-0 mt-2 text-sm text-gray-700">The events could not be loaded right now.</p>}
      <p className="m-0 flex flex-wrap gap-x-5 border-t border-gray-200 text-sm">
        <Link to={townPath(place.jurisdiction_id, 'meetings')} className={all}>{(meetings ?? 0) > 1 ? `All ${meetings!.toLocaleString('en-US')} upcoming meetings` : 'Public meetings'} →</Link>
        {events > 0 && <Link to={townPath(place.jurisdiction_id, 'events')} className={all}>{events > 1 ? `All ${events.toLocaleString('en-US')} upcoming events` : 'Events'} →</Link>}
      </p>
    </section>
  )
}
