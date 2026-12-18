import api from '../lib/api'

/**
 * Where to check an ER's wait, an urgent care's line or a clinic's open appointments near a place (#2897, phase 1: links,
 * never live numbers): `GET /api/help/care-links`. Typed here by hand, mirroring the route's `CareLinksResponse`, because
 * `lib/api.types.ts` is generated from a running API.
 */
export type CareLinkKind = 'er_wait' | 'urgent_wait' | 'online_check_in' | 'find_care_schedule' | 'patient_portal_public' | 'phone'

export interface CareLink {
  link_kind: CareLinkKind
  label: string
  url_or_phone: string
  publisher: 'facility' | 'health_system' | 'third_party'
  /** ISO date the link was last checked by hand against the facility's own site. */
  checked_on: string
}

export interface CareFacility {
  facility_name: string
  ccn: string | null
  links: CareLink[]
  /** Set when the facility posts no web link to check: the line that tells the reader to call. */
  fallback: string | null
}

export interface CareLinksResponse {
  available: boolean
  emergency_notice: string
  not_medical_advice: string
  facilities: CareFacility[]
  note: string | null
}

/** The notice every view that mentions a wait shows first, even before the API answers or when it fails. */
export const EMERGENCY_NOTICE = "In an emergency, call 911 or go to the nearest emergency room. Don't wait on a website."
export const NOT_MEDICAL_ADVICE = "This isn't medical advice. Wait times change quickly; the facility's own page or phone is the source."

export async function fetchCareLinks(jurisdictionId: string): Promise<CareLinksResponse> {
  const res = await api.get<CareLinksResponse>('/help/care-links', { params: { jurisdiction_id: jurisdictionId } })
  return res.data
}

/** A care link's target: an http(s) page, or a `tel:` link for a phone; null for anything else (never linked). */
export function careHref(link: Pick<CareLink, 'link_kind' | 'url_or_phone'>): string | null {
  const v = link.url_or_phone.trim()
  if (link.link_kind === 'phone') {
    const digits = v.replace(/[^+\d]/g, '')
    return digits.replace(/\D/g, '').length >= 3 ? `tel:${digits}` : null
  }
  return /^https?:\/\//i.test(v) ? v : null
}
