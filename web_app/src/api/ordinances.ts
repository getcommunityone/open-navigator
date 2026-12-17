/**
 * API client for GET /api/ordinances/{local_legislation_id} (CORE-1.1.3, #237).
 *
 * Reads the one legislative item model (`local_legislation`, #2829), which replaced the old ordinance marts (owner,
 * 2026-12-16). `available: false` (200) means it isn't published yet; an unknown id is a 404 (returned here as null);
 * anything else throws.
 */

import api from '../lib/api'

/** The shared status list; null when the actions don't say. */
export type OrdinanceStatus = 'introduced' | 'pending' | 'passed' | 'enacted' | 'failed' | 'vetoed'

export interface Ordinance {
  local_legislation_id: string
  /** `ordinance`, `ordinance_amendment` or `rezoning`. */
  item_subtype: string | null
  jurisdiction_id: string | null
  jurisdiction_name: string | null
  state_code: string | null
  identifier: string
  title: string | null
  status: string | null
  status_raw: string | null
  source_url: string | null
  /** ISO date (YYYY-MM-DD). */
  introduced_date: string | null
  /** ISO date (YYYY-MM-DD). */
  final_action_date: string | null
}

/** One recorded action on the ordinance, from the meeting it came up at. */
export interface OrdinanceAction {
  local_legislation_action_id: string
  /** ISO date (YYYY-MM-DD). */
  meeting_date: string | null
  /** introduced, first_reading, second_reading, adopted, failed, postponed, referred or other. */
  action: string
  yes_count: number | null
  no_count: number | null
  action_text: string | null
  /** `openpublica` or `event_bill`. */
  source: string
  meeting_id: string | null
  event_meeting_id: number | null
}

export interface OrdinanceDetailResponse {
  available: boolean
  ordinance: Ordinance | null
  actions: OrdinanceAction[]
  /** False when the actions table isn't published yet: the actions are unknown, not none. */
  actions_available: boolean
}

/** One ordinance with its actions, or null when the id is unknown (404). */
export async function fetchOrdinance(id: string): Promise<OrdinanceDetailResponse | null> {
  try {
    const res = await api.get<OrdinanceDetailResponse>(`/ordinances/${encodeURIComponent(id)}`)
    return res.data
  } catch (err) {
    if ((err as { response?: { status?: number } })?.response?.status === 404) return null
    throw err
  }
}
