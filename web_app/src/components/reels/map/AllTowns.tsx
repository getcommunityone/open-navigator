// "All meetings" in the Topic map (#5525): the same tabs over every clip we can play, narrowed by topic and date. Choosing
// a place opens its newest meeting on the same tab. "Play all" makes a topic, a place or a state the list Reels plays
// (#5589), and is offered only where Reels would play exactly what is listed.
import { useRef, useState } from 'react'
import { useInfiniteQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { ChevronRight } from 'lucide-react'
import type { TownCount } from '../../../api/reelMap'
import { fetchReels } from '../../../api/reels'
import { formatDateOnly } from '../../../lib/dates'
import { readMeetingHref } from '../../../lib/meetingHref'
import { themeLabel } from '../../../lib/themeLabel'
import { CLIP_DATE, nextOffset } from '../../../utils/reels'
import { byState, moments, sinceFor, whenSaid, type MapTab, type When } from '../../../utils/reelMap'
import { STATE_CODE_TO_NAME } from '../../../utils/stateMapping'
import type { ReelChoice } from '../../../utils/reelChoice'
import LoadError from '../../loading/LoadError'
import PanelSkeleton from '../../loading/PanelSkeleton'
import { busyProps } from '../../loading/words'
import PlayAll from '../PlayAll'
import { DARK_LOADING } from './mapColors'
import { MomentList, type RowProps } from './MomentRow'
import ThemeBubbles from './ThemeBubbles'
import TownsMap from './TownsMap'
import { useReelsOverview } from './useReelsOverview'

const PAGE = 24
/** Topics drawn before "Show all": three rows on a phone, so a chosen topic's clips are near. */
const TOPICS = 9
const STALE = 10 * 60_000
const title = 'text-base font-bold text-white'
const more = 'mt-3 min-h-[44px] w-full rounded-full border border-teal-300 px-4 text-[15px] font-bold text-teal-200 hover:bg-[#16211f]'

type Choose = (choice: ReelChoice) => void

type OpenTown = (meetingId: number, jurisdictionId: string | null) => void

function TownList({ towns, onTown, onChoose }: { towns: readonly TownCount[]; onTown: OpenTown; onChoose?: Choose }) {
  // A town with no meeting page to open plays its clips instead. In a list narrowed by topic or date Reels can't play just
  // those, so there it opens its newest recording.
  const press = (t: TownCount): (() => void) | null => {
    const { latest_meeting_id: meeting, jurisdiction_id: place } = t
    if (meeting != null) return () => onTown(meeting, place ?? null)
    return onChoose && place ? () => onChoose({ kind: 'place', value: place }) : null
  }
  const row = 'flex min-h-[52px] min-w-0 flex-1 items-center gap-2 rounded-lg px-3 py-2 text-left'
  const words = (t: TownCount, opens: boolean) => (
    <>
      <span className="min-w-0 flex-1">
        <span className="block text-[15px] font-semibold text-white">{townName(t)}</span>
        <span className="block text-[13px] text-stone-300">
          {moments(t.moments)}{t.latest_date ? ` · newest ${formatDateOnly(t.latest_date, CLIP_DATE)}` : ''}
        </span>
      </span>
      {opens && <ChevronRight size={18} aria-hidden="true" className="shrink-0 text-teal-300" />}
    </>
  )
  return (
    <ul aria-label="Places with clips" className="m-0 grid list-none gap-2 p-0 sm:grid-cols-2">
      {towns.map((t) => (
        <li key={`${t.jurisdiction_name}|${t.state_code}`} className="flex items-center rounded-lg border border-[#2c3a38] bg-[#16211f]">
          {press(t) ? (
            <button type="button" onClick={press(t)!} data-testid="map-town" className={`${row} hover:bg-[#1d2b29]`}>{words(t, true)}</button>
          ) : t.latest_video_id ? (
            <Link to={readMeetingHref(t.latest_video_id)!} data-testid="map-town" className={`${row} hover:bg-[#1d2b29]`}>{words(t, true)}</Link>
          ) : (
            <div data-testid="map-town" className={row}>{words(t, false)}</div>
          )}
          {onChoose && t.jurisdiction_id && (
            <PlayAll count={t.moments} of={townName(t)} onPress={() => onChoose({ kind: 'place', value: t.jurisdiction_id! })} className="mr-2" />
          )}
        </li>
      ))}
    </ul>
  )
}

const townName = (t: TownCount) => [t.jurisdiction_name, t.state_code].filter(Boolean).join(', ')

/** Clips a page at a time: every town's, or one theme's, since a date or for any. */
function ClipPages({ theme, since, label, ...row }: RowProps & { theme?: string; since?: string; label: string }) {
  const q = useInfiniteQuery({
    queryKey: ['reels', 'map-list', theme ?? null, since ?? null],
    queryFn: ({ pageParam }: { pageParam: number }) => fetchReels({ theme, since, limit: PAGE, offset: pageParam }),
    initialPageParam: 0,
    getNextPageParam: nextOffset,
    staleTime: STALE,
    retry: 1,
  })
  if (q.isPending) return <PanelSkeleton className={DARK_LOADING} what="the clips" minHeight={240} />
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

export default function AllTowns({ tab, onTown, onChoose, choice = null, theme = choice?.kind === 'theme' ? choice.value : null, onTheme = () => {}, when = 'any', ...row }: RowProps & {
  tab: MapTab
  onTown: OpenTown
  onChoose: Choose
  /** What Reels plays now: the map opens on it. */
  choice?: ReelChoice | null
  /** The topic the view is narrowed to; null for all. Left out, it is the topic Reels plays. */
  theme?: string | null
  onTheme?: (theme: string | null) => void
  when?: When
}) {
  const [inState, setInState] = useState(choice?.kind === 'state' ? choice.value : null)
  const [every, setEvery] = useState(false)
  const list = useRef<HTMLHeadingElement>(null)
  const pick = (picked: string) => {
    onTheme(picked)
    // The topic's clips are under the circles, off a phone's screen: go to them.
    requestAnimationFrame(() => list.current?.scrollIntoView({ block: 'start', behavior: 'smooth' }))
  }
  const since = sinceFor(when)
  // The topics tab draws every topic in these dates; the other tabs, the topic chosen.
  const dated = useReelsOverview(null, since)
  const narrowed = useReelsOverview(theme, since)
  const { data, isPending, isPlaceholderData, refetch } = tab === 'topics' ? dated : narrowed
  // Counts of the choice before are not shown under the new one.
  if (isPending || isPlaceholderData) return <PanelSkeleton className={DARK_LOADING} what="the towns" minHeight={320} />
  if (!data) return <LoadError className="!text-stone-200" what="the towns" onRetry={() => void refetch()} />
  const topic = theme ? (themeLabel(theme) ?? theme) : null
  const said = whenSaid(when)
  const about = [topic, said].filter(Boolean).join(', ')
  // " on Parks from the past 30 days": what an empty view, or a sentence about a narrowed one, adds.
  const narrowedTo = (on: string | null) => `${on ? ` on ${on}` : ''}${said ? ` from the ${said}` : ''}`
  const nothing = (on: string | null, place?: string) => (
    <p className="text-[15px] text-stone-200">
      {on || said || place ? `No clips${place ? ` in ${place}` : ''}${narrowedTo(on)}.` : 'No clips to show yet.'}
    </p>
  )
  if (data.total === 0) return nothing(tab === 'topics' ? null : topic)
  // Reels plays one choice at a time, and none of them is a date: a list narrowed further than that has no "Play all".
  const whole = !theme && !since
  const playTopic = theme && topic && !since && <PlayAll count={data.total} of={topic} onPress={() => onChoose({ kind: 'theme', value: theme })} />
  if (tab === 'officials') {
    const decided = data.towns.filter((t) => t.latest_meeting_id != null)
    return (
      <>
        <h3 className={title}>Whose officials?</h3>
        {decided.length > 0 ? (
          <>
            <p className="mb-3 mt-1 text-[13px] text-stone-300">Choose a place to see the officials from its newest meeting with a decision{narrowedTo(topic)}.</p>
            <TownList towns={decided} onTown={onTown} />
          </>
        ) : (
          <p className="mt-1 text-[15px] text-stone-200">No meetings with a decision{narrowedTo(topic)}.</p>
        )}
      </>
    )
  }
  if (tab === 'topics') {
    const themes = data.themes.flatMap((t) => {
      const label = themeLabel(t.theme)
      return label ? [{ theme: t.theme, label, count: t.moments }] : []
    })
    const open = themes.find((t) => t.theme === theme)
    // A topic chosen before may be one of the small ones: it is drawn too.
    const first = themes.slice(0, TOPICS)
    const drawn = every || (open && !first.includes(open)) ? themes : first
    return (
      <>
        <ThemeBubbles themes={drawn} total={data.themes.reduce((sum, t) => sum + t.moments, 0)} picked={open?.theme ?? null} onPick={pick} said={said} topics={themes.length} />
        {drawn.length < themes.length && (
          <button type="button" onClick={() => setEvery(true)} className={more}>
            Show all {themes.length} topics
          </button>
        )}
        {open ? (
          <>
            <div className="mb-2 mt-5 flex items-center justify-between gap-3">
              <h4 ref={list} className="scroll-mt-4 text-[15px] font-bold text-white">{open.label}: newest first</h4>
              {!since && <PlayAll count={open.count} of={open.label} onPress={() => onChoose({ kind: 'theme', value: open.theme })} />}
            </div>
            <ClipPages key={`${open.theme}|${since}`} theme={open.theme} since={since} label={`Clips on ${open.label}`} {...row} />
          </>
        ) : (
          theme ? <div className="mt-3 text-center">{nothing(topic)}</div> : <p className="mt-3 text-center text-[15px] text-stone-200">Press a topic to see its clips.</p>
        )}
      </>
    )
  }
  if (tab === 'timeline') {
    return (
      <>
        <div className="flex items-center justify-between gap-3">
          <h3 className={title}>{[topic ?? 'All meetings', said, moments(data.total)].filter(Boolean).join(' · ')}</h3>
          {playTopic}
        </div>
        <p className="mb-3 mt-1 text-[13px] text-stone-300">
          {whole ? 'The first clip of each meeting, newest meeting first, then their other clips.' : 'Newest meetings first.'}
        </p>
        <ClipPages key={`${theme}|${since}`} theme={theme ?? undefined} since={since} label={topic ? `Clips on ${topic}` : 'All meetings'} {...row} />
      </>
    )
  }
  const states = byState(data.towns)
  const open = states.find((s) => s.code === inState)
  // A state chosen before the topic or dates changed stays chosen, and says it has none.
  const inName = inState ? (open?.name ?? STATE_CODE_TO_NAME[inState] ?? inState) : null
  return (
    <>
      <TownsMap towns={data.towns} states={states} picked={open?.code ?? null} onPick={setInState} about={about} />
      <div className="mb-3 mt-4 flex flex-wrap items-center justify-between gap-x-3 gap-y-2">
        <h3 className={title} aria-live="polite">{inName ? `Places in ${inName}` : 'Choose a place'}</h3>
        <span className="flex flex-wrap items-center gap-2">
          <select
            aria-label="State"
            value={inState ?? ''}
            onChange={(e) => setInState(e.target.value || null)}
            data-testid="map-state-menu"
            className="min-h-[44px] rounded-lg border border-[#44524f] bg-[#16211f] px-3 text-[15px] font-semibold text-white"
          >
            <option value="">All states</option>
            {states.map((s) => <option key={s.code} value={s.code}>{s.name}</option>)}
            {inState && !open && <option value={inState}>{inName}</option>}
          </select>
          {open && whole && <PlayAll count={open.count} of={open.name} onPress={() => onChoose({ kind: 'state', value: open.code })} />}
          {!inState && playTopic}
        </span>
      </div>
      {inName && !open ? nothing(topic, inName) : (
        <TownList towns={open ? data.towns.filter((t) => t.state_code === open.code) : data.towns} onTown={onTown} onChoose={whole ? onChoose : undefined} />
      )}
    </>
  )
}
