import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { highlightSnippet } from '../../lib/highlight'
import { clockLabel, isWebUrl } from '../../utils/localEvents'
import { townPath } from '../../utils/townPaths'

/** A public help or event result from `/api/search` (`api/routes/search_help_events.py`, #5252). */
export interface Listing {
  title: string
  subtitle: string
  description: string
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  metadata: Record<string, any>
}

const link = 'inline-flex min-h-[44px] items-center font-semibold text-teal-800 underline underline-offset-4'

function dayLabel(iso: string): string {
  const d = new Date(`${iso.slice(0, 10)}T12:00:00`)
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric', year: 'numeric' })
}

function Outside({ href, children }: { href?: string | null; children: ReactNode }) {
  if (!href || !isWebUrl(href)) return null
  return (
    <a href={href} target="_blank" rel="noopener noreferrer" className={link}>
      {children}
    </a>
  )
}

function Card({ item, children, links }: { item: Listing; children: ReactNode; links: ReactNode }) {
  // The matched words, marked, so the reader sees why it is here. With nothing searched for there is nothing to mark.
  const matched = item.description.includes('<mark>')
  return (
    <li className="rounded-lg border border-gray-200 bg-white p-4">
      {/* Plain words, not a link: we hold no page for one listing, and a title never opens an outside site (#4912). */}
      <h3 className="text-base font-semibold text-gray-900">{item.title}</h3>
      <p className="text-sm text-gray-600">{item.subtitle}</p>
      {matched && <p className="mt-1 text-sm text-gray-700">{highlightSnippet(item.description)}</p>}
      <div className="mt-2 text-sm text-gray-900">{children}</div>
      <div className="mt-1 flex flex-wrap gap-x-5 text-sm">{links}</div>
    </li>
  )
}

function HelpCard({ item }: { item: Listing }) {
  const m = item.metadata
  return (
    <Card
      item={item}
      links={
        <>
          {m.phone && (
            <a href={`tel:${String(m.phone).replace(/[^\d+]/g, '')}`} className={link}>
              Call {m.phone}
            </a>
          )}
          <Outside href={m.website_url}>Visit the website</Outside>
          {m.jurisdiction_id && (
            <Link to={townPath(m.jurisdiction_id, 'community')} className={link}>
              More help nearby
            </Link>
          )}
          <Outside href={m.source_url}>View the source</Outside>
        </>
      }
    >
      {m.location_withheld ? <p>This place keeps its location private.{m.phone ? ' Call for help.' : ''}</p> : m.address && <p>{m.address}</p>}
      {m.attribution && <p className="text-xs text-gray-600">{m.attribution}</p>}
    </Card>
  )
}

function EventCard({ item }: { item: Listing }) {
  const m = item.metadata
  const time = m.start_time ? clockLabel(m.start_time) : null
  return (
    <Card
      item={item}
      links={
        <>
          <Outside href={m.source_url}>View the event listing</Outside>
          {m.ticket_url !== m.source_url && <Outside href={m.ticket_url}>View tickets</Outside>}
          {m.jurisdiction_id && (
            <Link to={townPath(m.jurisdiction_id, 'events')} className={link}>
              {m.jurisdiction ? `More events in ${m.jurisdiction}` : 'More events nearby'}
            </Link>
          )}
        </>
      }
    >
      <p>
        <time dateTime={m.date}>{dayLabel(m.date)}</time>
        {m.end_date && m.end_date !== m.date && <> to {dayLabel(m.end_date)}</>}
        {time && <>, {time}</>}
      </p>
      {m.location && <p>{m.location}</p>}
    </Card>
  )
}

/** Search's Public help and Events tabs (#5252). A listing is not an endorsement, and the line above says where it comes from. */
export default function ListingResults({ kind, results }: { kind: 'public_help' | 'events'; results: Listing[] }) {
  const One = kind === 'events' ? EventCard : HelpCard
  return (
    <div className="mb-8">
      <p className="mb-4 text-sm text-gray-600">
        {kind === 'events' ? (
          'Upcoming events from public venues, cities and nonprofits. Check the listing before you go.'
        ) : (
          <>
            Shelters, food, health care and benefit offices from public directories. Call before you go. For help now, call{' '}
            <a href="tel:211" className="font-semibold text-teal-800 underline underline-offset-4">211</a>.
          </>
        )}
      </p>
      <ul className="grid list-none grid-cols-1 gap-4 p-0 sm:grid-cols-2">
        {results.map((r) => (
          <One key={r.metadata.resource_id ?? r.metadata.local_event_id} item={r} />
        ))}
      </ul>
    </div>
  )
}
