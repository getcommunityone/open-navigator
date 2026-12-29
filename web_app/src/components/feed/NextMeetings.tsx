// The next public meetings beside the feed (#5566): the reader's towns' when they have one, else a few across the state or the
// country. The title is plain words, as we hold no page for a meeting to come; the posted agenda is its own link (#4912).
import { Link } from 'react-router-dom'
import { useQueries } from '@tanstack/react-query'
import { fetchNextMeetings, type NextMeeting, type NextMeetings as Answer } from '../../api/meetings'
import { townPath } from '../../utils/townPaths'
import DateBadge from '../DateBadge'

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

/** The drawing, apart from its request, so it is tested without one. */
export function NextMeetingsView({ towns, stateName, answers, pending, failed, shown = NEXT_SHOWN }: {
  towns: readonly NextTown[]
  /** The state the feed is held to, when it is not held to a town; null for the country. */
  stateName: string | null
  answers: readonly Answer[]
  pending: boolean
  failed: boolean
  /** How many to show: one on a phone, where it stands between two decisions. */
  shown?: number
}) {
  const items = soonest(answers.map((a) => a.items ?? []), shown)
  const one = towns.length === 1 ? towns[0]! : null
  const total = one ? (answers[0]?.total ?? 0) : 0
  const scope = one ? one.name : towns.length ? 'Your towns' : (stateName ?? 'National')
  return (
    <section className="rounded-2xl border border-stone-200 bg-white p-4" aria-labelledby="next-meetings-h" data-testid="home-next-meetings">
      <h2 id="next-meetings-h" className="m-0 font-display text-lg font-bold text-stone-900">{shown === 1 ? 'Next public meeting' : 'Next public meetings'}</h2>
      <p className="m-0 text-sm text-stone-600" data-testid="next-meetings-scope">{scope}{towns.length === 0 && ' · a few with an agenda posted'}</p>
      {pending ? (
        <div className={`mt-2 ${shown === 1 ? 'h-[84px]' : 'h-[230px]'}`} aria-hidden="true" />
      ) : items.length === 0 ? (
        <p className="m-0 mt-2 text-[15px] text-stone-700" role={failed ? 'alert' : undefined}>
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
                {m.agenda_url && <a href={m.agenda_url} target="_blank" rel="noopener noreferrer" className={link} aria-label={`View the agenda: ${m.title}, ${m.place_name}`}>View the agenda</a>}
              </div>
            </li>
          ))}
        </ul>
      )}
      {/* The number the town's Meetings tab shows, from the same query. */}
      {one && total > items.length && <Link to={townPath(one.id, 'meetings')} className={link}>See all {total.toLocaleString('en-US')} upcoming meetings</Link>}
    </section>
  )
}

export default function NextMeetings({ towns, state, shown }: { towns: readonly NextTown[]; state: { code: string; name: string } | null; shown?: number }) {
  const asks = towns.length ? towns.map((t) => ({ jurisdictionId: t.id })) : [state ? { stateCode: state.code } : {}]
  const answers = useQueries({
    queries: asks.map((ask) => ({
      queryKey: ['home', 'next-meetings', ask],
      queryFn: () => fetchNextMeetings({ limit: NEXT_SHOWN, ...ask }),
      staleTime: 10 * 60_000,
      retry: 1,
    })),
  })
  return (
    <NextMeetingsView
      towns={towns}
      stateName={towns.length ? null : (state?.name ?? null)}
      answers={answers.flatMap((a) => a.data ?? [])}
      pending={answers.some((a) => a.isPending)}
      failed={answers.some((a) => a.isError)}
      shown={shown}
    />
  )
}
