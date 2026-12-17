// API client for the weekly editions (#3514): Our Town Weekly (#4213), built by dbt (#3511) and served by
// api/routes/editions.py. Every line is copied from a record and links to it; nothing is filled in here.
import api from '../lib/api'
import { withSpan } from '../instrumentation'
import type { components } from '../lib/api.types'

export type EditionList = components['schemas']['EditionListResponse']
export type EditionSummary = components['schemas']['EditionSummary']
export type EditionDetail = components['schemas']['EditionDetailResponse']
export type EditionLine = components['schemas']['EditionLine']
export type EditionSectionKey = keyof components['schemas']['EditionSections']

/** A place's editions, newest first. `editions` is empty (with `reason`) when the place has none. */
export async function fetchEditionList(params: { jurisdictionId?: string; state?: string; city?: string }): Promise<EditionList> {
  return withSpan(
    'editions.list',
    async () => {
      const res = await api.get<EditionList>('/editions', {
        params: params.jurisdictionId
          ? { jurisdiction_id: params.jurisdictionId }
          : { state: params.state, city: params.city },
      })
      return res.data
    },
    { 'editions.jurisdiction_id': params.jurisdictionId ?? '' },
  )
}

/** One edition, or null when that week has none (the API's 404). */
export async function fetchEdition(jurisdictionId: string, weekStart: string): Promise<EditionDetail | null> {
  return withSpan(
    'editions.get',
    async () => {
      try {
        const res = await api.get<EditionDetail>(
          `/editions/${encodeURIComponent(jurisdictionId)}/${encodeURIComponent(weekStart)}`,
        )
        return res.data
      } catch (err) {
        if ((err as { response?: { status?: number } })?.response?.status === 404) return null
        throw err
      }
    },
    { 'editions.jurisdiction_id': jurisdictionId, 'editions.week_start': weekStart },
  )
}
