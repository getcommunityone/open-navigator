import api from '../lib/api'

export type MoneyProgramCategory =
  | 'incentive_or_rebate'
  | 'deduction_or_credit'
  | 'public_program'
  | 'short_term_rental'
  | 'boat_license'
  | 'gun_license'
  | 'license_or_fee'

export type MoneyProgramSection = 'money' | 'entertainment'

export interface MoneyProgram {
  jurisdiction_id: string
  program_key: string
  program_name: string
  category: MoneyProgramCategory
  sections: MoneyProgramSection[]
  scope: 'local' | 'state'
  summary: string | null
  eligibility: string | null
  fees_text: string | null
  steps: string[]
  documents: string[]
  portal_url: string | null
  source_url: string
  phone: string | null
  checked_date: string
  stale: boolean
  notes: string | null
  state_code: string
  state: string | null
}

export interface MoneyProgramsResponse {
  available: boolean
  items: MoneyProgram[]
  note: string | null
}

export async function fetchMoneyPrograms(params: {
  jurisdiction_id: string
  section?: MoneyProgramSection
}): Promise<MoneyProgramsResponse> {
  const res = await api.get<MoneyProgramsResponse>('/money-programs', {
    params: {
      jurisdiction_id: params.jurisdiction_id,
      ...(params.section ? { section: params.section } : {}),
    },
  })
  return res.data
}
