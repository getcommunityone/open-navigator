// Upcoming events as their hosts print them (#4223), as calendar rows (#4387): the Events tab, the town front page and /events.
import { useState } from 'react'
import { Landmark, Music, Sparkles, Ticket, Trophy, Users, type LucideIcon } from 'lucide-react'
import type { LocalEvent } from '../../api/localEvents'
import { CATEGORY_LABEL, CATEGORY_PILL, EVENT_CATEGORIES, eventCategory, type EventCategory } from '../../utils/eventCalendar'
import { clockLabel, isWebUrl, readOn } from '../../utils/localEvents'
import EventCalendarMenu from './EventCalendarMenu'
import './LocalEventList.css'

const ICON: Record<EventCategory, LucideIcon> = {
  concert: Music,
  civic: Landmark,
  community: Users,
  festival: Sparkles,
  sports: Trophy,
  event: Ticket,
}

const dateOf = (iso: string) => new Date(`${iso.slice(0, 10)}T12:00:00`)

/** "Sun, Jan 3" for the last day of a run (#4397). */
function throughLabel(iso: string): string {
  const d = dateOf(iso)
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric' })
}

/** The date block: "Apr", "01", "Thu", read as "Thursday, April 1, 2027". */
function DateBlock({ iso }: { iso: string }) {
  const d = dateOf(iso)
  if (Number.isNaN(d.getTime())) return <span className="event-row__date">{iso}</span>
  return (
    <time className="event-row__date" dateTime={iso.slice(0, 10)}>
      <span className="sr-only">{d.toLocaleDateString('en-US', { weekday: 'long', month: 'long', day: 'numeric', year: 'numeric' })}</span>
      <span aria-hidden="true" className="event-row__month">
        {d.toLocaleDateString('en-US', { month: 'short' })}
      </span>
      <span aria-hidden="true" className="event-row__day">
        {String(d.getDate()).padStart(2, '0')}
      </span>
      <span aria-hidden="true" className="event-row__weekday">
        {d.toLocaleDateString('en-US', { weekday: 'short' })}
      </span>
    </time>
  )
}

export default function LocalEventList({
  events,
  showPlace = false,
  heading: Heading = 'h2',
  filters = false,
}: {
  events: LocalEvent[]
  /** Name each event's town: for a list that covers more than one. */
  showPlace?: boolean
  heading?: 'h2' | 'h3'
  /** Pills above the list, one per kind of event present, that narrow it in the page. */
  filters?: boolean
}) {
  const [only, setOnly] = useState<EventCategory | null>(null)
  const rows = events.map((e) => ({ e, kind: eventCategory(e) }))
  const present = EVENT_CATEGORIES.filter((k) => rows.some((r) => r.kind === k))
  const shown = only && present.includes(only) ? rows.filter((r) => r.kind === only) : rows

  return (
    <div className="event-list">
      {filters && present.length > 1 && (
        <div className="event-list__filters" role="group" aria-label="Show events of one kind">
          {[null, ...present].map((k) => (
            <button
              key={k ?? 'all'}
              type="button"
              className="event-list__pill"
              aria-pressed={(only ?? null) === k}
              onClick={() => setOnly(k)}
            >
              {k ? CATEGORY_PILL[k] : 'All events'}
            </button>
          ))}
          <span className="event-list__count" aria-live="polite">
            Showing {shown.length} {shown.length === 1 ? 'event' : 'events'}
          </span>
        </div>
      )}
      <ul className="event-list__rows" data-testid="local-events">
        {shown.map(({ e, kind }) => {
          const Icon = ICON[kind]
          const where = [e.location ?? e.host_name, showPlace ? [e.place_name, e.state_code].filter(Boolean).join(', ') : null]
          const host = e.location && !e.location.startsWith(e.host_name) ? e.host_name : null
          return (
            <li key={e.local_event_id} className="event-row" data-category={kind}>
              <DateBlock iso={e.event_date} />
              <div className="event-row__body">
                <p className="event-row__meta">
                  <span className={`event-row__badge event-row__badge--${kind}`}>
                    <Icon aria-hidden="true" size={12} strokeWidth={2.25} />
                    {CATEGORY_LABEL[kind]}
                  </span>
                  {e.start_time && <span className="event-row__time">{clockLabel(e.start_time)}</span>}
                  {e.event_end_date && e.event_end_date > e.event_date && (
                    <span className="event-row__time">Through {throughLabel(e.event_end_date)}</span>
                  )}
                  {(e.more_dates ?? 0) > 0 && (
                    <span className="event-row__time">
                      and {e.more_dates} more {e.more_dates === 1 ? 'date' : 'dates'}
                    </span>
                  )}
                </p>
                <Heading className="event-row__title">
                  {isWebUrl(e.source_url) ? (
                    <a href={e.source_url} target="_blank" rel="noopener noreferrer">
                      {e.title}
                    </a>
                  ) : (
                    e.title
                  )}
                </Heading>
                <p className="event-row__where">{where.filter(Boolean).join(' · ')}</p>
                {host && <p className="event-row__host">Hosted by {host}</p>}
              </div>
              <div className="event-row__actions">
                {isWebUrl(e.ticket_url) && (
                  <a href={e.ticket_url} target="_blank" rel="noopener noreferrer" className="event-row__button event-row__button--primary">
                    Tickets ↗<span className="sr-only"> for {e.title} (opens the seller’s site)</span>
                  </a>
                )}
                <EventCalendarMenu event={e} />
              </div>
            </li>
          )
        })}
      </ul>
    </div>
  )
}

/** Where the list comes from and how old it is; the year note shows only when an event's year was worked out. */
export function LocalEventSource({ events }: { events: LocalEvent[] }) {
  const read = readOn(events)
  if (!read) return null
  return (
    <p className="mt-4 text-sm text-gray-600" data-testid="local-events-source">
      {events.every((e) => e.host_kind === 'ticketmaster') ? 'From Ticketmaster' : 'From the hosts’ own calendars'}, {read}.
      Check with the host before you go. A listing is not an endorsement. The kind of
      event is our best guess from its title.
      {events.some((e) => e.date_inferred) && ' Some calendars print no year, so we worked it out from the date.'}
      {/* #4556: Ticketmaster listings are credited, and only ever at public venues. */}
      {events.some((e) => e.host_kind === 'ticketmaster') &&
        !events.every((e) => e.host_kind === 'ticketmaster') &&
        ' Some shows at public venues are listed from Ticketmaster.'}
    </p>
  )
}
