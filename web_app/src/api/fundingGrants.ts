// Open workforce grants for nonprofits (#2835): GET /api/funding/grants. Empty means none open, never stand-in rows.
import type { components } from '../lib/api.types'
import api from '../lib/api'

export type FundingGrants = components['schemas']['FundingGrants']
export type FundingGrant = components['schemas']['FundingGrant']

export async function fetchNonprofitWorkforceGrants(): Promise<FundingGrants> {
  const res = await api.get<FundingGrants>('/funding/grants', { params: { audience: 'nonprofit', topic: 'jobs-and-workforce' } })
  return res.data
}
