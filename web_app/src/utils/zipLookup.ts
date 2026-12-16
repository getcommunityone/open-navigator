// Client for GET /api/lookup/zip/{zip} (#2927): a ZIP resolved to its city, county and districts by boundary
// overlap. The reader is asked only for a layer the ZIP splits. `available: false` means the overlap mart isn't
// built yet; the caller then keeps the geocoder flow. Nothing here invents a share or a place.
import api from '../lib/api'
import type { LocationData } from '../contexts/LocationContext'

export interface ZipResolved {
  layer: string
  jurisdiction_id: string
  name: string
}

export interface ZipChoice {
  jurisdiction_id: string
  name: string
  population_share: number
}

export interface ZipQuestion {
  layer: string
  choices: ZipChoice[]
}

export interface ZipLookup {
  zip: string
  available: boolean
  resolved: ZipResolved[]
  questions: ZipQuestion[]
}

export async function fetchZipLookup(zip: string): Promise<ZipLookup> {
  const res = await api.get(`/lookup/zip/${encodeURIComponent(zip)}`)
  const d = res.data ?? {}
  return {
    zip: String(d.zip ?? zip),
    available: d.available === true,
    resolved: Array.isArray(d.resolved) ? d.resolved : [],
    questions: Array.isArray(d.questions) ? d.questions : [],
  }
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
    return 'Which city is your home in?'
  }
  if (q.layer.startsWith('special_district')) return 'Which special district is your home in?'
  return `Which ${LAYER_NOUN[q.layer] ?? q.layer.replace(/_/g, ' ')} is your home in?`
}

/** A choice's button text, e.g. "Tuscaloosa city limits" or "Tuscaloosa County (unincorporated)". */
export function choiceLabel(layer: string, c: ZipChoice, all: ZipChoice[]): string {
  if (layer === 'place' && all.length === 2 && !isUnincorporated(c.name)) return `Yes, ${c.name}`
  if (layer === 'place' && all.length === 2 && isUnincorporated(c.name)) return `No, ${c.name}`
  return c.name
}

/**
 * Build the place to save from the geocoder's base location (state, county, coordinates) and the place the
 * reader chose or the API resolved. An "(unincorporated)" place is county-only. Returns the base unchanged
 * when no place answer exists.
 */
export function locationFromAnswer(
  base: LocationData,
  placeName: string | null,
  schoolDistrict: string | null,
): LocationData {
  const loc: LocationData = { ...base }
  if (placeName) {
    if (isUnincorporated(placeName)) {
      loc.city = ''
      loc.granularity = 'county'
    } else {
      loc.city = placeName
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
