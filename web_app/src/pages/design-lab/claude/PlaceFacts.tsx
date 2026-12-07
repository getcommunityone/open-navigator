// A short "facts about your place" card: three Census measures for the scope, each with its year, rank and parent.
import { Link } from 'react-router-dom'
import { STATE_FIPS_TO_CODE } from '../../../utils/stateFips'
import { STATE_PEER_FIPS, closestYear, formatValue, labMetrics, median, normPlace, ordinal, rankOf, seriesOf, useManifest, usePlaceTrends, useStateTrends, yearRuns, type LabMetric } from './census'
import { LAB } from './ui'
import { scopeQuery, type LabScope } from './scope'

const FIPS_OF: Record<string, string> = Object.fromEntries(Object.entries(STATE_FIPS_TO_CODE).map(([f, c]) => [c, f]))
const SHOWN = ['median_household_income', 'median_home_value', 'median_gross_rent']

interface Fact {
  m: LabMetric
  value: number | null
  year: string | null
  rank: string | null
  vs: string | null
}

export default function PlaceFacts({ scope, headingLevel = 2 }: { scope: LabScope; headingLevel?: 2 | 3 }) {
  const manifest = useManifest()
  const trends = useStateTrends()
  const fips = scope.stateCode ? (FIPS_OF[scope.stateCode] ?? null) : null
  const places = usePlaceTrends(scope.city ? fips : null)
  const H = headingLevel === 2 ? 'h2' : 'h3'
  const metrics = labMetrics(manifest.data).filter((m) => SHOWN.includes(m.slug))
  const latest = trends.data?.vintages[trends.data.vintages.length - 1] ?? null
  const pending = manifest.isPending || trends.isPending || (scope.city && places.isPending)
  const error = manifest.isError || trends.isError

  const placeRow = scope.city && places.data ? Object.values(places.data.byGeoid).filter((r) => normPlace(r.NAME) === normPlace(scope.city!)).sort((a, b) => (/ CDP,/.test(a.NAME) ? 1 : 0) - (/ CDP,/.test(b.NAME) ? 1 : 0))[0] : undefined
  const level = scope.city && placeRow ? 'city' : scope.stateCode ? 'state' : 'national'
  // While the city's figures load, the heading already names the city asked for, so it doesn't flip from the state.
  const shownName = scope.city && (level === 'city' || places.isPending) ? scope.city : level === 'state' ? scope.stateName! : 'the United States'
  let yearNote: string | null = null

  const facts: Fact[] =
    trends.data && latest
      ? metrics.map((m) => {
          const statePeers = STATE_PEER_FIPS.map((fp) => ({ id: fp, name: fp, value: seriesOf(trends.data!.by_state[fp], m)[latest] ?? null }))
          const mid = median(statePeers.map((p) => p.value).filter((v): v is number => v != null))
          if (level === 'national') return { m, value: mid, year: latest, rank: null, vs: null }
          const stateSeries = seriesOf(trends.data!.by_state[fips!], m)
          if (level === 'state') {
            const r = rankOf(statePeers, fips!)
            const v = stateSeries[latest] ?? null
            const pct = v != null && mid ? ((v - mid) / mid) * 100 : null
            return { m, value: v, year: latest, rank: r ? `${ordinal(r.rank)} of ${r.of} states, counting DC` : null, vs: pct == null ? null : `${Math.abs(pct).toFixed(0)}% ${pct >= 0 ? 'above' : 'below'} the middle of all states` }
          }
          const s = seriesOf(placeRow, m)
          const y = closestYear(s, latest)
          if (y && y !== latest) yearNote = `City figures exist for ${yearRuns(Object.keys(s).filter((k) => s[k] != null))}, so these show ${y}.`
          const peers = Object.values(places.data!.byGeoid).map((r) => ({ id: r.GEOID, name: r.NAME, value: y ? (seriesOf(r, m)[y] ?? null) : null }))
          const r = y ? rankOf(peers, placeRow!.GEOID) : null
          const parent = y ? (stateSeries[y] ?? null) : null
          const v = y ? (s[y] ?? null) : null
          const pct = v != null && parent ? ((v - parent) / parent) * 100 : null
          return { m, value: v, year: y, rank: r ? `${ordinal(r.rank)} of ${r.of.toLocaleString('en-US')} places in ${scope.stateName}` : null, vs: pct == null ? null : `${Math.abs(pct).toFixed(0)}% ${pct >= 0 ? 'above' : 'below'} ${scope.stateName}` }
        })
      : []

  return (
    <section className="c1-facts-card" aria-labelledby="facts-h">
      <div className="c1-section-head">
        <H id="facts-h" className="c1-h2">
          Facts about {shownName}
        </H>
        <p className="c1-section-sub">From the U.S. Census Bureau’s American Community Survey</p>
      </div>
      {scope.city && !pending && !placeRow ? <p className="c1-fig-scope is-wider">The Census has no city or town named {scope.city}, so these are for all of {scope.stateName}.</p> : null}
      {yearNote ? <p className="c1-fig-scope is-wider">{yearNote}</p> : null}
      {level === 'national' && !pending ? <p className="c1-note">Middle of the 50 states and DC; there is no single national figure in these files.</p> : null}
      {error ? (
        <p className="c1-empty">Census figures couldn’t be loaded right now.</p>
      ) : pending ? (
        <div className="c1-skel" aria-hidden="true">
          <span />
          <span />
        </div>
      ) : (
        <ul className="c1-fact-tiles">
          {facts.map((x) => (
            <li key={x.m.slug}>
              <p className="c1-fact-label">
                {x.m.label}, {x.year}
              </p>
              <p className="c1-fact-value">{formatValue(x.value, x.m.format)}</p>
              {x.rank ? <p className="c1-fact-sub">{x.rank}</p> : null}
              {x.vs ? <p className="c1-fact-sub">{x.vs}</p> : null}
            </li>
          ))}
        </ul>
      )}
      <Link className="c1-story-more" to={`${LAB}/map${scopeQuery(scope, { view: 'numbers' })}`}>
        Explore every measure, county by county <span aria-hidden="true">→</span>
      </Link>
    </section>
  )
}
