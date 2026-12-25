import { useQuery } from '@tanstack/react-query'
import { Link, useSearchParams } from 'react-router-dom'
import { fetchCrashStates, fetchCrashStreets, type CrashStates, type StreetCrashes, type StreetRoad } from '../../api/deadlyCrashes'
import { siteHref, type TopicSite } from '../../topicSites/topicSites'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import LoadError from '../loading/LoadError'
import PanelSkeleton from '../loading/PanelSkeleton'
import HowCalculated from '../stance/HowCalculated'

const LINK = 'text-teal-800 underline underline-offset-2'
const fmt = (n: number) => n.toLocaleString('en-US')
const people = (n: number) => `${fmt(n)} ${n === 1 ? 'person' : 'people'}`
const crashesWord = (n: number) => `${fmt(n)} deadly ${n === 1 ? 'crash' : 'crashes'}`

type Covered = Pick<CrashStates, 'first_year' | 'last_year' | 'provisional_year' | 'attribution'>

/** "from 2020 to 2024", or nothing when the record gives no years. */
const years = (d: Pick<CrashStates, 'first_year' | 'last_year'>) => (d.first_year && d.last_year ? (d.first_year === d.last_year ? ` in ${d.last_year}` : ` from ${d.first_year} to ${d.last_year}`) : '')

/** What the count is, and what it can't say, for the ⓘ. */
function basis(d: Covered): string {
  return [
    `Counted from ${d.attribution}: crashes on public roads where someone died within 30 days.`,
    'Crashes with no location in the record are left out, and so are crashes where no one died.',
    'These are counts, not a rate. A bigger place has more crashes, so they don’t show which place is safer.',
    d.provisional_year ? `The numbers for ${d.provisional_year} can still change.` : '',
  ].filter(Boolean).join(' ')
}

function Source({ d }: { d: { attribution: string; source_url: string } }) {
  return (
    <p className="mt-4 text-sm text-gray-600">
      Source: <a href={d.source_url} className={LINK}>{d.attribution}</a>
    </p>
  )
}

const TH = 'py-2 pr-4 text-left text-sm font-semibold text-gray-700'
const TD = 'py-2 pr-4 text-base text-gray-900'

