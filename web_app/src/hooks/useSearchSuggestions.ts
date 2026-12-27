// What a search box offers as the reader types, for the header's box and the search page's (one source, so they agree).
import { useEffect, useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import api from '../lib/api'
import { PREVIEW_TYPES } from '../lib/searchTabCounts'
import { TOWN_LEFT_OUT } from '../utils/searchSection'
import { expandStateName } from '../utils/formatters'
import { searchPanel, type PanelQuestion, type PanelResult } from '../utils/searchPanel'
import type { Recent } from '../utils/recentSearches'

const WAIT_MS = 300

export interface SuggestionScope {
  stateCode?: string
  city?: string
  countyFips?: string
}

export function useSearchSuggestions({ query, open, scope, recent, fullText = false, types }: {
  query: string
  open: boolean
  scope: SuggestionScope
  recent: Recent[]
  fullText?: boolean
  /** One type the reader chose; without it the preview asks for its usual four. */
  types?: readonly string[]
}) {
  const { stateCode, city, countyFips } = scope
  const [debounced, setDebounced] = useState(query)
  useEffect(() => {
    const timer = setTimeout(() => setDebounced(query), WAIT_MS)
    return () => clearTimeout(timer)
  }, [query])

  const preview = useQuery<{ results: Record<string, PanelResult[] | undefined> }>({
    queryKey: ['search-preview', debounced, stateCode, city, countyFips, fullText, types?.join(',')],
    queryFn: async () => {
      const params: Record<string, unknown> = {
        q: debounced,
        // #4139: at most four types per pause in typing, so a preview sends at most eight queries.
        types: (types ?? PREVIEW_TYPES.filter((t) => !city || !TOWN_LEFT_OUT.includes(t))).join(','),
        limit: 3,
        per_type: 'true',
      }
      if (stateCode) params.state = stateCode
      if (countyFips) params.county_fips = countyFips
      else if (city) params.city = city
      if (fullText) params.full_text = 'true'
      return (await api.get('/search/', { params })).data
    },
    enabled: open && debounced.trim().length >= 2,
    staleTime: 5000,
  })
  const all = useQuery<PanelQuestion[]>({
    queryKey: ['search-start-questions'],
    queryFn: async () => (await api.get('/policy-question/')).data,
    staleTime: 60 * 60_000,
    enabled: open,
  })
  // The most discussed in the reader's state. There is no town list, so the heading names the state.
  const inState = useQuery<PanelQuestion[]>({
    queryKey: ['search-state-questions', stateCode],
    queryFn: async () => {
      const { data } = await api.get('/browse/top-items', { params: { entity_type: 'question', limit: 5, state: stateCode } })
      return (data.items ?? []).map((i: { entity_id: string; entity_name: string; transcript_count: number }) => ({
        question_id: i.entity_id,
        canonical_text: i.entity_name,
        discussion_meeting_count: i.transcript_count,
      }))
    },
    staleTime: 60 * 60_000,
    enabled: open && Boolean(stateCode),
  })

  const loading = query.trim().length >= 2 && (query !== debounced || preview.isFetching)
  const results = loading ? undefined : preview.data?.results
  const top = stateCode ? (inState.data ?? []) : all.data
  const where = stateCode ? expandStateName(stateCode) || stateCode : 'National'
  const panel = useMemo(
    () => searchPanel({ query, recent, questions: all.data ?? [], top, where, results }),
    [query, recent, all.data, top, where, results],
  )
  return { panel, loading }
}
