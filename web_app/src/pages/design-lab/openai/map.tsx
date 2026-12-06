// Concept B, Map first (#2115): "What's being decided" (the live stance map) and "Facts about my place" (the place explorer).
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { fetchTopicPlaces, fetchTopicStates } from '../../../api/topics'
import Shell from './Shell'
import StanceMap from './StanceMap'
import PlaceExplorer from './PlaceExplorer'
import { AddressSearch, Marked, ScopeChip, SectionHead, Skeleton, TopicPills } from './parts'
import { scopeName, scopeQuery, useLabScope, type Scope } from './scope'
import { storyDef, useDecisionList, type StoryDef } from './data'
import { useStoryFigures } from './figures'
import { StoryCard, TakePart, UpcomingMeetings } from './sections'
import { fmtDate, plural } from './text'

const MAP_SLUG: Record<string, string> = { 'data-centers': 'data-centers', flock: 'license-plate-readers' }
const CITY_TYPES = new Set(['city', 'town', 'village', 'municipality', 'place', 'borough', 'township'])

export default function MapConcept() {
  const { scope, setScope, sp, setSp } = useLabScope()
  const view = sp.get('view') === 'numbers' ? 'numbers' : 'decided'
  const topicKey = storyDef(sp.get('topic'))?.key ?? 'data-centers'
  const def = storyDef(topicKey)!
  const mapSlug = def.kind === 'topic' ? (MAP_SLUG[def.key] ?? def.key) : null
  const figures = useStoryFigures(scope)
  const setParam = (patch: Record<string, string | null>) =>
    setSp(
      (prev) => {
        const n = new URLSearchParams(prev)
        for (const [k, v] of Object.entries(patch)) {
          if (v) n.set(k, v)
          else n.delete(k)
        }
        return n
      },
      { preventScrollReset: true },
    )
  const viewHref = (v: 'decided' | 'numbers') => `/design-lab/openai/map${scopeQuery(scope, { view: v === 'numbers' ? 'numbers' : null, topic: v === 'decided' && topicKey !== 'data-centers' ? topicKey : null })}`
  const numbersHref = viewHref('numbers')
  const place = scope.level === 'national' ? 'the United States' : scopeName(scope)
  return (
    <Shell concept="map" scope={scope} title="Map first">
      <section className="border-b border-stone-200 bg-white">
        <div className="lo-wrap grid gap-6 py-8 lg:grid-cols-[minmax(0,1fr)_420px] lg:items-end">
          <div>
            <p className="lo-eyebrow m-0">Explore by place</p>
            <h1 className="lo-display m-0 mt-1 text-4xl font-bold leading-tight md:text-5xl">See what’s being decided, and the facts, for {place}</h1>
            <div className="mt-4 flex flex-wrap items-center gap-3">
              <ScopeChip scope={scope} onChange={(s, c) => setScope(s, c)} />
            </div>
          </div>
          <AddressSearch onFound={(p) => setScope(p.stateCode, p.city)} />
        </div>
        <div className="lo-wrap pb-4">
          <nav aria-label="Map views" className="lo-seg">
            <Link to={viewHref('decided')} aria-current={view === 'decided' ? 'page' : undefined}>
              What’s being decided
            </Link>
            <Link to={viewHref('numbers')} aria-current={view === 'numbers' ? 'page' : undefined}>
              Facts about my place
            </Link>
          </nav>
        </div>
      </section>

      <div className="lo-wrap mt-8 grid gap-12">
        {view === 'decided' ? (
          <section aria-labelledby="lo-decided-h" className="grid gap-4">
            <TopicPills active={topicKey} onPick={(k) => setParam({ topic: k === 'data-centers' ? null : k, proposition: null })} label="Map topic" />
            <SectionHead
              eyebrow="Public comment, read from meeting transcripts"
              title={def.kind === 'topic' ? `Where ${def.noun} came up` : `${def.title}: decisions on record`}
              id="lo-decided-h"
            />
            {mapSlug ? (
              <div className="lo-card p-4">
                <StanceMap
                  key={mapSlug}
                  topic={mapSlug}
                  stateCode={scope.stateCode}
                  city={scope.city}
                  hrefForState={(code) => `/design-lab/openai/map?state=${encodeURIComponent(code)}${topicKey !== 'data-centers' ? `&topic=${topicKey}` : ''}`}
                  onPickState={(code) => setScope(code, null)}
                  onPickCity={(c) => setScope(scope.stateCode, c)}
                  aside={<PlaceCards def={def} scope={scope} onPick={(st, c) => setScope(st, c)} />}
                />
              </div>
            ) : (
              <DecisionsPanel def={def} scope={scope} />
            )}
          </section>
        ) : (
          <section aria-label="Facts about my place">
            <PlaceExplorer meetingsHref={(st, c) => `/design-lab/openai/map${scopeQuery({ level: c ? 'city' : 'state', stateCode: st, stateName: null, city: c })}`} />
          </section>
        )}

        <section aria-labelledby="lo-stories-h">
          <SectionHead eyebrow="Stories" title={`On the record ${figures.some((f) => f.shown.level !== scope.level) ? 'near' : 'for'} ${place}`} id="lo-stories-h" />
          <div className="grid gap-4 md:grid-cols-2">
            {figures.map((f) => (
              <StoryCard key={f.def.key} f={f} />
            ))}
          </div>
        </section>
        <UpcomingMeetings scope={scope} />
        <TakePart scope={scope} numbersHref={numbersHref} />
      </div>
    </Shell>
  )
}

