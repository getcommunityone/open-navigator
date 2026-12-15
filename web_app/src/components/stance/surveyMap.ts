import type { LegendItem } from '../chart/ChartFrame'
import type { SurveyArea, SurveyMeasure } from '../../api/topics'
import { COUNTY_LIGHT } from '../home/shapeMeasure'
import { BOX_COLORS, tint } from '../home/storyColors'
import { CT_PLANNING_REGION_UNAVAILABLE_TEXT, isConnecticutPlanningRegionGap } from '../../utils/censusMapTransforms'

/**
 * The Survey option's colours (#3112). One hue, light to dark on the measure's value, never green and red (a survey
 * reading is not a side). The fill and the legend both read this constant. Light blue to dark blue. An opinion
 * measure (share opposed) uses SURVEY_OPPOSE_RAMP instead (#3457).
 */
export const SURVEY_RAMP: readonly string[] = ['#dbeafe', '#93c5fd', '#3b82f6', '#1d4ed8', '#1e3a8a']
/**
 * #3457 (owner, 2026-12-13): an opinion measure is the share opposed (`survey_area_estimate` stores a poll's oppose
 * share), which is a side, so it shades in the site's own "spoke against" red, light to dark, not the survey blue.
 */
export const SURVEY_OPPOSE_RAMP: readonly string[] = [0.8, 0.6, 0.4, 0.2, 0].map((a) => tint(BOX_COLORS.against, a))
/** The ramp a measure draws in: red for an opinion measure (share opposed), blue for an experience measure. */
export function surveyRampFor(m: Pick<SurveyMeasure, 'kind'> | null | undefined): readonly string[] {
  return m?.kind === 'opinion' ? SURVEY_OPPOSE_RAMP : SURVEY_RAMP
}
/** An area the survey has no estimate for stays plain, the same light colour the other maps give an empty area. */
export const SURVEY_NO_ESTIMATE = COUNTY_LIGHT

const pct1 = (n: number) => `${Number.isInteger(n) ? n : n.toFixed(1)}%`
export const fmtPct = (n: number): string => pct1(Math.round(n * 10) / 10)

/** The shade of a value on a [min, max] scale: five equal steps of the range. Null (no estimate) is the plain colour. */
export function surveyFill(
  value: number | null | undefined,
  min: number,
  max: number,
  ramp: readonly string[] = SURVEY_RAMP,
): string {
  if (value == null || !Number.isFinite(value)) return SURVEY_NO_ESTIMATE
  if (max <= min) return ramp[ramp.length - 1]!
  const t = (value - min) / (max - min)
  return ramp[Math.min(ramp.length - 1, Math.max(0, Math.floor(t * ramp.length)))]!
}

/** The real range of the estimates in scope, or null where there are none. */
export function surveyRange(areas: readonly SurveyArea[]): { min: number; max: number; top: SurveyArea; n: number } | null {
  const have = areas.filter((a) => a.value_pct != null)
  if (have.length === 0) return null
  let top = have[0]!
  let min = top.value_pct!
  let max = top.value_pct!
  for (const a of have) {
    const v = a.value_pct!
    if (v < min) min = v
    if (v > max) max = v
    if (v > top.value_pct!) top = a
  }
  return { min, max, top, n: have.length }
}

const NAMED = /county|parish|borough|city|municipio/i
/** An area's name: a county as "Jefferson County", a state by its name. */
export function areaName(a: Pick<SurveyArea, 'county_name' | 'state' | 'state_code'>): string {
  if (a.county_name) return NAMED.test(a.county_name) ? a.county_name : `${a.county_name} County`
  return a.state || a.state_code
}

/** "Aug 20 to Sep 16, 2024" / "2023" from ISO dates (never the raw ISO string). */
export function formatPeriod(start: string | null | undefined, end: string | null | undefined): string | null {
  const parse = (iso: string | null | undefined) => {
    const m = /^(\d{4})-(\d{2})-(\d{2})/.exec(iso ?? '')
    return m ? { y: +m[1]!, mo: +m[2]! - 1, d: +m[3]! } : null
  }
  const MON = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']
  const a = parse(start)
  const b = parse(end)
  if (!a && !b) return null
  if (!a || !b) {
    const x = (a ?? b)!
    return `${MON[x.mo]} ${x.d}, ${x.y}`
  }
  // A full calendar year reads as the year.
  if (a.y === b.y && a.mo === 0 && a.d === 1 && b.mo === 11 && b.d === 31) return String(a.y)
  if (a.y === b.y && a.mo === b.mo && a.d === b.d) return `${MON[a.mo]} ${a.d}, ${a.y}`
  if (a.y === b.y) return `${MON[a.mo]} ${a.d} to ${MON[b.mo]} ${b.d}, ${b.y}`
  return `${MON[a.mo]} ${a.d}, ${a.y} to ${MON[b.mo]} ${b.d}, ${b.y}`
}

const sentence = (s: string) => {
  const t = s.trim()
  return /[.!?]$/.test(t) ? t : `${t}.`
}

