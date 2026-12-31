// The current local officials of a place with an official phone or email (#2360): GET /api/officials/contacts.
import api from '../lib/api'

export interface OfficialContact {
  official_id: string
  name: string
  office: string | null
  level: 'local'
  district: string | null
  phone: string | null
  email: string | null
  contact_url: string | null
  source_url: string | null
  jurisdiction: string | null
  state_code: string
}

/** A council member the government's own page lists, when we hold no phone or email for them (#5794). */
export interface OfficialMember {
  official_id: string
  name: string
  office: string | null
  contact_url: string | null
  /** The outside list the name comes from ("U.S. Conference of Mayors"); null when it is the government's own page (#5934). */
  source_name?: string | null
}

/** The place's general office (city hall), from public.jurisdiction_contact (#2481). */
export interface OfficeContact {
  phone: string | null
  email: string | null
  source_url: string | null
}

export interface OfficialContactsResponse {
  state_code: string
  city: string
  available: boolean
  officials: OfficialContact[]
  /** Council members we hold no phone or email for (#5794). */
  members?: OfficialMember[]
  /** City hall's phone and email; null when none is on record (#2481). */
  office_contact?: OfficeContact | null
}

/** A county's current officers with an official phone or email (#2480), in the same shape; no general office is served. */
export async function fetchCountyOfficialContacts(stateCode: string, county: string, limit = 10): Promise<OfficialContactsResponse> {
  const { data } = await api.get<{ state_code: string; county: string; available: boolean; officials: OfficialContact[]; members?: OfficialMember[] }>(
    '/officials/county-contacts',
    { params: { state: stateCode, county, limit } },
  )
  return { state_code: data.state_code, city: data.county, available: data.available, officials: data.officials, members: data.members, office_contact: null }
}

export async function fetchOfficialContacts(stateCode: string, city: string, limit = 10): Promise<OfficialContactsResponse> {
  const { data } = await api.get<OfficialContactsResponse>('/officials/contacts', { params: { state: stateCode, city, limit } })
  return data
}
