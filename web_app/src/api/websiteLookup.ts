/** Admin Google website-lookup client (#2766). */
import api from '../lib/api'
import { withSpan } from '../instrumentation'

export interface LookupSummary {
  total_batches: number
  done: number
  skipped: number
  todo: number
  /** Batches whose places all got a website from another source (#2794). */
  covered: number
  next_batch_no: number | null
  status_counts: Record<string, number>
  verified: number
  rejected: number
}

export interface LookupAnswer {
  jurisdiction_id: string
  name: string | null
  state_code: string | null
  website_url: string | null
  check_status: string
  check_detail: string | null
  http_status: number | null
  answer_id: number | null
  review_verdict: string | null
  review_reason: string | null
  reviewed_by: string | null
  reviewed_at: string | null
}

export interface LookupBatch {
  batch_no: number
  total_batches: number
  status: string
  submitted_at: string | null
  google_url: string
  place_lines: string[]
  /** Places another source has covered since the batch was cut; left out of the Google link (#2794). */
  covered_ids: string[]
  answers: LookupAnswer[]
  checking: boolean
  status_counts: Record<string, number>
}

const BASE = '/admin/website-lookup'

export async function fetchLookupSummary(): Promise<LookupSummary> {
  return withSpan('admin.website-lookup.summary', async () => (await api.get<LookupSummary>(`${BASE}/summary`)).data)
}

export async function fetchLookupBatch(n: number): Promise<LookupBatch> {
  return withSpan('admin.website-lookup.batch', async () => (await api.get<LookupBatch>(`${BASE}/batches/${n}`)).data)
}

export async function submitLookupBatch(n: number, text: string): Promise<void> {
  await api.post(`${BASE}/batches/${n}/submit`, { text })
}

export async function skipLookupBatch(n: number): Promise<void> {
  await api.post(`${BASE}/batches/${n}/skip`)
}

export async function recheckLookupBatch(n: number): Promise<void> {
  await api.post(`${BASE}/batches/${n}/recheck`)
}

export async function reviewLookupAnswer(answerId: number, verdict: 'official' | 'not_official'): Promise<void> {
  await api.post(`${BASE}/answers/${answerId}/review`, { verdict })
}