/** What the ⓘ says, one sentence each: who ran the survey, when, what it measured, whom it covers, how it was made, where to cite it. */
export function surveyHowText(m: SurveyMeasure): string {
  const period = formatPeriod(m.period_start, m.period_end)
  const lines = [
    `Source: ${m.publisher}, ${m.survey_name}`,
    period ? `Period: ${period}` : null,
    `Measure: ${m.definition}`,
    m.population ? `Population: ${m.population}` : null,
    m.higher_means ? `A higher value means ${m.higher_means.replace(/^\s*/, '')}` : null,
    m.is_modelled ? 'This is a modelled estimate for each area, not a count of the people surveyed there' : null,
    m.citation_text ? `Cite as: ${m.citation_text}` : null,
  ]
  return lines.filter((l): l is string => !!l).map(sentence).join(' ')
}

/** The place scope in words. */
export const surveyPlace = (stateName: string | null): string => stateName ?? 'United States'

/** The label above the map (scope label rule): says Survey and the place, and the level drawn. */
export function surveyScopeLabel(m: SurveyMeasure, stateName: string | null): string {
  return `Survey: ${m.measure_label} · ${surveyPlace(stateName)}, by ${m.area_level}`
}

/**
 * The takeaway title, in plain words from the real rows in scope (AGENTS.md "Plain words up front"): where the share is
 * highest. The range goes in the key and the method behind the ⓘ. Without estimates it is a plain description; nothing
 * is made up.
 */
export function surveyTitle(m: SurveyMeasure, areas: readonly SurveyArea[], stateName: string | null): string {
  const r = surveyRange(areas)
  const what = m.measure_label.charAt(0).toLowerCase() + m.measure_label.slice(1)
  if (!r) return `${m.measure_label}: no ${m.kind === 'opinion' ? 'poll found' : 'survey estimate'} for ${stateName ?? 'the country'}`
  if (m.kind === 'opinion') {
    // #3444: each state's figure is its own poll with its own wording, so states are not ranked against each other;
    // the title counts the states where most of those polled are opposed.
    if (stateName) return `${fmtPct(r.top.value_pct!)} in ${stateName}: ${what}`
    const most = areas.filter((a) => a.value_pct != null && a.value_pct > 50).length
    return `${m.measure_label}: a majority in ${most} of the ${r.n} state${r.n === 1 ? '' : 's'} with a poll`
  }
  if (m.area_level === 'state' && stateName) return `${fmtPct(r.top.value_pct!)} of ${what} in ${stateName}`
  if (r.n === 1) return `${m.measure_label}: ${fmtPct(r.top.value_pct!)} in ${areaName(r.top)}`
  // A county is named with its state on the national map ("Starr County, Texas"); inside a state the state is the scope.
  const top = m.area_level === 'county' && !stateName && r.top.state ? `${areaName(r.top)}, ${r.top.state}` : areaName(r.top)
  const where = stateName ? `In ${stateName}, ${top}` : top
  return `${where} has the largest share of ${what}: ${fmtPct(r.top.value_pct!)}`
}

/** The key: the ramp from the real low to the real high, and the plain colour for no estimate. */
export function surveyLegend(m: SurveyMeasure, range: { min: number; max: number } | null, anyMissing: boolean): LegendItem[] {
  const out: LegendItem[] = []
  const ramp = surveyRampFor(m)
  if (range) {
    out.push({
      key: 'survey-ramp',
      label: `${m.measure_label}: ${fmtPct(range.min)} (lightest) to ${fmtPct(range.max)} (darkest)`,
      shape: 'ramp',
      ramp,
      color: ramp[ramp.length - 1],
    })
  }
  if (anyMissing || !range)
    out.push({ key: 'survey-none', label: m.kind === 'opinion' ? 'No state poll found' : 'No survey estimate', color: SURVEY_NO_ESTIMATE, shape: 'square' })
  return out
}

/** One area's hover or tap line: name, value with %, and the 95% interval where the source gives one. */
export function areaReadout(a: SurveyArea | null, fallbackName: string, fips?: string): string {
  const name = a ? areaName(a) : fallbackName
  // The county shapes are Connecticut's legacy counties; the survey reports its planning regions, which don't nest in them.
  if ((!a || a.value_pct == null) && fips && fips.length === 5 && isConnecticutPlanningRegionGap(fips, null))
    return `${name}: ${CT_PLANNING_REGION_UNAVAILABLE_TEXT}`
  if (!a || a.value_pct == null) return `${name}: no survey estimate`
  if (a.question_text) return pollReadout(a, name)
  const ci = a.ci_low != null && a.ci_high != null ? ` (95% interval ${fmtPct(a.ci_low)} to ${fmtPct(a.ci_high)})` : ''
  return `${name}: ${fmtPct(a.value_pct)}${ci}`
}

/**
 * A state poll's hover or tap line (#3444): the shares as the pollster published them, then who asked, when, whom, and
 * the question word for word, because each state's poll asked it differently.
 */
export function pollReadout(a: SurveyArea, name: string): string {
  const shares = [
    `${fmtPct(a.value_pct!)} oppose`,
    a.favor_pct != null ? `${fmtPct(a.favor_pct)} ${(a.favor_label || 'support').toLowerCase()}` : null,
    a.unsure_pct != null ? `${fmtPct(a.unsure_pct)} unsure` : null,
  ].filter(Boolean).join(', ')
  const when = formatPeriod(a.field_start, a.field_end)
  const who = [a.pollster, when, a.sample_size != null ? `${a.sample_size.toLocaleString('en-US')} ${a.population ?? 'polled'}` : a.population]
    .filter(Boolean).join(', ')
  return `${name}: ${shares}. ${who}. Asked: “${a.question_text}”`
}
