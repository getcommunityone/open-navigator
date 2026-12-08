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

export interface OfficialContactsResponse {
  state_code: string
  city: string
  available: boolean
  officials: OfficialContact[]
}

export async function fetchOfficialContacts(stateCode: string, city: string, limit = 10): Promise<OfficialContactsResponse> {
  const { data } = await api.get<OfficialContactsResponse>('/officials/contacts', { params: { state: stateCode, city, limit } })
  return data
}
