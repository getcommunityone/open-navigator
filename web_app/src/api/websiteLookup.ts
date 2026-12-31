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

// #2767: the "Save a page" queue — directory pages our crawler can't read, saved one at a time by a person.
export interface SavePageTask {
  task_id: number
  url: string
  state_code: string | null
  kind: 'state_directory' | 'league' | string
  reason: string | null
  status: 'todo' | 'done' | 'skipped' | string
  look_for: string
  saved_path: string | null
  links_found: number | null
  submitted_at: string | null
  /** #5754: a government's right address, when the one in `url` is old. */
  correct_url?: string | null
  /** #5754: another address we hold for the same government, not checked. */
  other_url?: string | null
}

export interface SavePageProgress {
  done: number
  skipped: number
  todo: number
  total: number
}

export interface SavePageMatchedPlace {
  jurisdiction_id: string
  name: string
  link_url: string
}

export interface SavePageView {
  task: SavePageTask | null
  progress: SavePageProgress
  /** After a save only: the places in the task's state the page's links name; null when not worked out. */
  matched_places?: SavePageMatchedPlace[] | null
}

const SAVE = `${BASE}/save-page`

export async function fetchNextSavePage(after = 0): Promise<SavePageView> {
  return withSpan('admin.save-page.next', async () => (await api.get<SavePageView>(`${SAVE}/next`, { params: { after } })).data)
}

export async function fetchSavePageTask(taskId: number): Promise<SavePageView> {
  return withSpan('admin.save-page.task', async () => (await api.get<SavePageView>(`${SAVE}/tasks/${taskId}`)).data)
}

export async function fetchPreviousSavePage(taskId: number): Promise<SavePageView> {
  return withSpan('admin.save-page.previous', async () => (await api.get<SavePageView>(`${SAVE}/tasks/${taskId}/previous`)).data)
}

export async function submitSavePage(taskId: number, html: string): Promise<SavePageView> {
  return withSpan('admin.save-page.submit', async () => (await api.post<SavePageView>(`${SAVE}/tasks/${taskId}/submit`, { html })).data)
}

/** #5754: the government's website is at another address. */
export async function setSavePageAddress(taskId: number, url: string): Promise<SavePageView> {
  return withSpan('admin.save-page.address', async () => (await api.post<SavePageView>(`${SAVE}/tasks/${taskId}/address`, { url })).data)
}

export async function skipSavePage(taskId: number): Promise<SavePageView> {
  return withSpan('admin.save-page.skip', async () => (await api.post<SavePageView>(`${SAVE}/tasks/${taskId}/skip`)).data)
}

export async function reopenSavePage(taskId: number): Promise<SavePageView> {
  return withSpan('admin.save-page.reopen', async () => (await api.post<SavePageView>(`${SAVE}/tasks/${taskId}/reopen`)).data)
}
