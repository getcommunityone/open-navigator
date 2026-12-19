// Client for GET /api/lookup/zip/{zip} (#2927): a ZIP resolved to its city, county and districts by boundary
// overlap. The reader is asked only for a layer the ZIP splits. `available: false` means the overlap mart isn't
// built yet; the caller then keeps the geocoder flow. Nothing here invents a share or a place.
import api from '../lib/api'
import type { LocationData } from '../contexts/LocationContext'

export interface ZipResolved {
  layer: string
  jurisdiction_id: string
  name: string
  state_code?: string | null
}

export interface ZipChoice {
  jurisdiction_id: string
  name: string
  /** The name as a button shows it, when the name alone is unclear: "Monroe (town)". */
  label?: string
  state_code?: string | null
  population_share: number
}

export interface ZipQuestion {
  layer: string
  choices: ZipChoice[]
}

/** Districts listed in one of the ZIP's counties (by mailing address), sent only when no district boundaries exist. */
export interface SpecialDistrictCount {
  county_jurisdiction_id: string
  county_name: string
  state_code: string
  count: number
}

export interface ZipLookup {
  zip: string
  available: boolean
  resolved: ZipResolved[]
  questions: ZipQuestion[]
  special_districts: SpecialDistrictCount[]
}

export async function fetchZipLookup(zip: string): Promise<ZipLookup> {
  const res = await api.get(`/lookup/zip/${encodeURIComponent(zip)}`)
  const d = res.data ?? {}
  return {
    zip: String(d.zip ?? zip),
    available: d.available === true,
    resolved: Array.isArray(d.resolved) ? d.resolved : [],
    questions: Array.isArray(d.questions) ? d.questions : [],
    special_districts: Array.isArray(d.special_districts)
      ? d.special_districts.filter(
          (c: Partial<SpecialDistrictCount>) =>
            !!c && !!c.county_jurisdiction_id && !!c.county_name && !!c.state_code && Number(c.count) > 0,
        )
      : [],
  }
}

/**
 * "Special districts in <County> (N)" (#2927). The districts are listed in that county, not the reader's own:
 * without district boundaries we can't say which ones serve their home.
 */
export function specialDistrictsLabel(c: SpecialDistrictCount): string {
  return `Special districts in ${c.county_name} (${Number(c.count).toLocaleString()})`
}

/** The Places list narrowed to that county's special districts; the page names the county in its headline. */
export function specialDistrictsHref(c: SpecialDistrictCount): string {
  const q = new URLSearchParams({
    levels: 'special_district',
    state: c.state_code,
    district_county: c.county_jurisdiction_id,
  })
  return `/jurisdictions?${q.toString()}`
}

/** "62%" from a 0..1 share; never rounds a real share up to 100% or down to 0%. */
export function sharePercent(share: number): string {
  if (!Number.isFinite(share)) return '—'
  const pct = share * 100
  if (pct > 0 && pct < 1) return '<1%'
  if (pct > 99 && pct < 100) return '>99%'
  return `${Math.round(pct)}%`
}

const UNINCORPORATED = /\s*\(unincorporated\)\s*$/i

export function isUnincorporated(name: string): boolean {
  return UNINCORPORATED.test(name)
}

const LAYER_NOUN: Record<string, string> = {
  place: 'city',
  county: 'county',
  school_district: 'school district',
}

/** The one question for a split layer, in plain words. */
export function questionText(q: ZipQuestion): string {
  if (q.layer === 'place') {
    const cities = q.choices.filter((c) => !isUnincorporated(c.name))
    if (cities.length === 1 && q.choices.length === 2) {
      return `Is your home inside ${cities[0].name} city limits?`
    }
    return 'Which city or town is your home in?'
  }
  if (q.layer.startsWith('special_district')) return 'Which special district is your home in?'
  return `Which ${LAYER_NOUN[q.layer] ?? q.layer.replace(/_/g, ' ')} is your home in?`
}

/** Layers the reader answers only when they tick the box for it (owner, #4674): off by default. */
export const OPTIONAL_LAYERS: readonly string[] = ['school_district']

/** True when the ZIP splits school districts, so the "Also choose my school district" box is offered. */
export function hasSchoolQuestion(questions: ZipQuestion[]): boolean {
  return questions.some((q) => q.layer === 'school_district')
}

/** The questions the reader must answer before the place is saved: the school district only when they asked for it. */
export function requiredQuestions(questions: ZipQuestion[], wantSchool: boolean): ZipQuestion[] {
  return questions.filter((q) => wantSchool || !OPTIONAL_LAYERS.includes(q.layer))
}

/** True when every required question has an answer. */
export function allRequiredAnswered(questions: ZipQuestion[], answers: Record<string, string>, wantSchool: boolean): boolean {
  return requiredQuestions(questions, wantSchool).every((q) => !!answers[q.layer])
}

/**
 * Whether answering a question saves the place at once (#4674). It does once every required question is answered,
 * except while the school box is offered and unticked: then Find My Community saves it, so the reader can still tick it.
 */
export function savesOnAnswer(questions: ZipQuestion[], answers: Record<string, string>, wantSchool: boolean): boolean {
  if (!allRequiredAnswered(questions, answers, wantSchool)) return false
  return wantSchool || !hasSchoolQuestion(questions)
}

/** Whether the school district answer (asked or resolved) goes into the saved place: not when the box went unticked. */
export function keepsSchoolDistrict(questions: ZipQuestion[], wantSchool: boolean): boolean {
  return wantSchool || !hasSchoolQuestion(questions)
}

/** The county behind "Tuscaloosa County (unincorporated)". */
export function countyOf(name: string): string {
  return name.replace(UNINCORPORATED, '')
}

/** A choice's button text: "Yes, Tuscaloosa", or "Outside a city, in Tuscaloosa County" for the unincorporated part. */
export function choiceLabel(layer: string, c: ZipChoice, all: ZipChoice[]): string {
  if (layer !== 'place') return c.name
  const yesNo = all.length === 2 && all.some((x) => isUnincorporated(x.name)) && !all.every((x) => isUnincorporated(x.name))
  if (isUnincorporated(c.name)) return `${yesNo ? 'No, outside the' : 'Outside a'} city, in ${countyOf(c.name)}`
  return yesNo ? `Yes, ${c.name}` : c.label || c.name
}

/**
 * Build the place to save from the geocoder's base location (state, county, coordinates) and the place the
 * reader chose or the API resolved. An "(unincorporated)" place is county-only, and names its own county: a ZIP can
 * cross a county line. Returns the base unchanged when no place answer exists.
 */
export function locationFromAnswer(
  base: LocationData,
  place: { name: string; jurisdiction_id: string } | null,
  schoolDistrict: string | null,
): LocationData {
  const loc: LocationData = { ...base }
  if (place) {
    loc.jurisdiction_id = place.jurisdiction_id
    if (isUnincorporated(place.name)) {
      loc.city = ''
      loc.county = countyOf(place.name)
      loc.granularity = 'county'
    } else {
      loc.city = place.name
      delete loc.granularity
    }
  }
  if (schoolDistrict) loc.school_board = schoolDistrict
  return loc
}

export type ZipPlan = 'ask' | 'resolve' | 'fallback'

/** ask: one question per split layer; resolve: a place with no question; fallback: keep the geocoder flow. */
export function planZipLookup(lookup: ZipLookup | null): ZipPlan {
  if (!lookup || !lookup.available) return 'fallback'
  if (lookup.questions.length > 0) return 'ask'
  return lookup.resolved.some((r) => r.layer === 'place') ? 'resolve' : 'fallback'
}
