// Open workforce grants for nonprofits (#2835): GET /api/funding/grants. Empty means none open, never stand-in rows.
import type { components } from '../lib/api.types'
import api from '../lib/api'

export type FundingGrants = components['schemas']['FundingGrants']
export type FundingGrant = components['schemas']['FundingGrant']

export async function fetchNonprofitWorkforceGrants(): Promise<FundingGrants> {
  const res = await api.get<FundingGrants>('/funding/grants', { params: { audience: 'nonprofit', topic: 'jobs-and-workforce' } })
  return res.data
}

export type Funders = components['schemas']['Funders']
export type Funder = components['schemas']['Funder']

/** Who funds job and workforce nonprofits in a state (#2838), from grants reported to the IRS. */
export async function fetchWorkforceFunders(stateCode: string): Promise<Funders> {
  const res = await api.get<Funders>('/funding/funders', { params: { topic: 'jobs-and-workforce', state: stateCode } })
  return res.data
}

export type BusinessPrograms = components['schemas']['BusinessPrograms']
export type BusinessProgram = components['schemas']['BusinessProgram']

/** Government programs that help people start or grow a business (#2836). */
export async function fetchBusinessPrograms(stateCode?: string | null): Promise<BusinessPrograms> {
  const res = await api.get<BusinessPrograms>('/funding/business-programs', {
    params: stateCode ? { state: stateCode } : undefined,
  })
  return res.data
}
