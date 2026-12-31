// The next public meetings beside the feed (#5566): the reader's towns' when they have one, else a few across the state or the
// country. The title is plain words, as we hold no page for a meeting to come; the posted agenda is its own link (#4912), under
// what is on it (#5889).
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { useQueries, useQuery } from '@tanstack/react-query'
import { fetchNextMeetings, type NextMeeting, type NextMeetings as Answer } from '../../api/meetings'
import { fetchTownUpcomingMeetings } from '../../api/townUpcomingMeetings'
import { isWebUrl } from '../../utils/localEvents'
import { townPath } from '../../utils/townPaths'
import DateBadge from '../DateBadge'
import { ComingAgenda } from '../place/AgendaItems'

/** How many the card shows. */
export const NEXT_SHOWN = 3

export interface NextTown {
  id: string
  /** "Testville, AL". */
  name: string
}

/** Several towns' lists as one, soonest first. */
// eslint-disable-next-line react-refresh/only-export-components
export function soonest(lists: readonly (readonly NextMeeting[])[], n: number): NextMeeting[] {
  return lists.flat().sort((a, b) => a.meeting_date.localeCompare(b.meeting_date)).slice(0, n)
}

const link = 'inline-flex min-h-[44px] items-center text-sm font-semibold text-teal-800 underline'

/** With no meeting on record, the way on: the town's own schedule when it has one we know of, else its Meetings page (#5798). */
export function NoMeetings({ town, schedule }: { town: NextTown; schedule: string | null }) {
  const name = town.name.replace(/, [A-Z]{2}$/, '')
  return schedule ? (
    <a href={schedule} target="_blank" rel="noopener noreferrer" className={link}>See {name}’s own schedule</a>
  ) : (
    <Link to={townPath(town.id, 'meetings')} className={link}>See {name}’s past meetings</Link>
  )
}

/** Asked only when there is nothing to list, under the key the town's Meetings tab uses. */
function WayOn({ town }: { town: NextTown }) {
  const { data, isPending } = useQuery({
    queryKey: ['town-upcoming-meetings', town.id],
    queryFn: () => fetchTownUpcomingMeetings(town.id),
    staleTime: 10 * 60_000,
    retry: 1,
  })
  const page = data?.participation?.meetings_page_url
  return isPending ? <span className="block min-h-[44px]" /> : <NoMeetings town={town} schedule={isWebUrl(page) ? page : null} />
}

/** The drawing, apart from its request, so it is tested without one. */
export function NextMeetingsView({ towns, stateName, answers, pending, failed, shown = NEXT_SHOWN, wayOn = null }: {
  towns: readonly NextTown[]
  /** The state the feed is held to, when it is not held to a town; null for the country. */
  stateName: string | null
  answers: readonly Answer[]
  pending: boolean
  failed: boolean
  /** How many to show: one on a phone, where it stands between two decisions. */
  shown?: number
  /** What stands under the line that says one town has none. */
  wayOn?: ReactNode
}) {
  const items = soonest(answers.map((a) => a.items ?? []), shown)
  const one = towns.length === 1 ? towns[0]! : null
  const total = one ? (answers[0]?.total ?? 0) : 0
  const empty = !pending && !failed && items.length === 0
  const scope = one ? one.name : towns.length ? 'Your towns' : (stateName ?? 'National')
  return (
    <section className="rounded-2xl border border-stone-200 bg-white p-4" aria-labelledby="next-meetings-h" data-testid="home-next-meetings">
      <h2 id="next-meetings-h" className="m-0 font-display text-lg font-bold text-stone-900">{shown === 1 ? 'Next public meeting' : 'Next public meetings'}</h2>
      {/* The line that says one town has none names the town itself. */}
      {!(one && empty) && <p className="m-0 text-sm text-stone-600" data-testid="next-meetings-scope">{scope}{towns.length === 0 && ' · a few with an agenda posted'}</p>}
      {pending ? (
        <div className={`mt-2 ${shown === 1 ? 'h-[120px]' : 'h-[300px]'}`} aria-hidden="true" />
      ) : items.length === 0 ? (
        <p className={`m-0 text-[15px] text-stone-700 ${one && empty ? 'mt-0.5' : 'mt-2'}`} role={failed ? 'alert' : undefined}>
          {failed ? 'The next meetings could not be loaded right now.' : `We have no upcoming meetings on record for ${towns.length > 1 ? 'your towns' : (one?.name ?? stateName ?? 'the country')}.`}
        </p>
      ) : (
        <ul className="m-0 mt-2 list-none divide-y divide-stone-200 p-0">
          {items.map((m) => (
            <li key={m.upcoming_meeting_id} className="flex gap-3 py-2.5 first:pt-1">
              <DateBadge date={m.meeting_date} muted={m.canceled} />
              <div className="min-w-0">
                <p className="m-0 text-[15px] font-bold leading-snug text-stone-900">{m.title}</p>
                <p className="m-0 text-sm text-stone-600">
                  {m.canceled && <span className="font-semibold">Canceled · </span>}
                  {m.start_time && `${m.start_time} · `}
                  {[m.place_name, m.state_code].filter(Boolean).join(', ')}
                </p>
                <ComingAgenda meeting={m} />
                {m.agenda_url && <a href={m.agenda_url} target="_blank" rel="noopener noreferrer" className={link} aria-label={`View the agenda: ${m.title}, ${m.place_name}`}>View the agenda</a>}
              </div>
            </li>
          ))}
        </ul>
      )}
      {one && empty && wayOn}
      {/* The number the town's Meetings tab shows, from the same query. */}
      {one && total > items.length && <Link to={townPath(one.id, 'meetings')} className={link}>See all {total.toLocaleString('en-US')} upcoming meetings</Link>}
    </section>
  )
}

export interface NextAnswers {
  answers: Answer[]
  pending: boolean
  failed: boolean
  /** Asked and answered: there is no meeting on record. The card then stands lower on the page (#5798). */
  none: boolean
}

/** The meetings to come in these towns, else in the state or the country; nothing is asked until `on`. */
// eslint-disable-next-line react-refresh/only-export-components
export function useNextMeetings(towns: readonly NextTown[], stateCode: string | null, on: boolean): NextAnswers {
  const asks = !on ? [] : towns.length ? towns.map((t) => ({ jurisdictionId: t.id })) : [stateCode ? { stateCode } : {}]
  const got = useQueries({
    queries: asks.map((ask) => ({
      queryKey: ['home', 'next-meetings', ask],
      queryFn: () => fetchNextMeetings({ limit: NEXT_SHOWN, ...ask }),
      staleTime: 10 * 60_000,
      retry: 1,
    })),
  })
  const answers = got.flatMap((a) => a.data ?? [])
  const pending = got.some((a) => a.isPending)
  const failed = got.some((a) => a.isError)
  return { answers, pending, failed, none: on && !pending && !failed && answers.every((a) => !a.items?.length) }
}

export default function NextMeetings({ towns, stateName, next, shown }: { towns: readonly NextTown[]; stateName: string | null; next: NextAnswers; shown?: number }) {
  return (
    <NextMeetingsView
      towns={towns}
      stateName={towns.length ? null : stateName}
      answers={next.answers}
      pending={next.pending}
      failed={next.failed}
      shown={shown}
      wayOn={towns.length === 1 && next.none ? <WayOn town={towns[0]!} /> : null}
    />
  )
}
