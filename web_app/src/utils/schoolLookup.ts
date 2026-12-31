// The public schools a search names (#5832), from `/api/lookup/school`. The server decides whether the words name a school.
import api from '../lib/api'
import type { components } from '../lib/api.types'
import { titleCaseCity } from './formatters'

export type SchoolNamed = components['schemas']['SchoolNamed']
export type SchoolLookup = components['schemas']['SchoolLookupResponse']

/** How many schools show at first, and how many once the reader asks for more. */
export const SCHOOLS_OFFERED = 3
export const SCHOOLS_MORE = 50

export interface SchoolQuestion {
  q: string
  /** The state the search is held to. */
  state?: string
  /** The reader's place, whose schools come first. */
  nearState?: string
  nearCity?: string
  limit: number
}

export async function fetchSchools({ q, state, nearState, nearCity, limit }: SchoolQuestion): Promise<SchoolLookup> {
  const near = nearState?.trim().length === 2 ? nearState.trim() : undefined // a place saved without its state's code names none
  const { data } = await api.get('/lookup/school', {
    params: { q: q.trim(), state: state || undefined, near_state: near, near_city: nearCity || undefined, limit },
  })
  return data
}

/** A school's name has two words or more, so one word alone isn't asked about. */
export const mayNameSchool = (typed: string): boolean => /\p{L}\S*\s+\S*[\p{L}\d]/u.test(typed.trim()) && typed.trim().length <= 120

/** "Public school", "Public charter school": the directory's kinds in plain words. */
export function schoolKind(s: Pick<SchoolNamed, 'school_type' | 'is_charter'>): string {
  const special = { 'Special Education School': 'special education ', 'Career and Technical School': 'career and technical ', 'Alternative School': 'alternative ' }[s.school_type ?? ''] ?? ''
  return `Public ${s.is_charter ? 'charter ' : ''}${special}school`
}

/** "Public school in Buhl, Alabama". The directory writes some towns in capitals. */
export function schoolLine(s: SchoolNamed): string {
  const city = s.city && s.city === s.city.toUpperCase() ? titleCaseCity(s.city) : s.city
  return `${schoolKind(s)} in ${[city, s.state || s.state_code].filter(Boolean).join(', ')}`
}
