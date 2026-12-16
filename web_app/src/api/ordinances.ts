/**
 * API client for GET /api/ordinances/{ordinance_uid} (CORE-1.1.3, #237).
 *
 * `available: false` (200) means the ordinance marts aren't published yet;
 * an unknown uid is a 404 (returned here as null); anything else throws.
 */

import api from '../lib/api'

/** The shared status vocabulary; null when the source's wording can't be mapped. */
export type OrdinanceStatus = 'introduced' | 'pending' | 'passed' | 'enacted' | 'failed' | 'vetoed'

export interface Ordinance {
  ordinance_uid: string
  jurisdiction_id: string
  platform_code: string
  identifier: string
  title: string | null
  status: string | null
  status_raw: string | null
  full_text: string | null
  source_url: string
  /** ISO date (YYYY-MM-DD). */
  introduced_date: string | null
  /** ISO date (YYYY-MM-DD). */
  final_action_date: string | null
}

export interface OrdinanceAmendment {
  amendment_uid: string
  identifier: string | null
  description: string | null
  /** ISO date (YYYY-MM-DD). */
  amended_date: string | null
  source_url: string
}

export interface OrdinanceDetailResponse {
  available: boolean
  ordinance: Ordinance | null
  amendments: OrdinanceAmendment[]
}

/** One ordinance with its amendments, or null when the uid is unknown (404). */
export async function fetchOrdinance(ordinanceUid: string): Promise<OrdinanceDetailResponse | null> {
  try {
    const res = await api.get<OrdinanceDetailResponse>(`/ordinances/${encodeURIComponent(ordinanceUid)}`)
    return res.data
  } catch (err) {
    if ((err as { response?: { status?: number } })?.response?.status === 404) return null
    throw err
  }
}