/** How safe is it? The deadly crashes on record for the country or the state, then every state by name, never ranked. */
export function TopicSiteCrashes({ site, sectionId, stateCode }: { site: TopicSite; sectionId: string; stateCode: string | null | undefined }) {
  // The answer the crash map counts from, so the numbers match it.
  const q = useQuery({ queryKey: ['deadly-crashes', 'states'], queryFn: fetchCrashStates, staleTime: 30 * 60_000, retry: 1 })
  if (q.isPending) return <div className="mt-8"><PanelSkeleton what="the crash record" minHeight={320} /></div>
  if (q.isError) return <div className="mt-8"><LoadError what="the crash record" onRetry={() => void q.refetch()} /></div>
  const d = q.data
  if (!d.available || d.states.length === 0) return <p className="mt-8 text-base text-gray-700">No data available on deadly crashes yet.</p>
  const here = stateCode ? d.states.find((s) => s.state_code === stateCode) : d
  const where = stateCode ? (STATE_CODE_TO_NAME[stateCode] ?? stateCode) : 'the United States'
  const rows = d.states.map((s) => ({ ...s, name: STATE_CODE_TO_NAME[s.state_code] ?? s.state_code })).sort((a, b) => a.name.localeCompare(b.name))
  return (
    <div className="mt-8" data-testid="topic-site-crashes">
      <p className="text-xl font-bold text-gray-900">
        {here ? `${people(here.deaths)} died in ${crashesWord(here.crashes)} in ${where}${years(d)}.` : `The record maps no deadly crash in ${where}${years(d)}.`}{' '}
        <HowCalculated caption={{ method: basis(d), basis: '' }} />
      </p>
      <p className="mt-3 text-base text-gray-700">
        <Link to={siteHref(site.slug, 'map', { stateCode })} className={LINK}>See them on the map</Link>
        {' · '}
        <Link to={siteHref(site.slug, 'street', { stateCode })} className={LINK}>Look up a street</Link>
      </p>
      <h2 className="mt-10 text-xl font-bold text-gray-900">Every state</h2>
      <p className="mt-1 text-base text-gray-700">Counts, in order of name. They don’t show which state is safer.</p>
      <table className="mt-3 w-full max-w-xl border-collapse">
        <thead className="border-b border-gray-300">
          <tr>
            <th scope="col" className={TH}>State</th>
            <th scope="col" className={`${TH} text-right`}>Deadly crashes</th>
            <th scope="col" className={`${TH} text-right`}>People who died</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-gray-200">
          {rows.map((s) => (
            <tr key={s.state_code} className={s.state_code === stateCode ? 'bg-teal-50 font-semibold' : undefined}>
              <th scope="row" className={`${TD} text-left font-normal`}>
                <Link to={siteHref(site.slug, sectionId, { stateCode: s.state_code })} className={LINK}>{s.name}</Link>
              </th>
              <td className={`${TD} text-right tabular-nums`}>{fmt(s.crashes)}</td>
              <td className={`${TD} text-right tabular-nums`}>{fmt(s.deaths)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      <Source d={d} />
    </div>
  )
}

/** "March 2024", or the year alone when the record gives no month. */
export function crashWhen(c: { year: string; month?: number | null }): string {
  if (!c.month || c.month < 1 || c.month > 12) return c.year
  return `${new Date(Date.UTC(2000, c.month - 1, 1)).toLocaleDateString('en-US', { month: 'long', timeZone: 'UTC' })} ${c.year}`
}

function OneRoad({ road, city, back }: { road: StreetRoad; city: string; back: string }) {
  return (
    <section aria-label={road.road_name}>
      <p className="text-base"><Link to={back} className={LINK}>← Every street in {city}</Link></p>
      <h2 className="mt-4 text-xl font-bold text-gray-900">{road.road_name}</h2>
      <p className="mt-1 text-base text-gray-800">{people(road.deaths)} died in {crashesWord(road.crashes)}.</p>
      <ul className="mt-4 divide-y divide-gray-200 border-y border-gray-200">
        {road.items.map((c, i) => (
          <li key={i} className="py-3 text-base text-gray-900">
            <span className="font-semibold">{crashWhen(c)}</span>: {people(c.deaths)} died.
            {c.involved_nonmotorist && ' Someone outside a moving vehicle, such as walking or biking, was in the crash.'}
          </li>
        ))}
      </ul>
    </section>
  )
}

/** The town's roads, or the one in the address. Without its data fetching, so a test can read it. */
export function StreetsView({ d, road, hrefFor }: { d: StreetCrashes; road: string | null; hrefFor: (road: string | null) => string }) {
  const one = road ? d.roads.find((r) => r.road_name.toUpperCase() === road.toUpperCase()) : undefined
  if (one) return <><OneRoad road={one} city={d.city} back={hrefFor(null)} /><Source d={d} /></>
  return (
    <>
      <p className="text-xl font-bold text-gray-900">
        {d.crashes > 0 ? `${people(d.deaths)} died in ${crashesWord(d.crashes)} in ${d.city}${years(d as Covered)}.` : `The record maps no deadly crash in ${d.city}${years(d as Covered)}.`}{' '}
        <HowCalculated caption={{ method: basis(d as Covered), basis: '' }} />
      </p>
      {road && <p className="mt-3 text-base text-gray-700">We have no deadly crash on record for {road} in {d.city}.</p>}
      {d.roads.length > 0 && (
        <>
          <h2 className="mt-8 text-xl font-bold text-gray-900">Choose a street</h2>
          <p className="mt-1 text-base text-gray-700">Named as the federal record writes them.</p>
          <ul className="mt-3 divide-y divide-gray-200 border-y border-gray-200" data-testid="topic-site-streets">
            {d.roads.map((r) => (
              <li key={r.road_name}>
                <Link to={hrefFor(r.road_name)} className="flex min-h-[44px] items-center justify-between gap-4 py-2 text-base text-teal-800">
                  <span className="underline underline-offset-2">{r.road_name}</span>
                  <span className="shrink-0 text-gray-700">{crashesWord(r.crashes)}</span>
                </Link>
              </li>
            ))}
          </ul>
        </>
      )}
      {d.unnamed_crashes > 0 && <p className="mt-3 text-base text-gray-700">{crashesWord(d.unnamed_crashes)} here {d.unnamed_crashes === 1 ? 'has' : 'have'} no street name in the record.</p>}
      <Source d={d} />
    </>
  )
}

/** One street: a town's deadly crashes by road, then one road's crashes (`?road=`). */
export function TopicSiteStreets({ stateCode, city }: { stateCode: string; city: string }) {
  const [sp] = useSearchParams()
  const q = useQuery({ queryKey: ['traffic-safety', 'streets', stateCode, city], queryFn: () => fetchCrashStreets(stateCode, city), staleTime: 30 * 60_000, retry: 1 })
  const hrefFor = (road: string | null) => {
    const p = new URLSearchParams(sp)
    if (road) p.set('road', road)
    else p.delete('road')
    return `?${p.toString()}`
  }
  return (
    <div className="mt-8" data-testid="topic-site-street">
      {q.isPending && <PanelSkeleton what="the crash record" minHeight={320} />}
      {q.isError && <LoadError what="the crash record" onRetry={() => void q.refetch()} />}
      {q.data && !q.data.available && <p className="text-base text-gray-700">No data available on deadly crashes yet.</p>}
      {q.data?.available && <StreetsView d={q.data} road={sp.get('road')} hrefFor={hrefFor} />}
    </div>
  )
}
