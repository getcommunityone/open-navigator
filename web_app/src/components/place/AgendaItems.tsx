// What a meeting's agenda has on it, in the agenda's own words (#5814): up to three items, so a card says what the meeting was
// about and not only that a file exists.
import { badgeDateParts } from '../../utils/badgeDate'

export default function AgendaItems({ items, heading = 'On the agenda', quiet = false }: {
  items?: readonly string[] | null
  heading?: string
  /** For another meeting's items: lighter than this one's own. */
  quiet?: boolean
}) {
  if (!items || items.length === 0) return null
  return (
    <div className={`mt-1.5 text-sm leading-snug ${quiet ? 'text-gray-600' : 'text-gray-800'}`} data-testid="agenda-items">
      <p className={`m-0 text-xs text-gray-600 ${quiet ? '' : 'font-semibold'}`}>{heading}</p>
      <ul className="m-0 mt-0.5 list-disc space-y-0.5 pl-4">
        {items.map((item) => (
          <li key={item} className="line-clamp-2">{item}</li>
        ))}
      </ul>
    </div>
  )
}

/** How many items a meeting still to come shows. */
const COMING_ITEMS = 2

/** What a meeting still to come is about (#5889), the same on every list: its agenda's items; before one is posted, that it
 *  isn't, and the board's last meeting's items when we hold them. An agenda we could pick nothing from says nothing here: its
 *  link stands by itself. */
export function ComingAgenda({ meeting: m }: {
  meeting: {
    agenda_url?: string | null
    canceled?: boolean
    agenda_items?: readonly string[] | null
    last_meeting_date?: string | null
    last_meeting_items?: readonly string[] | null
  }
}) {
  if (m.canceled) return null
  if (m.agenda_url) return <AgendaItems items={m.agenda_items?.slice(0, COMING_ITEMS)} />
  const last = badgeDateParts(m.last_meeting_date)
  return (
    <>
      <p className="m-0 mt-1 text-sm text-gray-600">Agenda not posted yet</p>
      {last && <AgendaItems quiet heading={`At its last meeting, ${last.month} ${last.day}:`} items={m.last_meeting_items?.slice(0, COMING_ITEMS)} />}
    </>
  )
}
