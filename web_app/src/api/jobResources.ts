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

/** The American Job Centers nearest a place (#2356). Help finding a job, never a job listing. */
export type JobsNearPlace = components['schemas']['JobsNearPlace']

export async function fetchJobCentersNear(jurisdictionId: string): Promise<JobsNearPlace> {
  const res = await api.get<JobsNearPlace>('/jobs', { params: { jurisdiction_id: jurisdictionId } })
  return res.data
}

/** Where a state takes unemployment claims (#3129). Null when we hold no claim site or phone for it. */
export type StateUnemploymentHelp = components['schemas']['StateUnemploymentHelp']

export async function fetchUnemploymentHelp(state: string): Promise<StateUnemploymentHelp | null> {
  const res = await api.get<StateUnemploymentHelp | null>('/jobs/unemployment-help', { params: { state } })
  return res.data
}
