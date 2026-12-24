// "Coming up in <town>" on the town's Meetings tab (#4400): its next public meetings, soonest first, each with Add to
// calendar. Only meetings a source has posted are listed; a town with none says so, and nothing is made up.
import { useQuery } from '@tanstack/react-query'
import { asUpcomingItem, fetchTownUpcomingMeetings, type MeetingParticipation, type UpcomingMeeting } from '../../api/townUpcomingMeetings'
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

/** Calendar pill parts from YYYY-MM-DD (UTC, no time zone shift). */
function datePillParts(iso: string): { month: string; day: string; weekday: string } | null {
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number)
  if (!y || !m || !d) return null
  const dt = new Date(Date.UTC(y, m - 1, d))
  return {
    month: dt.toLocaleDateString('en-US', { month: 'short', timeZone: 'UTC' }).toUpperCase(),
    day: String(d),
    weekday: dt.toLocaleDateString('en-US', { weekday: 'short', timeZone: 'UTC' }),
  }
}

export function TownComingUpList({ items, total, place }: { items: UpcomingMeeting[]; total: number; place: Pick<PlaceIdentity, 'name' | 'state' | 'state_code'> }) {
  if (items.length === 0) return <p className="mt-2 rounded-lg border border-stone-200 bg-stone-50 px-4 py-3 text-sm text-stone-600">{NONE_ON_RECORD(place.name)}</p>
  return (
    <div className="mt-2 overflow-hidden rounded-xl border border-stone-200 bg-white">
      <ul className="divide-y divide-stone-200">
        {items.map((m) => {
          const body = bodyLine(m)
          const pill = datePillParts(m.date)
          const dayTime = [meetingDay(m.date), m.time ?? (m.tentative ? null : TIME_NOT_POSTED), m.tentative ? 'date expected, not yet posted' : null].filter(Boolean).join(' · ')
          const meta = [m.time ?? (m.tentative ? 'date expected, not yet posted' : TIME_NOT_POSTED), body, m.location].filter(Boolean).join(' · ')
          // The list is as wide as its column, not the screen: a row's buttons drop under the title when they don't fit.
          return (
            <li
              key={m.upcoming_meeting_id}
              className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2.5 px-3.5 py-2.5 transition-colors hover:bg-stone-50/70"
              data-testid="town-coming-up-item"
            >
              <div className="flex min-w-0 grow basis-60 items-center gap-3">
                {pill && (
                  <div
                    aria-hidden="true"
                    className={`flex w-12 shrink-0 flex-col items-center overflow-hidden rounded-lg border text-center tabular-nums ${
                      m.canceled ? 'border-stone-200 bg-stone-50 text-stone-500' : 'border-teal-200 bg-teal-50/50 text-teal-950'
                    }`}
                  >
                    <span className={`w-full py-0.5 text-[10px] font-bold tracking-wider ${m.canceled ? 'bg-stone-200 text-stone-600' : 'bg-teal-700 text-white'}`}>
                      {pill.month}
                    </span>
                    <span className="pt-0.5 text-base font-bold leading-none">{pill.day}</span>
                    <span className="pb-0.5 text-[10px] font-medium leading-tight text-stone-600">{pill.weekday}</span>
                  </div>
                )}
                <div className="min-w-0">
                  <span className="sr-only">{dayTime}</span>
                  <h3 className="text-sm font-semibold leading-snug text-stone-900 sm:text-[15px]">
                    {m.canceled && <span className="mr-1.5 rounded bg-stone-200 px-1.5 py-0.5 text-[11px] font-bold text-stone-800">Canceled</span>}
                    {m.title}
                  </h3>
                  <p className="mt-0.5 text-xs text-stone-600">{meta}</p>
                </div>
              </div>
              <div className="flex min-w-0 flex-wrap items-center gap-2">
                {(m.agenda_url || m.source_url) && (
                  <a
                    href={m.agenda_url || m.source_url || undefined}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex h-8 items-center rounded-full border border-stone-300 bg-white px-3 text-xs font-medium text-teal-800 underline hover:bg-stone-50"
                  >
                    {m.agenda_url ? 'Agenda' : 'Meeting notice'}<span className="sr-only"> (opens in a new tab)</span>
                  </a>
                )}
                {!m.canceled && m.source_url && place.state_code && (
                  <MeetingActions item={asUpcomingItem(m, place)} topic="" subject="" />
                )}
              </div>
            </li>
          )
        })}
      </ul>
      {total > items.length && (
        <p className="border-t border-stone-200 bg-stone-50 px-3.5 py-2 text-xs text-stone-600">
          The next {items.length} of {total.toLocaleString('en-US')} meetings on our records.
        </p>
      )}
    </div>
  )
}

