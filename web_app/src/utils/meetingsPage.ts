// What /meetings reads from its address, and the words of its choices (#5596). Every heading, list and link on the page is
// made from this alone, so what is written always matches what is asked for.
import type { operations } from '../lib/api.types'
import { STATE_CODES } from '../lib/usStates'
import { STATE_CODE_TO_NAME } from './stateMapping'

export const MEETINGS_PATH = '/meetings'

export interface Choice {
  value: string
  label: string
}

/** The 18 themes a decision is filed under, by name. The slugs are the API's (api/decision_themes.py); a test compares them. */
export const MEETING_THEMES: readonly Choice[] = [
  { value: 'civil_rights_and_equity', label: 'Civil rights and equity' },
  { value: 'economic_development_and_business', label: 'Economic development and business' },
  { value: 'education_and_workforce', label: 'Education and workforce' },
  { value: 'environmental_and_natural_resources', label: 'Environment and natural resources' },
  { value: 'fiscal_and_budget_management', label: 'Budget and taxes' },
  { value: 'governance_and_administrative_policy', label: 'Running the government' },
  { value: 'health_and_human_services', label: 'Health and human services' },
  { value: 'housing_and_community_development', label: 'Housing and community development' },
  { value: 'infrastructure_and_capital_projects', label: 'Buildings and big projects' },
  { value: 'intergovernmental_relations', label: 'Work with other governments' },
  { value: 'legal_and_compliance', label: 'Legal matters' },
  { value: 'parks_and_recreation', label: 'Parks and recreation' },
  { value: 'public_engagement_and_communications', label: 'Public input and communication' },
  { value: 'public_safety_and_emergency_services', label: 'Public safety and emergencies' },
  { value: 'technology_and_innovation', label: 'Technology' },
  { value: 'transportation_and_mobility', label: 'Streets and transportation' },
  { value: 'utilities_and_public_works', label: 'Water, sewer and utilities' },
  { value: 'zoning_and_land_use', label: 'Zoning and land use' },
].sort((a, b) => a.label.localeCompare(b.label))

type BodyType = NonNullable<NonNullable<operations['list_meetings_api_meetings_get']['parameters']['query']>['body_type']>

/** Who met, the most common first. Typed by the API's own list, so a kind it adds has to be named here. */
const BODY_LABELS: Record<BodyType, string> = {
  council: 'City or town council',
  planning_zoning: 'Planning and zoning',
  county_commission: 'County commission or board',
  school_board: 'School board',
  committee: 'Committee',
  parks_recreation: 'Parks and recreation',
  board_of_health: 'Board of health',
  housing_authority: 'Housing authority',
  other_board: 'Another board or commission',
}
export const MEETING_BODIES: readonly Choice[] = Object.entries(BODY_LABELS).map(([value, label]) => ({ value, label }))

export const MEETING_WHENS: readonly Choice[] = [
  { value: '30d', label: 'Last 30 days' },
  { value: 'year', label: 'This year' },
]

export const themeLabel = (slug: string | null | undefined): string | null => MEETING_THEMES.find((t) => t.value === slug)?.label ?? null

export type FilterKey = 'topic' | 'body' | 'when' | 'split'
export const FILTER_KEYS: readonly FilterKey[] = ['topic', 'body', 'when', 'split']

export interface MeetingsView {
  /** Two letters, or null for all states. */
  state: string | null
  /** "Alabama", or "all states": what every heading says. */
  place: string
  /** The town the address names with its state. The lists are by state: this is only said. */
  city: string | null
  topic: string | null
  body: string | null
  when: string | null
  split: boolean
}

export const stateCode = (s: string | null | undefined): string | null => {
  const code = (s ?? '').trim().toUpperCase()
  return STATE_CODES.includes(code) ? code : null
}

const known = (value: string | null, choices: readonly Choice[]) => choices.find((c) => c.value === value)?.value ?? null

/** `saved`: the reader's own state, which the page starts on when the address names none and doesn't ask for all of them. */
export function meetingsView(sp: Pick<URLSearchParams, 'get'>, saved: string | null | undefined): MeetingsView {
  const named = stateCode(sp.get('state'))
  const state = named ?? (sp.get('scope') === 'national' ? null : stateCode(saved))
  return {
    state,
    place: state ? (STATE_CODE_TO_NAME[state] ?? state) : 'all states',
    city: (named && sp.get('city')?.trim()) || null,
    topic: known(sp.get('topic'), MEETING_THEMES),
    body: known(sp.get('body'), MEETING_BODIES),
    when: known(sp.get('when'), MEETING_WHENS),
    split: sp.get('split') === '1',
  }
}

/** The address of another state with the same filters. All states is said outright, or a reader with a saved town is sent back to it. */
export function withState(sp: URLSearchParams, state: string | null): URLSearchParams {
  const next = new URLSearchParams(sp)
  for (const k of ['state', 'city', 'scope']) next.delete(k)
  if (state) next.set('state', state)
  else next.set('scope', 'national')
  return next
}

/** The address with one filter picked, or taken off. */
export function withFilter(sp: URLSearchParams, key: FilterKey, value: string | null): URLSearchParams {
  const next = new URLSearchParams(sp)
  if (value) next.set(key, value)
  else next.delete(key)
  return next
}

export function withoutFilters(sp: URLSearchParams): URLSearchParams {
  const next = new URLSearchParams(sp)
  for (const k of FILTER_KEYS) next.delete(k)
  return next
}

/** The filters that are on, in words. */
export function pickedFilters(v: MeetingsView): { key: FilterKey; label: string }[] {
  const said = (choices: readonly Choice[], value: string | null) => choices.find((c) => c.value === value)?.label
  return [
    { key: 'topic' as const, label: said(MEETING_THEMES, v.topic) },
    { key: 'body' as const, label: said(MEETING_BODIES, v.body) },
    { key: 'when' as const, label: said(MEETING_WHENS, v.when) },
    { key: 'split' as const, label: v.split ? 'Split vote' : undefined },
  ].flatMap(({ key, label }) => (label ? [{ key, label }] : []))
}

/** The first day "When" keeps, on the reader's own calendar; undefined for every date. */
export function sinceDay(when: string | null, today: Date): string | undefined {
  if (when === 'year') return `${today.getFullYear()}-01-01`
  if (when !== '30d') return undefined
  const d = new Date(today.getFullYear(), today.getMonth(), today.getDate() - 30)
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`
}

/** The vote as the record counts it. Often it holds only one side, and then it is not made into a full count. */
export function voteOnRecord(yes: number | null | undefined, no: number | null | undefined): string {
  if (yes != null && no != null && yes + no > 0) return `${yes}–${no} vote`
  if (no) return `${no} No ${no === 1 ? 'vote' : 'votes'} on record`
  if (yes) return `${yes} Yes ${yes === 1 ? 'vote' : 'votes'} on record`
  return 'No vote count on record'
}

/** Where a coming meeting is held, as the notice says it. A web address or a passcode is not a place. */
export function venue(location: string | null | undefined): string | null {
  const text = (location ?? '').trim()
  return text && !/https?:|www\.|passcode|meeting id/i.test(text) ? text : null
}
