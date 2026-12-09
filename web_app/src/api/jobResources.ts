// American Job Centers for the Jobs and workforce map (#2709): GET /api/job-resources/points.
// A center that couldn't be placed isn't in the response. No rows means nothing mapped, never stand-in points.
import type { components } from '../lib/api.types'
import api from '../lib/api'

export type JobResourcePoints = components['schemas']['JobResourcePoints']

/** Every placed American Job Center, lean. No `state`: the whole country. */
export async function fetchJobResourcePoints(params: { state?: string } = {}): Promise<JobResourcePoints> {
  const res = await api.get<JobResourcePoints>('/job-resources/points', { params: params.state ? { state: params.state } : {} })
  return res.data
}