export function MeetingParticipationCard({ participation }: { participation: MeetingParticipation }) {
  return (
    <div className="mt-4 rounded-lg border border-gray-200 bg-gray-50 p-4 text-sm text-gray-800" data-testid="meeting-participation-card">
      <h3 className="text-base font-semibold text-gray-900">How to attend or send a written comment</h3>
      {participation.in_person_instructions && (
        <div className="mt-3">
          <h4 className="font-semibold text-gray-900">During the meeting, in person</h4>
          <p className="mt-1 text-gray-700">{participation.in_person_instructions}</p>
          {participation.venue_address && <p className="mt-1 text-gray-700">{participation.venue_address}</p>}
          {participation.parking_instructions && <p className="mt-1 text-gray-700">{participation.parking_instructions}</p>}
        </div>
      )}
      {!participation.in_person_instructions && (participation.venue_address || participation.parking_instructions) && (
        <div className="mt-3">
          <h4 className="font-semibold text-gray-900">Location and parking</h4>
          {participation.venue_address && <p className="mt-1 text-gray-700">{participation.venue_address}</p>}
          {participation.parking_instructions && <p className="mt-1 text-gray-700">{participation.parking_instructions}</p>}
        </div>
      )}
      {(participation.written_comment_instructions || participation.written_comment_email || participation.written_comment_url) && (
        <div className="mt-3">
          <h4 className="font-semibold text-gray-900">In advance by written comment</h4>
          {participation.written_comment_instructions && <p className="mt-1 text-gray-700">{participation.written_comment_instructions}</p>}
          <div className="mt-1 flex flex-wrap gap-x-4 gap-y-1">
            {participation.written_comment_email && (
              <a href={`mailto:${participation.written_comment_email}`} className="font-semibold text-teal-800 underline">
                Email {participation.written_comment_email}
              </a>
            )}
            {participation.written_comment_url && (
              <a href={participation.written_comment_url} target="_blank" rel="noopener noreferrer" className="font-semibold text-teal-800 underline">
                Written comment form<span className="sr-only"> (opens in a new tab)</span>
              </a>
            )}
          </div>
        </div>
      )}
      {participation.public_comment_rules && (
        <div className="mt-3">
          <h4 className="font-semibold text-gray-900">Speaking at the meeting</h4>
          <p className="mt-1 text-gray-700">{participation.public_comment_rules}</p>
        </div>
      )}
      {participation.supplemental_info_instructions && (
        <div className="mt-3">
          <h4 className="font-semibold text-gray-900">Supplemental materials</h4>
          <p className="mt-1 text-gray-700">{participation.supplemental_info_instructions}</p>
        </div>
      )}
      {(participation.broadcast_info || participation.facebook_url || participation.youtube_url) && (
        <div className="mt-3 text-gray-700">
          {participation.broadcast_info && (
            <p>
              <span className="font-semibold text-gray-900">Broadcast: </span>
              {participation.broadcast_info}
            </p>
          )}
          {(participation.facebook_url || participation.youtube_url) && (
            <p className="mt-1 flex flex-wrap gap-x-4 gap-y-1">
              {participation.facebook_url && (
                <a href={participation.facebook_url} target="_blank" rel="noopener noreferrer" className="font-semibold text-teal-800 underline">
                  Facebook<span className="sr-only"> (opens in a new tab)</span>
                </a>
              )}
              {participation.youtube_url && (
                <a href={participation.youtube_url} target="_blank" rel="noopener noreferrer" className="font-semibold text-teal-800 underline">
                  YouTube<span className="sr-only"> (opens in a new tab)</span>
                </a>
              )}
            </p>
          )}
        </div>
      )}
      <p className="mt-3 flex flex-wrap gap-x-4 gap-y-1 text-xs text-gray-600">
        <a href={participation.source_url} target="_blank" rel="noopener noreferrer" className="underline">
          Official meeting instructions<span className="sr-only"> (opens in a new tab)</span>
        </a>
        {participation.meeting_notice_url && (
          <a href={participation.meeting_notice_url} target="_blank" rel="noopener noreferrer" className="underline">
            Weekly meeting notice (PDF)<span className="sr-only"> (opens in a new tab)</span>
          </a>
        )}
        <span>Checked {meetingDay(participation.checked_date)}, {participation.checked_date.slice(0, 4)}</span>
      </p>
    </div>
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
      {q.isSuccess && (
        <>
          {q.data.participation && <MeetingParticipationCard participation={q.data.participation} />}
          <TownComingUpList items={q.data.items ?? []} total={q.data.total ?? 0} place={place} />
        </>
      )}
    </section>
  )
}
