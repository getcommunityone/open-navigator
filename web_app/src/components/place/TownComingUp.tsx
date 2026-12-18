// "Coming up in <town>" on the town's Meetings tab (#4400): its next public meetings, soonest first, each with Add to
// calendar. Only meetings a source has posted are listed; a town with none says so, and nothing is made up.
import { useQuery } from '@tanstack/react-query'
import { asUpcomingItem, fetchTownUpcomingMeetings, type UpcomingMeeting } from '../../api/townUpcomingMeetings'
import type { PlaceIdentity } from '../../api/places'
import { TIME_NOT_POSTED } from '../../utils/townFront'
import MeetingActions from '../actions/MeetingActions'

export const NONE_ON_RECORD = (name: string) => `No upcoming meetings on our records for ${name}.`
export const COULD_NOT_LOAD = 'We couldn’t load the upcoming meetings. Please try again later.'

/** "Wed, Dec 24", read as a calendar date (no time zone shift). */
// eslint-disable-next-line react-refresh/only-export-components
export function meetingDay(iso: string): string {
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number)
  if (!y || !m || !d) return iso
  return new Date(Date.UTC(y, m - 1, d)).toLocaleDateString('en-US', { weekday: 'short', month: 'short', day: 'numeric', timeZone: 'UTC' })
}

/** The body's name, unless the title already says it. */
// eslint-disable-next-line react-refresh/only-export-components
export function bodyLine(m: Pick<UpcomingMeeting, 'body_name' | 'title'>): string | null {
  const body = (m.body_name ?? '').trim()
  if (!body || body.toLowerCase() === 'general') return null
  return m.title.toLowerCase().includes(body.toLowerCase()) ? null : body
}

export function TownComingUpList({ items, total, place }: { items: UpcomingMeeting[]; total: number; place: Pick<PlaceIdentity, 'name' | 'state' | 'state_code'> }) {
  if (items.length === 0) return <p className="mt-2 text-gray-700">{NONE_ON_RECORD(place.name)}</p>
  return (
    <>
      <ul className="mt-2 divide-y divide-gray-200">
        {items.map((m) => {
          const body = bodyLine(m)
          return (
            <li key={m.upcoming_meeting_id} className="py-4" data-testid="town-coming-up-item">
              <p className="text-sm font-semibold text-gray-700">
                {[meetingDay(m.date), m.time ?? (m.tentative ? null : TIME_NOT_POSTED), m.tentative ? 'date expected, not yet posted' : null].filter(Boolean).join(' · ')}
              </p>
              <h3 className="mt-0.5 text-base font-semibold text-gray-900">
                {m.canceled && <span className="mr-2 rounded bg-gray-200 px-1.5 py-0.5 text-xs font-bold text-gray-800">Canceled</span>}
                {m.title}
              </h3>
              {(body || m.location) && <p className="text-sm text-gray-700">{[body, m.location].filter(Boolean).join(' · ')}</p>}
              {(m.agenda_url || m.source_url) && (
                <a href={m.agenda_url || m.source_url || undefined} target="_blank" rel="noopener noreferrer" className="mt-1 inline-flex min-h-[44px] items-center text-sm font-semibold text-teal-800 underline">
                  {m.agenda_url ? 'Agenda' : 'Meeting notice'}<span className="sr-only"> (opens in a new tab)</span>
                </a>
              )}
              {!m.canceled && m.source_url && place.state_code && (
                <div className="mt-1">
                  <MeetingActions item={asUpcomingItem(m, place)} topic="" subject="" />
                </div>
              )}
            </li>
          )
        })}
      </ul>
      {total > items.length && (
        <p className="mt-2 text-sm text-gray-600">
          The next {items.length} of {total.toLocaleString('en-US')} meetings on our records.
        </p>
      )}
    </>
  )
}

export default function TownComingUp({ place }: { place: PlaceIdentity }) {
  const q = useQuery({
    queryKey: ['town-upcoming-meetings', place.jurisdiction_id],
    queryFn: () => fetchTownUpcomingMeetings(place.jurisdiction_id),
    staleTime: 10 * 60_000,
  })
  return (
    <section aria-labelledby="town-coming-up-heading" className="mt-6" data-testid="town-coming-up">
      <h2 id="town-coming-up-heading" className="text-xl font-bold text-gray-900">
        Coming up in {place.name}
      </h2>
      {q.isPending && (
        <p role="status" className="mt-2 text-gray-700">
          Loading the next meetings…
        </p>
      )}
      {q.isError && (
        <p role="alert" className="mt-2 text-gray-700">
          {COULD_NOT_LOAD}
        </p>
      )}
      {q.isSuccess && <TownComingUpList items={q.data.items ?? []} total={q.data.total ?? 0} place={place} />}
    </section>
  )
}
