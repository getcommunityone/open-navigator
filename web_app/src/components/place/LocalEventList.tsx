// Upcoming events as their hosts print them (#4223): the Events tab, the town front page and /events.
import type { LocalEvent } from '../../api/localEvents'
import { clockLabel, eventDay, isWebUrl, readOn } from '../../utils/localEvents'

export default function LocalEventList({ events, showPlace = false, heading: Heading = 'h2' }: {
  events: LocalEvent[]
  /** Name each event's town: for a list that covers more than one. */
  showPlace?: boolean
  heading?: 'h2' | 'h3'
}) {
  return (
    <ul className="divide-y divide-gray-200" data-testid="local-events">
      {events.map((e) => {
        const where = [e.location ?? e.host_name, showPlace ? [e.place_name, e.state_code].filter(Boolean).join(', ') : null]
        const host = e.location && !e.location.startsWith(e.host_name) ? e.host_name : null
        return (
          <li key={e.local_event_id} className="py-4">
            <p className="text-sm font-semibold text-teal-800">
              <time dateTime={e.event_date}>{eventDay(e.event_date)}</time>
              {e.start_time && ` · ${clockLabel(e.start_time)}`}
            </p>
            <Heading className="mt-0.5 text-lg font-bold leading-snug text-gray-900">
              {isWebUrl(e.source_url) ? (
                <a href={e.source_url} target="_blank" rel="noopener noreferrer" className="hover:underline">
                  {e.title}
                </a>
              ) : (
                e.title
              )}
            </Heading>
            <p className="mt-1 text-gray-700">{where.filter(Boolean).join(' · ')}</p>
            {host && <p className="text-sm text-gray-600">Hosted by {host}</p>}
            {isWebUrl(e.ticket_url) && (
              <a href={e.ticket_url} target="_blank" rel="noopener noreferrer" className="mt-1 inline-block py-1 font-semibold text-teal-800 underline">
                Tickets
              </a>
            )}
          </li>
        )
      })}
    </ul>
  )
}

/** Where the list comes from and how old it is; the year note shows only when an event's year was worked out. */
export function LocalEventSource({ events }: { events: LocalEvent[] }) {
  const read = readOn(events)
  if (!read) return null
  return (
    <p className="mt-4 text-sm text-gray-600" data-testid="local-events-source">
      From the hosts’ own calendars, {read}. Check with the host before you go. A listing is not an endorsement.
      {events.some((e) => e.date_inferred) && ' Some calendars print no year, so we worked it out from the date.'}
    </p>
  )
}
