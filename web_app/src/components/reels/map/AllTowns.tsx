// "All towns" in the Topic map (#5525): the same tabs over every clip we can play. Choosing a place opens its newest
// meeting on the same tab.
import { useRef, useState } from 'react'
import { useInfiniteQuery, useQuery } from '@tanstack/react-query'
import { ChevronRight } from 'lucide-react'
import { fetchReelsOverview, type TownCount } from '../../../api/reelMap'
import { fetchReels } from '../../../api/reels'
import { formatDateOnly } from '../../../lib/dates'
import { themeLabel } from '../../../lib/themeLabel'
import { CLIP_DATE, nextOffset } from '../../../utils/reels'
import { moments, type MapTab } from '../../../utils/reelMap'
import LoadError from '../../loading/LoadError'
import PanelSkeleton from '../../loading/PanelSkeleton'
import { busyProps } from '../../loading/words'
import { MomentList, type RowProps } from './MomentRow'
import ThemeBubbles from './ThemeBubbles'
import TownsMap from './TownsMap'

const PAGE = 24
/** Topics drawn before "Show all": three rows on a phone, so a chosen topic's clips are near. */
const TOPICS = 9
const STALE = 10 * 60_000
const title = 'text-base font-bold text-white'
const more = 'mt-3 min-h-[44px] w-full rounded-full border border-teal-300 px-4 text-[15px] font-bold text-teal-200 hover:bg-[#16211f]'

function TownList({ towns, onTown }: { towns: readonly TownCount[]; onTown: (meetingId: number) => void }) {
  return (
    <ul aria-label="Places with clips" className="m-0 grid list-none gap-2 p-0 sm:grid-cols-2">
      {towns.map((t) => (
        <li key={`${t.jurisdiction_name}|${t.state_code}`}>
          <button type="button" onClick={() => onTown(t.latest_meeting_id)} data-testid="map-town" className="flex min-h-[52px] w-full items-center gap-2 rounded-lg border border-[#2c3a38] bg-[#16211f] px-3 py-2 text-left hover:bg-[#1d2b29]">
            <span className="min-w-0 flex-1">
              <span className="block text-[15px] font-semibold text-white">{[t.jurisdiction_name, t.state_code].filter(Boolean).join(', ')}</span>
              <span className="block text-[13px] text-stone-300">
                {moments(t.moments)}{t.latest_date ? ` · newest ${formatDateOnly(t.latest_date, CLIP_DATE)}` : ''}
              </span>
            </span>
            <ChevronRight size={18} aria-hidden="true" className="shrink-0 text-teal-300" />
          </button>
        </li>
      ))}
    </ul>
  )
}

/** Clips a page at a time: every town's, or one theme's. */
function ClipPages({ theme, label, ...row }: RowProps & { theme?: string; label: string }) {
  const q = useInfiniteQuery({
    queryKey: ['reels', 'map-list', theme ?? null],
    queryFn: ({ pageParam }: { pageParam: number }) => fetchReels({ theme, limit: PAGE, offset: pageParam }),
    initialPageParam: 0,
    getNextPageParam: nextOffset,
    staleTime: STALE,
    retry: 1,
  })
  if (q.isPending) return <PanelSkeleton what="the clips" minHeight={240} />
  if (!q.data) return <LoadError className="!text-stone-200" what="the clips" onRetry={() => void q.refetch()} />
  return (
    <>
      <MomentList clips={q.data.pages.flatMap((p) => p.items)} label={label} showPlace still {...row} />
      {q.isFetchNextPageError && <p role="status" className="mt-3 text-sm text-stone-200">The next clips could not be loaded. Please try again.</p>}
      {q.hasNextPage && (
        <button type="button" onClick={() => void q.fetchNextPage()} {...busyProps(q.isFetchingNextPage, more)}>
          Show more
        </button>
      )}
    </>
  )
}

export default function AllTowns({ tab, onTown, ...row }: RowProps & { tab: MapTab; onTown: (meetingId: number) => void }) {
  const [picked, setPicked] = useState<string | null>(null)
  const [every, setEvery] = useState(false)
  const list = useRef<HTMLHeadingElement>(null)
  const pick = (theme: string) => {
    setPicked(theme)
    // The topic's clips are under the circles, off a phone's screen: go to them.
    requestAnimationFrame(() => list.current?.scrollIntoView({ block: 'start', behavior: 'smooth' }))
  }
  const { data, isPending, refetch } = useQuery({ queryKey: ['reels', 'overview'], queryFn: fetchReelsOverview, staleTime: STALE, retry: 1 })
  if (isPending) return <PanelSkeleton what="the towns" minHeight={320} />
  if (!data) return <LoadError className="!text-stone-200" what="the towns" onRetry={() => void refetch()} />
  if (data.total === 0) return <p className="text-[15px] text-stone-200">No clips to show yet.</p>
  if (tab === 'officials') {
    return (
      <>
        <h3 className={title}>Whose officials?</h3>
        <p className="mb-3 mt-1 text-[13px] text-stone-300">Choose a place to see the officials from its newest meeting with clips.</p>
        <TownList towns={data.towns} onTown={onTown} />
      </>
    )
  }
  if (tab === 'topics') {
    const themes = data.themes.flatMap((t) => {
      const label = themeLabel(t.theme)
      return label ? [{ theme: t.theme, label, count: t.moments }] : []
    })
    const open = themes.find((t) => t.theme === picked)
    return (
      <>
        <ThemeBubbles themes={every ? themes : themes.slice(0, TOPICS)} total={data.total} picked={open?.theme ?? null} onPick={pick} />
        {!every && themes.length > TOPICS && (
          <button type="button" onClick={() => setEvery(true)} className={more}>
            Show all {themes.length} topics
          </button>
        )}
        {open ? (
          <>
            <h4 ref={list} className="mb-2 mt-5 scroll-mt-2 text-[15px] font-bold text-white">{open.label}: newest first</h4>
            <ClipPages key={open.theme} theme={open.theme} label={`Clips on ${open.label}`} {...row} />
          </>
        ) : (
          <p className="mt-3 text-center text-[15px] text-stone-200">Press a topic to see its clips.</p>
        )}
      </>
    )
  }
  if (tab === 'timeline') {
    return (
      <>
        <h3 className={title}>All meetings · {moments(data.total)}</h3>
        <p className="mb-3 mt-1 text-[13px] text-stone-300">The first clip of each meeting, newest meeting first, then their other clips.</p>
        <ClipPages label="All meetings" {...row} />
      </>
    )
  }
  return (
    <>
      <TownsMap towns={data.towns} />
      <h3 className={`${title} mb-2 mt-4`}>Choose a place</h3>
      <TownList towns={data.towns} onTown={onTown} />
    </>
  )
}
