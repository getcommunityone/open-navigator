// What our maps hold around the reader (#5864, owner 2026-12-30): how many of each kind, then one kind on a map and in a list. They
// zoom out from their neighborhood to their ZIP code and town. The area goes in the request's body alone: never in the address,
// storage, analytics or a log, and the page never prints it.
import { lazy, Suspense, useEffect, useRef, useState, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import api from '../../lib/api'
import {
  areaWords, cardWords, credits, groupDetail, groupsAt, headline, levelLabel, mapNote, maybeWords, monthOf, nearestWords, noneWords, placed, rowsOf, sinceChoices,
  type Area, type Group, type Kind, type Level, type MyBlock, type MyBlockItem, type MyBlockLevel, type Row,
} from '../../utils/aroundYou'
import type { Home } from '../../utils/savedHome'
import ChartFrame from '../chart/ChartFrame'
import PanelSkeleton from '../loading/PanelSkeleton'
import HowCalculated from '../stance/HowCalculated'
import { HOME } from './foundColors'

const AroundMap = lazy(() => import('./AroundMap'))

const MOST = 500
const FIRST = 8
const MORE = 50
const STALE = 10 * 60_000
const FOCUS = 'focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-teal-700'
const pill = (on: boolean) =>
  `inline-flex min-h-[44px] items-center rounded-full border px-4 text-[15px] font-semibold ${FOCUS} ${on ? 'border-teal-700 bg-teal-700 text-white' : 'border-stone-300 bg-white text-stone-800 hover:bg-teal-50'}`
const link = `inline-flex min-h-[44px] items-center font-semibold text-teal-800 underline ${FOCUS}`

interface Ask {
  level?: Level
  kinds?: readonly Kind[]
  since?: string | null
  limit: number
  countsAllLevels?: boolean
}

// eslint-disable-next-line react-refresh/only-export-components
export const ask = (area: Area, { level, kinds, since, limit, countsAllLevels }: Ask) => ({
  // In memory only, and apart for each area: one reader's answer is never shown under another's.
  queryKey: ['my-block', area.block ?? '', area.block_group ?? '', area.zip ?? '', area.place ?? '', level ?? '', kinds?.join() ?? '', since ?? '', limit, countsAllLevels ?? true] as const,
  queryFn: async () => (await api.post<MyBlock>('/my-block', {
    ...area,
    ...(level && { level }),
    ...(kinds && { kinds }),
    ...(since && { since }),
    limit,
    ...(countsAllLevels === false && { counts_all_levels: false }),
  })).data,
  staleTime: STALE,
  retry: 1,
})

function Item({ row }: { row: Row }) {
  return (
    <li className="border-t border-stone-200 py-2">
      <p className="m-0 text-[15px] font-semibold text-stone-900">
        {row.organization ? <Link to={`/organizations/${encodeURIComponent(row.organization)}`} className={link}>{row.name}</Link> : row.name}
      </p>
      {row.detail && <p className="m-0 text-sm text-stone-600">{row.detail}</p>}
      {row.link && <a href={row.link.href} target="_blank" rel="noopener noreferrer" className={`${link} text-sm`} aria-label={`${row.link.words}: ${row.name}`}>{row.link.words}</a>}
    </li>
  )
}

/** One kind: its count as the title, the map, and the list under it. `at` is the list's own answer, so the title counts it. */
export function PickedView({ at, group, where, years, newest, items, pending, failed, controls, home = null }: {
  /** Null until the list is read. */
  at: MyBlockLevel | null
  group: Group
  where: string
  /** The time a crash count is about: "2020 to 2024". */
  years: string | null
  newest?: string
  items: readonly MyBlockItem[]
  pending: boolean
  failed: boolean
  controls?: ReactNode
  home?: Home | null
}) {
  const [most, setMost] = useState(FIRST)
  const count = at ? group.kinds.reduce((a, k) => a + (at.counts?.[k] ?? 0), 0) : 0
  const rows = placed(items)
  const note = at && count > 0 ? mapNote(group, at, count, items) : null
  const detail = at && count > 0 ? groupDetail(group, at) : null
  const nearest = at && count > 0 ? nearestWords(items, count, home) : null
  const legend = [
    ...(home ? [{ key: 'home', label: 'Your home', color: HOME, shape: 'dot' as const }] : []),
    ...(rows.some((r) => r.lines.length === 0) ? [{ key: 'one', label: `One ${group.id === 'biking' ? 'bike rack' : group.one}; a number is that many close together`, color: group.color, shape: 'dot' as const }] : []),
    ...(rows.some((r) => r.lines.length > 0) ? [{ key: 'line', label: 'A bike path or lane', color: group.color, shape: 'line' as const }] : []),
  ]
  const list = rowsOf(items, group, items.length >= count, home)
  const title = <>{at ? headline(group, count, at, where, years) : `${group.label} ${where}`}{'\u00a0'}<HowCalculated caption={{ basis: group.how }} /></>
  const words = (nearest || detail) && (
    <>
      {nearest && <p className="m-0 mb-2 text-base font-semibold text-stone-900" data-testid="around-nearest">{nearest}</p>}
      {detail && <p className="m-0 mb-2 text-base text-stone-800" data-testid="around-detail">{detail}</p>}
    </>
  )
  return (
    <>
      {rows.length > 0 ? (
        <ChartFrame title={title} titleAs="h3" titleClassName="!text-lg" legend={legend} legendClassName="!text-[13px]" controls={controls} source={credits(items) ?? undefined}>
          {words}
          <Suspense fallback={<PanelSkeleton what="the map" minHeight={300} />}>
            <AroundMap home={home} rows={rows} color={group.color} many={group.many} label={`Map of ${group.many} ${where}`} />
          </Suspense>
        </ChartFrame>
      ) : (
        <>
          <div className="mb-2 flex flex-wrap items-center justify-between gap-3">
            <h3 className="m-0 text-lg font-semibold leading-snug text-stone-900">{title}</h3>
            {controls}
          </div>
          {words}
        </>
      )}
      {newest && <p className="m-0 mt-2 text-sm text-stone-700" data-testid="around-newest">The newest crash we have on record is from {monthOf(newest)}, so later ones are not here yet.</p>}
      {pending ? (
        <PanelSkeleton what={`the ${group.many}`} minHeight={300} />
      ) : failed ? (
        <p role="alert" className="m-0 text-[15px] text-stone-800">The list could not be loaded right now.</p>
      ) : (
        <>
          {note && <p className="m-0 mt-2 text-sm text-stone-700" data-testid="around-note">{note}</p>}
          <ul className="m-0 mt-2 list-none p-0" data-testid="around-list">{list.slice(0, most).map((r) => <Item key={r.id} row={r} />)}</ul>
          {list.length > most && (
            <button type="button" className={`${link} border-0 bg-transparent p-0`} onClick={() => setMost(most + MORE)}>
              Show {Math.min(MORE, list.length - most)} more
            </button>
          )}
          {rows.length === 0 && credits(items) && <p className="m-0 mt-1 text-xs text-stone-600">{credits(items)}</p>}
        </>
      )}
    </>
  )
}

interface AroundProps {
  area: Area
  town?: string | null
  heading?: string
  /** The reader's home, when they gave an address or saved one. It is sent nowhere: this page measures from it. */
  home?: Home | null
}

/** Another area is another reader's page: nothing of the last one, not even while the new one loads. */
export default function AroundYou(props: AroundProps) {
  const { block, block_group, zip, place } = props.area
  return <Around key={[block, block_group, zip, place].join('|')} {...props} />
}

export interface Picks {
  level: Level | null
  group: string | null
  since: string | null
}

/** What the reader's picks come to for this answer: the level on screen, and the kind on the map. */
// eslint-disable-next-line react-refresh/only-export-components
export function settle(data: MyBlock | undefined, picks: Picks) {
  const level = picks.level ?? data?.level ?? data?.levels?.[0]?.level ?? null
  const groups = data && groupsAt(data, data.levels?.find((l) => l.level === level))
  // A kind picked at one level stays at the next while it has any there; with none, the first kind that has.
  const group = groups?.here.find((x) => x.group.id === picks.group)?.group ?? groups?.here[0]?.group
  return { level, groups, group, since: group?.id === 'crashes' ? picks.since : null }
}

function Around({ area, town, heading = 'What is around you', home = null }: AroundProps) {
  const [picks, setPicks] = useState<Picks>({ level: null, group: null, since: null })
  // The counts at every level, of all years: one request, no items fetched. The time picked is the list's alone.
  const counts = useQuery(ask(area, { limit: 0 }))
  const { level, group, since } = settle(counts.data, picks)
  const list = useQuery({ ...ask(area, { level: level ?? undefined, kinds: group?.kinds, since, limit: MOST, countsAllLevels: false }), enabled: Boolean(group && level) })
  return (
    <AroundView
      home={home} heading={heading} town={town} mainZip={!area.zip} picks={picks} onPick={(next) => setPicks({ ...picks, ...next })}
      data={counts.data} pending={counts.isPending} failed={counts.isError} onRetry={() => void counts.refetch()}
      list={list.data} listPending={list.isPending} listFailed={list.isError}
    />
  )
}

/** The drawing, apart from its requests, so it is tested without them. */
export function AroundView({ heading, town, mainZip = false, picks, onPick, data, pending, failed, onRetry, list, listPending, listFailed, home = null }: {
  heading: string
  town?: string | null
  /** The ZIP code is worked out, not the reader's own words. */
  mainZip?: boolean
  picks: Picks
  onPick: (next: Partial<Picks>) => void
  data: MyBlock | undefined
  pending: boolean
  failed: boolean
  onRetry: () => void
  /** The kind picked, at the level and time picked. */
  list: MyBlock | undefined
  listPending: boolean
  listFailed: boolean
  home?: Home | null
}) {
  const { level, groups, group, since } = settle(data, picks)
  // On a phone the map is under all the kinds: a press brings it into view, also of the kind already picked.
  const shown = useRef<HTMLDivElement>(null)
  const [presses, setPresses] = useState(0)
  useEffect(() => {
    if (presses === 0 || !window.matchMedia('(max-width: 639px)').matches) return
    shown.current?.scrollIntoView({ block: 'start', behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' })
  }, [presses])
  const levels = data?.levels ?? []
  const at = levels.find((l) => l.level === level)
  const where = level ? areaWords(level, town, mainZip) : ''
  const times = sinceChoices(data?.oldest?.crash, data?.newest?.crash)
  const allYears = times[0]?.label ?? null
  const years = times.find((t) => t.since === since)?.label ?? null
  // A kind the list couldn't read comes back with no items and its name: that is a failure, not none.
  const unread = listFailed || Boolean(group && list?.unavailable?.some((k) => group.kinds.includes(k)))
  const when = times.length > 1 && (
    <label className="flex items-center gap-2 text-sm font-semibold text-stone-800">
      When
      <select value={since ?? ''} onChange={(e) => onPick({ group: 'crashes', since: e.target.value || null })} data-testid="around-when" className={`min-h-[44px] rounded-lg border border-stone-400 bg-white px-3 text-base font-normal text-stone-900 ${FOCUS}`}>
        {times.map((t) => <option key={t.label} value={t.since ?? ''}>{t.label}</option>)}
      </select>
    </label>
  )
  return (
    <section aria-labelledby="around-h" className="rounded-2xl border border-stone-200 bg-white p-4" data-testid="around-you">
      <h2 id="around-h" className="m-0 font-display text-xl font-bold leading-tight text-stone-900">{heading}</h2>
      {pending ? (
        <PanelSkeleton what="what is around you" minHeight={420} />
      ) : failed || !data || !groups || !level ? (
        <p role="alert" className="m-0 mt-2 text-[15px] text-stone-800">
          What is around you can’t be loaded right now.{' '}
          <button type="button" className={`${link} border-0 bg-transparent p-0`} onClick={onRetry}>Try again</button>
        </p>
      ) : (
        <>
          {levels.length > 1 && <div role="group" aria-label="How far to look" className="mt-3 flex flex-wrap gap-2" data-testid="around-levels">
            {levels.map((l) => (
              <button key={l.level} type="button" aria-pressed={l.level === level} onClick={() => onPick({ level: l.level })} className={pill(l.level === level)}>{levelLabel(l.level, town)}</button>
            ))}
          </div>}
          {groups.here.length === 0 ? groups.unread.length === 0 && (
            <p role="status" className="m-0 mt-3 text-[15px] text-stone-800" data-testid="around-none">Our maps have nothing on record {where} yet.{level !== levels[levels.length - 1]?.level && ' Try a wider area.'}</p>
          ) : (
            <ul aria-label={`What is ${where}`} className="m-0 mt-3 grid list-none grid-cols-2 gap-2 p-0 min-[640px]:grid-cols-3" data-testid="around-kinds">
              {groups.here.map(({ group: k, count }) => ({ k, words: cardWords(k, count, at, allYears) })).map(({ k, words }) => (
                <li key={k.id} className="min-w-0">
                  <button type="button" aria-pressed={k.id === group?.id} onClick={() => { onPick({ group: k.id, since: null }); setPresses(presses + 1) }} className={`flex h-full min-h-[60px] w-full flex-col items-start justify-center rounded-xl border px-3 py-2 text-left ${FOCUS} ${k.id === group?.id ? 'border-teal-700 bg-teal-50 ring-1 ring-teal-700' : 'border-stone-300 bg-white hover:bg-teal-50'}`}>
                    <span className="text-xl font-bold leading-tight text-stone-900">{words.number}</span>
                    <span className="text-sm leading-tight text-stone-700">{words.label}</span>
                  </button>
                </li>
              ))}
            </ul>
          )}
          <div className="mt-2 space-y-1 text-sm text-stone-600">
            {noneWords(groups.none, where) && <p className="m-0" data-testid="around-missing">{noneWords(groups.none, where)}</p>}
            {groups.maybe.map((m) => <p key={m.group.id} className="m-0">{maybeWords(m)}</p>)}
            {groups.widerOnly.length > 0 && <p className="m-0">Nonprofits are known by ZIP code and town only. Pick a wider area to see them.</p>}
            {groups.unread.length > 0 && <p role="alert" className="m-0">Could not be loaded right now: {groups.unread.map((x) => x.label.toLowerCase()).join(', ')}.</p>}
          </div>
          <div ref={shown} className="mt-4 scroll-mt-20">
            {group && (
              <PickedView
                key={`${group.id}-${level}-${since ?? ''}`} home={home}
                at={unread ? null : list?.levels?.find((l) => l.level === level) ?? null} group={group} where={where} years={group.id === 'crashes' ? years : null}
                newest={group.id === 'crashes' ? data.newest?.crash : undefined} items={unread ? [] : list?.items ?? []} pending={listPending} failed={unread} controls={group.id === 'crashes' ? when : undefined}
              />
            )}
          </div>
        </>
      )}
    </section>
  )
}
