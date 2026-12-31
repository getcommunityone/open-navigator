// The meetings still to come, soonest first (#5596). We hold no page for one, so its title is plain words, its town opens our
// town page, and the agenda or the notice is a link of its own that says which it is (#4912). A canceled meeting stays on the
// list, marked, as on the town's page.
import { useInfiniteQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { fetchComingMeetings, type PlacedMeeting } from '../../api/meetings'
import { badgeDateParts } from '../../utils/badgeDate'
import { venue, type MeetingsView } from '../../utils/meetingsPage'
import { fmt } from '../../utils/stanceGame'
import { localIsoDate } from '../../utils/townFront'
import { townPath } from '../../utils/townPaths'
import DateBadge from '../DateBadge'
import LoadError from '../loading/LoadError'
import PanelSkeleton from '../loading/PanelSkeleton'
import { ComingAgenda } from '../place/AgendaItems'
import { CARD, COUNT, FOCUS, H2, LINK, MORE } from './look'

/** The next five, then ten more at each press. */
export const COMING_FIRST = 5
const COMING_MORE = 10

function Row({ m, today, badge }: { m: PlacedMeeting; today: string; badge: 'day' | 'canceled' | null }) {
  const place = [m.jurisdiction_name, m.state_code].filter(Boolean).join(', ')
  const where = venue(m.location)
  const [url, says] = m.agenda_url ? [m.agenda_url, 'View the agenda'] : [m.source_url, 'View the meeting notice']
  const about = `: ${m.title}, ${place}`
  return (
    <li className="flex gap-3 py-3" data-testid="coming-row">
      {/* One badge a day. The day is still read out for each row. */}
      <span className="w-14 shrink-0">
        {badge ? <DateBadge date={m.date} muted={badge === 'canceled'} /> : <time dateTime={m.date} className="sr-only">{badgeDateParts(m.date)?.full}</time>}
      </span>
      <div className="min-w-0 flex-1 min-[900px]:flex min-[900px]:items-center min-[900px]:justify-between min-[900px]:gap-6">
        <div className="min-w-0">
          {(m.canceled || m.time || m.date === today) && (
            <p className="m-0 flex flex-wrap gap-x-2 text-sm text-stone-700">
              {m.canceled && <span className="font-bold text-red-800">Canceled</span>}
              {m.date === today && <span className="font-semibold text-stone-900">Today</span>}
              {m.time && <span>{m.time}</span>}
            </p>
          )}
          <h3 className="m-0 break-words text-base font-bold leading-snug text-stone-900">{m.title}</h3>
          <p className="m-0 break-words text-sm text-stone-700">
            <Link to={townPath(m.jurisdiction_id)} className={`relative -my-3 inline-flex min-h-[44px] items-center font-semibold text-teal-800 underline underline-offset-2 ${FOCUS}`}>{place}</Link>
            {where && ` · ${where}`}
          </p>
          <ComingAgenda meeting={m} />
        </div>
        <p className="m-0 flex shrink-0 flex-wrap gap-x-4 text-sm min-[900px]:gap-x-5">
          {url && <a href={url} target="_blank" rel="noopener noreferrer" className={LINK}>{says}<span className="sr-only">{about}</span></a>}
          {!m.canceled && <a href={`/api/meetings/${encodeURIComponent(m.upcoming_meeting_id)}/calendar.ics`} className={LINK} aria-label={`Add to calendar${about}`}>+ Calendar</a>}
        </p>
      </div>
    </li>
  )
}

export default function ComingUp({ view, allStates }: { view: MeetingsView; allStates: React.ReactNode }) {
  const q = useInfiniteQuery({
    queryKey: ['meetings-coming', view.state ?? ''],
    queryFn: async ({ pageParam: at }) => {
      const limit = at ? COMING_MORE : COMING_FIRST
      return { ...(await fetchComingMeetings({ state: view.state ?? undefined, limit, offset: at })), next: at + limit }
    },
    initialPageParam: 0,
    getNextPageParam: (last) => (last.next < last.total && last.items?.length ? last.next : undefined),
    staleTime: 10 * 60_000,
    retry: 1,
  })
  const items = q.data?.pages.flatMap((p) => p.items ?? []) ?? []
  const total = q.data?.pages[0]?.total ?? 0
  const today = localIsoDate(new Date())
  return (
    <section className={CARD} aria-labelledby="coming-up" data-testid="coming-up">
      <h2 id="coming-up" className={H2}>
        Coming up in {view.place}
        {/* The total counts entries that are no meeting; with nothing to list, a number would contradict the line under it. */}
        {items.length > 0 && <span className={COUNT} data-testid="coming-total"> · {fmt(total)} {total === 1 ? 'meeting' : 'meetings'}</span>}
      </h2>
      {q.isPending ? (
        <PanelSkeleton what="the next meetings" minHeight={480} />
      ) : q.isError && items.length === 0 ? (
        <LoadError what="the next meetings" onRetry={() => void q.refetch()} />
      ) : items.length === 0 ? (
        <p className="m-0 mt-2 text-base text-stone-800" data-testid="coming-none">We have no upcoming meetings on record for {view.place}. {allStates}</p>
      ) : (
        <ul className="m-0 mt-1 list-none divide-y divide-stone-200 p-0">
          {items.map((m, i) => {
            const day = items.filter((x) => x.date === m.date)
            const first = i === 0 || items[i - 1]!.date !== m.date
            return <Row key={m.upcoming_meeting_id} m={m} today={today} badge={!first ? null : day.every((x) => x.canceled) ? 'canceled' : 'day'} />
          })}
        </ul>
      )}
      {q.hasNextPage && (
        <button type="button" className={MORE} disabled={q.isFetchingNextPage} onClick={() => void q.fetchNextPage()}>
          {q.isFetchingNextPage ? 'Loading more…' : 'Show more'}<span className="sr-only"> upcoming meetings</span>
        </button>
      )}
      {q.isFetchNextPageError && <p role="alert" className="m-0 mt-2 text-sm text-stone-800">More meetings could not be loaded right now.</p>}
    </section>
  )
}
