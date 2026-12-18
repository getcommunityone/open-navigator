import { lazy, Suspense, type ReactNode } from 'react'
import type { RuleArea, RulePlace } from '../../api/rentalRules'
import ChartFrame, { type LegendItem } from '../chart/ChartFrame'
import { safeUrl } from '../../api/homelessResources'
import { shortDay } from '../../lib/ruleAreaPopup'
import AskCity from '../actions/AskCity'
import HowCalculated from './HowCalculated'
import { RENTALS_SLUG } from './mapLayer'
import { ruleColor } from './ruleColors'

const RulesAreaMap = lazy(() => import('./RulesAreaMap'))

const DATE = new Intl.DateTimeFormat('en-US', { dateStyle: 'long', timeZone: 'UTC' })
const day = (iso: string) => DATE.format(new Date(`${iso}T00:00:00Z`))

/** One row per kind of area drawn, strictest first: where it is and what it allows, in the colour the map draws it. */
export function ruleKey(places: readonly RulePlace[]): LegendItem[] {
  const rows = new Map<string, LegendItem>()
  for (const p of places)
    for (const a of p.areas) {
      const key = `${p.jurisdiction_id}:${a.area_kind}`
      if (a.geometry && !rows.has(key)) rows.set(key, { key, label: `${places.length > 1 ? `${p.jurisdiction_name}, ` : ''}${a.area_label}: ${lowerFirst(a.rule_label)}${a.license_cap != null ? `, ${a.license_cap.toLocaleString('en-US')}-license cap` : ''}`, color: ruleColor(a.palette_key) })
    }
  return [...rows.values()]
}

const lowerFirst = (s: string) => s.charAt(0).toLowerCase() + s.slice(1)

/** The rule roles that can be ranked, strictest first; `unknown` can't be. */
const STRICTEST_FIRST = ['strict', 'limited', 'partial', 'permit', 'open']

/** What the law says, as the finding: the one strictest area, when a single kind of area is stricter than all the others. */
export function rulesTitle(places: readonly RulePlace[]): string {
  const p = places.length === 1 ? places[0] : null
  if (!p) return 'Where short-term rentals are allowed'
  const kinds = [...new Map(p.areas.filter((a) => a.geometry).map((a) => [a.area_kind, a])).values()]
  const rank = (a: RuleArea) => STRICTEST_FIRST.indexOf(a.palette_key)
  const known = kinds.every((a) => rank(a) >= 0)
  const top = Math.min(...kinds.map(rank))
  const strictest = kinds.filter((a) => rank(a) === top)
  return known && kinds.length > 1 && strictest.length === 1
    ? `In ${p.jurisdiction_name}, short-term rental rules are strictest in the ${lowerFirst(strictest[0].area_label)}`
    : `Where short-term rentals are allowed in ${p.jurisdiction_name}`
}

/** The proof behind the ⓘ: the version of the law read, when, and what the map leaves out. */
export function rulesBasis(p: RulePlace): string {
  const a: RuleArea = p.areas[0]
  return [
    `Read from ${p.jurisdiction_name}'s zoning ordinance, the version in effect ${day(a.law_effective_on)}, on ${day(a.checked_on)}.`,
    'Changes since that version may not be shown, so check with the city before you rent.',
    p.boundary_read_on ? `The shapes are the city's own map layers, read ${day(p.boundary_read_on)}.` : '',
    'These rules do not cover land that is not shaded.',
  ].filter(Boolean).join(' ')
}

/** A cap whose licenses in use nobody has published: what "Ask the city" is for (#4059). */
const uncounted = (p: RulePlace) => p.areas.some((a) => a.license_cap != null && a.license_count == null)

/**
 * How many are active in the whole place now, with its date and source (#4050). It counts more than any cap does, so
 * when a cap has no published count the line says that rather than leave a reader to compare the two.
 */
function ActiveNow({ p }: { p: RulePlace }) {
  if (p.license_count == null || !p.license_count_what || !p.license_count_on) return null
  const url = p.license_count_url ? safeUrl(p.license_count_url) : null
  const when = shortDay(p.license_count_on)
  return (
    <p className="stance-note" data-license-count="">
      <strong>{p.license_count.toLocaleString('en-US')} {p.license_count_what}</strong> in {p.jurisdiction_name} ({url ? <a href={url} className="underline">{when}</a> : when}).
      {uncounted(p) && ' That isn’t a count against a license cap: we haven’t found one published. Click an area for what its cap covers.'}
    </p>
  )
}

/**
 * The "Where it's allowed" layer of the short-term rentals map (#3102): the same frame as the comments map around the
 * areas where a place's own ordinance sets different rules. Offered only in a state where a place's law has been read.
 */
export default function RulesLayerFrame({ places, scopeLabel, controls }: { places: readonly RulePlace[]; scopeLabel: string; controls: ReactNode }) {
  const everywhere = places.flatMap((p) => p.areas.filter((a) => a.area_kind === 'everywhere').map((a) => ({ a, place: p.jurisdiction_name })))
  return (
    <figure className="stance-map stance-map--rules" data-layer="rules">
      <ChartFrame
        title={<>{rulesTitle(places)} {places.length === 1 && <HowCalculated caption={{ method: rulesBasis(places[0]), basis: '' }} link={{ href: places[0].areas[0].law_url, label: 'Read the ordinance' }} />}</>}
        caption="Click an area for its rule; zoom out for the whole city"
        legend={ruleKey(places)}
        controls={controls}
        source={
          <span data-rules-credit="">
            {places.map((p) => (
              <span key={p.jurisdiction_id}>
                Rules: <a href={p.areas[0].law_url}>{p.jurisdiction_name} zoning ordinance</a>
                {p.boundary_map_url && <> · boundaries: <a href={p.boundary_map_url}>{p.jurisdiction_name} zoning map</a></>}{' '}
              </span>
            ))}
            · map © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>
          </span>
        }
      >
        {places.map((p) => <ActiveNow key={p.jurisdiction_id} p={p} />)}
        {places.filter(uncounted).map((p) => <AskCity key={p.jurisdiction_id} topic={RENTALS_SLUG} stateCode={p.state_code} city={p.jurisdiction_name} />)}
        {everywhere.map(({ a, place }) => (
          <p key={a.place_law_area_id} className="stance-note" data-rule-everywhere="">
            <strong>Everywhere in {place}:</strong> {a.rule_text} <a href={a.law_url} className="underline">{a.section_cite}</a>
          </p>
        ))}
        <Suspense fallback={<div style={{ height: 'min(70vh, 560px)' }} role="status">Loading the rules map…</div>}>
          <RulesAreaMap places={places} scopeLabel={scopeLabel} />
        </Suspense>
      </ChartFrame>
    </figure>
  )
}
