// Past meetings with at least one decision, newest first, and the one folded filter over them (#5596). Each card opens our
// page for the meeting. The count in the heading is the list's own, with the filters on it.
import { useId, useState } from 'react'
import { useInfiniteQuery } from '@tanstack/react-query'
import { SlidersHorizontal, X } from 'lucide-react'
import { fetchMeetings, type MeetingCard } from '../../api/meetings'
import { MEETING_BODIES, MEETING_THEMES, MEETING_WHENS, pickedFilters, sinceDay, type Choice, type FilterKey, type MeetingsView } from '../../utils/meetingsPage'
import { fmt } from '../../utils/stanceGame'
import LoadError from '../loading/LoadError'
import PanelSkeleton from '../loading/PanelSkeleton'
import { COUNT, FOCUS, H2, LINK, MORE } from './look'
import PastMeetingCard from './PastMeetingCard'

const PAGE = 12

/** The list behind the cards. The banner's picture asks for the same one without filters, so it costs no second request. */
// eslint-disable-next-line react-refresh/only-export-components
export function usePastMeetings(v: Pick<MeetingsView, 'state' | 'topic' | 'body' | 'when' | 'split'>) {
  const since = sinceDay(v.when, new Date())
  const q = useInfiniteQuery({
    queryKey: ['meetings-past', v.state ?? '', v.topic ?? '', v.body ?? '', since ?? '', v.split],
    queryFn: ({ pageParam: offset }) =>
      fetchMeetings({ hasDecisions: true, state: v.state ?? undefined, theme: v.topic ?? undefined, bodyType: v.body ?? undefined, since, splitVote: v.split, limit: PAGE, offset }),
    initialPageParam: 0,
    getNextPageParam: ({ pagination: p }) => (p.offset + p.limit < p.total ? p.offset + p.limit : undefined),
    staleTime: 10 * 60_000,
    retry: 1,
  })
  // A meeting added while the reader pages moves the rest down by one, so a card already shown can come again.
  const seen = new Set<number | null>()
  const items: MeetingCard[] = (q.data?.pages.flatMap((p) => p.items) ?? []).filter((m) => !seen.has(m.meeting_id) && seen.add(m.meeting_id))
  return { ...q, items, total: q.data?.pages[0]?.pagination.total ?? 0 }
}

