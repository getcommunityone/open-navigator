/** Admin read-review client (#3106): the owner checks the Claude meeting reads. */
import api from '../lib/api'
import { withSpan } from '../instrumentation'
import type { components } from '../lib/api.types'

export type ReadReviewKind = 'side' | 'vote' | 'role'
export type ReadReviewSet = components['schemas']['ReadReviewSetOut']
export type ReadReviewItem = components['schemas']['ReadReviewNextOut']
export type ReadReviewField = components['schemas']['ReadReviewFieldOut']
export type ReadReviewPut = components['schemas']['ReadReviewIn']
export type ReadReviewProgress = components['schemas']['ReadReviewProgressOut']

const BASE = '/admin/read-review'

export async function fetchReadReviewSets(): Promise<ReadReviewSet[]> {
  return withSpan('admin.read-review.sets', async () => (await api.get<ReadReviewSet[]>(`${BASE}/sets`)).data)
}

/** Next unreviewed item, or null when the set is done (204). */
export async function fetchReadReviewNext(kind: ReadReviewKind): Promise<ReadReviewItem | null> {
  return withSpan('admin.read-review.next', async () => {
    const res = await api.get<ReadReviewItem>(`${BASE}/next`, { params: { item_kind: kind } })
    return res.status === 204 || !res.data ? null : res.data
  })
}

export async function putReadReview(kind: ReadReviewKind, itemId: string, body: ReadReviewPut): Promise<void> {
  await withSpan('admin.read-review.save', async () => {
    await api.put(`${BASE}/${kind}/${encodeURIComponent(itemId)}`, body)
  })
}

export async function fetchReadReviewProgress(kind: ReadReviewKind): Promise<ReadReviewProgress> {
  return withSpan(
    'admin.read-review.progress',
    async () => (await api.get<ReadReviewProgress>(`${BASE}/progress`, { params: { item_kind: kind } })).data,
  )
}
