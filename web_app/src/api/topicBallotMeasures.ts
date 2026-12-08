// Statewide ballot measures on a topic (#2105): GET /api/topics/{topic}/ballot-measures.
import api from '../lib/api'

/** Derived by the API from the result and the election date; a missing result is never a pass or a fail. */
export type BallotStatus = 'passed' | 'failed' | 'upcoming' | 'result_not_loaded'

export interface BallotMeasure {
  ballot_measure_result_id: string
  state_code: string
  state: string | null
  /** A bare year, as a string on the wire. */
  election_year: string | null
  /** ISO date; null for primaries and specials (the source carries no date for them). */
  election_date: string | null
  measure_title: string
  measure_summary: string | null
  measure_type: string | null
  ballot_label: string | null
  status: BallotStatus
  passed: boolean | null
  /** Yes share, 0-1; null when the source has no vote share. */
  yes_share: number | null
  /** The curated term that tied the measure to the topic (match evidence). */
  matched_term: string
  source_url: string
  source_name: string
}

export interface TopicBallotMeasuresResponse {
  topic_id: number | null
  topic_slug: string
  state_code: string | null
  state: string | null
  available: boolean
  total: number
  counts: Record<BallotStatus, number>
  states_with_measures: number
  measures: BallotMeasure[]
  match_evidence: string
  source_name: string
  source_url: string
}

export async function fetchTopicBallotMeasures(topic: string, stateCode?: string | null, limit = 20): Promise<TopicBallotMeasuresResponse> {
  const params: Record<string, string | number> = { limit }
  if (stateCode) params.state = stateCode
  return (await api.get(`/topics/${encodeURIComponent(topic)}/ballot-measures`, { params })).data
}