/** Location cards beside the map: the states (or the state's towns) with the most meetings on the topic. */
function PlaceCards({ def, scope, onPick }: { def: StoryDef; scope: Scope; onPick: (stateCode: string, city: string | null) => void }) {
  const states = useQuery({
    queryKey: ['lab-openai', 'topic-states', def.topicId],
    queryFn: () => fetchTopicStates(def.topicId!, { quotes_per_state: 1 }),
    enabled: !scope.stateCode,
    staleTime: 5 * 60_000,
  })
  const places = useQuery({
    queryKey: ['lab-openai', 'topic-places', def.topicId, scope.stateCode],
    queryFn: () => fetchTopicPlaces(def.topicId!, scope.stateCode!),
    enabled: Boolean(scope.stateCode),
    staleTime: 5 * 60_000,
  })
  const cards = scope.stateCode
    ? (places.data?.by_place ?? [])
        .filter((p) => p.jurisdiction_name && CITY_TYPES.has((p.jurisdiction_type ?? '').toLowerCase()))
        .sort((a, b) => b.meetings - a.meetings)
        .slice(0, 8)
        .map((p) => ({ key: p.jurisdiction_id, name: p.jurisdiction_name!, meetings: p.meetings, st: scope.stateCode!, city: p.jurisdiction_name! }))
    : (states.data?.states ?? [])
        .filter((s) => s.meetings > 0)
        .sort((a, b) => b.meetings - a.meetings)
        .slice(0, 8)
        .map((s) => ({ key: s.state_code, name: s.state ?? s.state_code, meetings: s.meetings, st: s.state_code, city: null }))
  const pending = scope.stateCode ? places.isPending : states.isPending
  const heading = scope.stateCode ? `Towns in ${scope.stateName} with the most meetings on ${def.noun}` : `States with the most meetings on ${def.noun}`
  return (
    <div className="border-t border-stone-200 pt-3">
      <h3 className="m-0 text-base font-bold">{heading}</h3>
      <p className="m-0 mt-1 text-xs text-stone-600">Each count is that place’s own. Pick one to narrow the page to it.</p>
      {pending ? (
        <Skeleton h={160} className="mt-3" />
      ) : cards.length === 0 ? (
        <p className="lo-empty mt-3">No town in {scope.stateName ?? 'the record'} has a meeting on {def.noun} we can place yet.</p>
      ) : (
        <ol className="m-0 mt-2 grid list-none gap-1 p-0 sm:grid-cols-2 lg:grid-cols-1">
          {cards.map((c, i) => {
            const current = Boolean(scope.city && c.city?.toLowerCase() === scope.city.toLowerCase())
            return (
              <li key={c.key}>
                <button type="button" onClick={() => onPick(c.st, c.city)} aria-current={current ? 'true' : undefined} className="lo-rank-row">
                  <span className="lo-mono text-sm text-stone-600">{i + 1}</span>
                  <span className="min-w-0 truncate text-sm font-semibold text-stone-900">
                    {c.name}
                    {current ? <span className="lo-sr"> (you’re viewing this place)</span> : null}
                  </span>
                  <span className="lo-mono text-sm">{plural(c.meetings, 'meeting')}</span>
                </button>
              </li>
            )
          })}
        </ol>
      )}
    </div>
  )
}

/** Taxes and healthcare have no stance map: their decisions, with the matched words, instead. */
function DecisionsPanel({ def, scope }: { def: StoryDef; scope: Scope }) {
  const d = useDecisionList(def.query!, scope)
  return (
    <div className="lo-card p-5">
      <p className="m-0 text-sm text-stone-700">
        There’s no stance map for {def.noun} yet: meetings on it haven’t been read for public comment. These are the decision records that mention it.
      </p>
      {d.status === 'loading' ? (
        <Skeleton h={160} className="mt-3" />
      ) : d.status === 'error' ? (
        <p className="lo-empty mt-3">These records aren’t available right now.</p>
      ) : d.rows.length === 0 ? (
        <p className="lo-empty mt-3">No decision record mentions {def.noun} in {scopeName(d.shown)} yet.</p>
      ) : (
        <>
          <p className="m-0 mt-3 text-sm text-stone-600">
            {d.total != null ? `${plural(d.total, 'decision')} on record for ${d.shown.level === 'national' ? 'the nation' : scopeName(d.shown)}` : ''}
            {d.askedTotal != null && scope.city ? `. ${scope.city} has ${plural(d.askedTotal, 'decision')}, too few to show alone, so this counts all of ${d.shown.stateName}` : ''}.
          </p>
          <ol className="m-0 mt-2 grid list-none gap-0 p-0 md:grid-cols-2 md:gap-x-6">
            {d.rows.slice(0, 6).map((r) => (
              <li key={r.href} className="border-t border-stone-200 py-3">
                <p className="m-0 text-sm text-stone-600">
                  {r.place}
                  {r.date ? ` · ${fmtDate(r.date, true)}` : ''}
                </p>
                <p className="m-0 mt-1 text-sm text-stone-800">
                  <Marked text={r.snippet} />
                </p>
                <Link className="lo-cite mt-2" to={r.href}>
                  Decision record <span aria-hidden="true">→</span>
                </Link>
              </li>
            ))}
          </ol>
        </>
      )}
    </div>
  )
}

