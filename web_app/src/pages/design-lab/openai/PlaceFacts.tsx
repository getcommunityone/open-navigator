// "Facts about my place" in brief (#2115): four Census figures for the scope, each with its year and its parent area.
import { Link } from 'react-router-dom'
import { FIPS_OF_CODE, closestYear, findPlace, fmtMetric, labMetric, middleOfStates, placeShortName, tableOf, useManifest, usePlaceTrends, useStateTrends, valueOf, yearRanges, yearsWithValue } from './census'
import { SectionHead, Skeleton } from './parts'
import { scopeName, type Scope } from './scope'

const FACTS = ['median_household_income', 'median_home_value', 'median_gross_rent', 'total_population'].map(labMetric)

export default function PlaceFacts({ scope, explorerHref }: { scope: Scope; explorerHref: string }) {
  const fips = scope.stateCode ? FIPS_OF_CODE[scope.stateCode]! : null
  const man = useManifest()
  const st = useStateTrends()
  const pt = usePlaceTrends(scope.city ? fips : null)
  const years = st.data?.vintages ?? []
  const latest = years[years.length - 1] ?? null
  const place = findPlace(pt.data?.byGeoid, scope.city)
  const cityMissing = Boolean(scope.city && pt.data && !place)
  const pending = st.isPending || (scope.city && pt.isPending)
  const placeYears = place ? yearsWithValue(place.row, FACTS[0]!, pt.data?.vintages ?? []) : []
  const cityYear = place && latest ? closestYear(latest, placeYears) : null
  const who = place ? `${placeShortName(place.row.NAME)}, ${scope.stateCode}` : scope.stateName ?? 'United States'
  return (
    <section aria-labelledby="lo-facts-h">
      <SectionHead eyebrow="The numbers" title={scope.level === 'national' ? 'Facts about the typical state' : `Facts about ${who}`} id="lo-facts-h" />
      {st.isError ? (
        <p className="lo-empty">The Census figures couldn’t be loaded right now.</p>
      ) : pending || !latest ? (
        <div className="grid gap-3 md:grid-cols-4" aria-busy="true">
          {FACTS.map((m) => (
            <Skeleton key={m.slug} h={110} />
          ))}
        </div>
      ) : (
        <>
          {scope.level === 'national' && (
            <p className="m-0 mb-3 text-sm text-stone-600">
              These files are kept by state, so each figure is the middle state of the 50 and DC, not a national total. Pick a place for its own figures.
            </p>
          )}
          {cityMissing && <p className="lo-widened mb-3 w-fit">The Census files have no figures for {scope.city}, so these are for all of {scope.stateName}.</p>}
          {place && cityYear && cityYear !== latest && (
            <p className="m-0 mb-3 text-sm text-stone-600">
              City figures exist for {yearRanges(placeYears)}, so these show {cityYear}. State figures run to {latest}.
            </p>
          )}
          <dl className={`m-0 grid gap-3 sm:grid-cols-2 ${scope.level === 'national' ? 'lg:grid-cols-3' : 'lg:grid-cols-4'}`}>
            {(scope.level === 'national' ? FACTS.filter((m) => m.slug !== 'total_population') : FACTS).map((m) => {
              const y = place && cityYear ? cityYear : latest
              const v = place ? valueOf(place.row, m, y) : fips ? valueOf(st.data!.by_state?.[fips], m, y) : middleOfStates(st.data, m, y)
              const parentName = place ? scope.stateName! : fips ? 'middle of all states' : null
              const pv = place ? valueOf(st.data!.by_state?.[fips!], m, y) : fips ? middleOfStates(st.data, m, y) : null
              return (
                <div key={m.slug} className="lo-card p-4">
                  <dt className="text-sm font-semibold text-stone-700">{m.label}</dt>
                  <dd className="m-0 mt-1">
                    <span className="lo-count block text-2xl">{fmtMetric(m, v)}</span>
                    <span className="block text-xs text-stone-600">
                      {scope.level === 'national' && !place ? `Middle state, ${y}` : `${who}, ${y}`}
                    </span>
                    {parentName && pv != null && (
                      <span className="mt-1 block text-xs text-stone-600">
                        {parentName.charAt(0).toUpperCase() + parentName.slice(1)}: {fmtMetric(m, pv)}
                      </span>
                    )}
                  </dd>
                </div>
              )
            })}
          </dl>
          <p className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-2 text-xs text-stone-600">
            <span>
              Source: U.S. Census Bureau, American Community Survey (tables {FACTS.map((m) => tableOf(man.data, m)).filter(Boolean).join(', ')}). Dollar figures are not adjusted for inflation.
            </span>
            <Link className="lo-link text-sm font-semibold" to={explorerHref}>
              Compare {scope.level === 'national' ? 'states' : scopeName(scope)} with neighbors <span aria-hidden="true">→</span>
            </Link>
          </p>
        </>
      )}
    </section>
  )
}