function Pick({ label, any, choices, value, onPick }: { label: string; any: string; choices: readonly Choice[]; value: string | null; onPick: (value: string | null) => void }) {
  const id = useId()
  return (
    <div className="min-w-0">
      <label htmlFor={id} className="mb-1 block text-sm font-semibold text-stone-800">{label}</label>
      <select id={id} value={value ?? ''} onChange={(e) => onPick(e.target.value || null)} className={`h-11 w-full min-w-0 rounded-lg border border-stone-500 bg-white px-3 text-base text-stone-900 ${FOCUS}`}>
        <option value="">{any}</option>
        {choices.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
      </select>
    </div>
  )
}

export default function PastMeetings({ view: v, onFilter, onClear, allStates }: {
  view: MeetingsView
  onFilter: (key: FilterKey, value: string | null) => void
  onClear: () => void
  allStates: React.ReactNode
}) {
  const [open, setOpen] = useState(false)
  const foldId = useId()
  const q = usePastMeetings(v)
  const picked = pickedFilters(v)
  const left = q.total - q.items.length
  return (
    <section aria-labelledby="past-meetings" data-testid="past-meetings">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-1">
        <h2 id="past-meetings" className={H2}>
          Past meetings in {v.place}
          <span className={COUNT} role="status" data-testid="past-total">{!q.isPending && !q.isError && ` · ${fmt(q.total)} ${q.total === 1 ? 'meeting' : 'meetings'}`}</span>
        </h2>
        <button type="button" aria-expanded={open} aria-controls={foldId} onClick={() => setOpen((o) => !o)} className={`inline-flex min-h-[44px] items-center gap-2 rounded-lg border border-stone-400 bg-white px-4 text-[15px] font-semibold text-stone-900 hover:bg-stone-50 ${FOCUS}`}>
          <SlidersHorizontal size={16} aria-hidden="true" />
          {open ? 'Hide filter' : 'Filter'}
        </button>
      </div>
      <p className="m-0 mt-1 text-sm text-stone-700">Those with a decision on record, newest first. AI wrote the headlines from the recordings.</p>
      <div id={foldId} hidden={!open} data-testid="past-filter">
        {open && (
          <div className="mt-3 grid items-end gap-3 rounded-2xl border border-stone-200 bg-white p-4 min-[640px]:grid-cols-2 min-[1000px]:grid-cols-4">
            <Pick label="Topic" any="All topics" choices={MEETING_THEMES} value={v.topic} onPick={(x) => onFilter('topic', x)} />
            <Pick label="Who met" any="Anyone" choices={MEETING_BODIES} value={v.body} onPick={(x) => onFilter('body', x)} />
            <Pick label="When" any="All dates" choices={MEETING_WHENS} value={v.when} onPick={(x) => onFilter('when', x)} />
            <label className="flex min-h-[44px] items-center gap-2.5 text-[15px] text-stone-900">
              <input type="checkbox" checked={v.split} onChange={(e) => onFilter('split', e.target.checked ? '1' : null)} className={`h-5 w-5 flex-none accent-teal-700 ${FOCUS}`} />
              <span><strong className="font-semibold">Split vote</strong>: at least one No vote</span>
            </label>
          </div>
        )}
      </div>
      {picked.length > 0 && (
        <ul className="m-0 mt-2 flex list-none flex-wrap items-center gap-2 p-0" aria-label="Filters that are on" data-testid="past-chips">
          {picked.map((f) => (
            <li key={f.key}>
              <button type="button" onClick={() => onFilter(f.key, null)} className={`inline-flex min-h-[44px] items-center gap-1.5 rounded-full border border-teal-700 bg-teal-50 px-3.5 text-sm font-semibold text-teal-900 hover:bg-teal-100 ${FOCUS}`}>
                <span className="sr-only">Take off </span>{f.label}<X size={15} aria-hidden="true" />
              </button>
            </li>
          ))}
          {picked.length > 1 && <li><button type="button" onClick={onClear} className={`${LINK} border-0 bg-transparent px-1 text-sm`}>Clear all</button></li>}
        </ul>
      )}
      {q.isPending ? (
        <PanelSkeleton what="the past meetings" minHeight={760} className="mt-3" />
      ) : q.isError && q.items.length === 0 ? (
        <LoadError what="the past meetings" onRetry={() => void q.refetch()} />
      ) : q.items.length === 0 ? (
        <p className="m-0 mt-3 rounded-2xl border border-stone-200 bg-white p-4 text-base text-stone-800" data-testid="past-none">
          {picked.length > 0 ? <>No past meeting on record in {v.place} fits {picked.length === 1 ? 'this filter' : 'these filters'}. </> : <>We have no past meetings with a decision on record for {v.place} yet. </>}
          {allStates}
        </p>
      ) : (
        <ul className="m-0 mt-3 grid list-none gap-4 p-0 min-[640px]:grid-cols-2 min-[1000px]:grid-cols-3">
          {q.items.map((m) => <li key={m.meeting_id} className="grid min-w-0"><PastMeetingCard meeting={m} /></li>)}
        </ul>
      )}
      {q.hasNextPage && (
        <p className="m-0 text-center">
          <button type="button" className={MORE} disabled={q.isFetchingNextPage} onClick={() => void q.fetchNextPage()}>
            {q.isFetchingNextPage ? 'Loading more…' : `Show more, ${fmt(left)} left`}
          </button>
        </p>
      )}
      {q.isFetchNextPageError && <p role="alert" className="m-0 mt-2 text-sm text-stone-800">More meetings could not be loaded right now.</p>}
    </section>
  )
}
