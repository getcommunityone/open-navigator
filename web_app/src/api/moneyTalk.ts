// API client for the "Money & Talk" explorer — compares each government
// function's share of spending ("money") vs share of meeting discussion
// ("talk"). Money = net impact of money-flagged decisions, NOT a budget.
import api from '../lib/api'

export interface MoneyTalkMonthly {
  month: string // "YYYY-MM"
  decision_count: number
  spend_amount: number
}

export interface MoneyTalkTheme {
  theme: string
  cofog_code: string | null
  decision_count: number // "talk"
  spend_amount: number // "money" (can be 0)
  spend_count: number
  talk_share: number // percent 0..100
  spend_share: number // percent 0..100
  monthly: MoneyTalkMonthly[] // sparse, may be short/empty
}

export interface MoneyTalkTotals {
  decision_count: number
  spend_amount: number
  spend_count: number
}

export interface MoneyTalk {
  as_of: string // "YYYY-MM-DD"
  note: string // honest caveat to display near the title
  totals: MoneyTalkTotals
  themes: MoneyTalkTheme[]
}

export async function fetchMoneyAndTalk(params?: {
  jurisdiction_id?: number | string
  state_code?: string
}): Promise<MoneyTalk> {
  const q = new URLSearchParams()
  if (params?.jurisdiction_id !== undefined && params.jurisdiction_id !== null && params.jurisdiction_id !== '') {
    q.set('jurisdiction_id', String(params.jurisdiction_id))
  }
  if (params?.state_code) q.set('state_code', params.state_code)
  const qs = q.toString()
  const res = await api.get<MoneyTalk>(`/money-and-talk${qs ? `?${qs}` : ''}`)
  return res.data
}

/** One budget category of one government, beside the decisions its meetings made on it (#4226). */
export interface PlaceMoneyTalkCategory {
  category: string
  budget_amount: number | null
  budget_share_pct: number | null
  decision_count: number
  decision_share_pct: number | null
}

export interface PlaceMoneyTalk {
  jurisdiction_id: string
  /** False when the government lacks its own budget or 20 decisions since 2020: then nothing is drawn. */
  available: boolean
  fiscal_year: string | null
  total_decisions: number
  first_month: string | null
  last_month: string | null
  categories: PlaceMoneyTalkCategory[]
  source: string
}

export async function fetchPlaceMoneyAndTalk(jurisdictionId: string): Promise<PlaceMoneyTalk> {
  const res = await api.get<PlaceMoneyTalk>('/money-and-talk/place', { params: { jurisdiction_id: jurisdictionId } })
  return res.data
}
