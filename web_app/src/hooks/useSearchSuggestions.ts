// What a search box offers as the reader types, for the header's box and the search page's (one source, so they agree).
import { useEffect, useMemo, useState } from 'react'
import { keepPreviousData, useQuery } from '@tanstack/react-query'
import api from '../lib/api'
import { PREVIEW_TYPES } from '../lib/searchTabCounts'
import { TOWN_LEFT_OUT } from '../utils/searchSection'
import { expandStateName } from '../utils/formatters'
import { searchPanel, type PanelOption, type PanelQuestion, type PanelResult } from '../utils/searchPanel'
import { fetchTowns, mayNameTown } from '../utils/townSuggestions'
import type { Recent } from '../utils/recentSearches'

const WAIT_MS = 300

export interface SuggestionScope {
  stateCode?: string
  city?: string
  countyFips?: string
}

/** The towns to keep on screen while the next ones load: those whose name still starts with what is typed. */
export function stillMatching(towns: PanelOption[] | undefined, typed: string): PanelOption[] {
  const words = typed.trim().toLowerCase()
  return (towns ?? []).filter((t) => t.label.toLowerCase().startsWith(words))
}

/** What is typed, once the reader pauses, so a word is asked about once. */
export function usePaused(query: string): string {
  const [paused, setPaused] = useState(query)
  useEffect(() => {
    const timer = setTimeout(() => setPaused(query), WAIT_MS)
    return () => clearTimeout(timer)
  }, [query])
  return paused
}

/** The cache key of one town question, so a box that asks again on Enter doesn't ask the server twice. */
export const townsKey = (typed: string) => ['search-towns', typed.trim().toLowerCase()]

/**
 * The towns offered for what is typed (#5568): one source for the header's box, the search page's and Find your town
 * (#5601). Towns are looked for everywhere, whatever place the reader is in: typing a town's name is how they get to it.
 */
export function useTownOffers(query: string, paused: string, on: boolean) {
  const asked = on && mayNameTown(paused)
  const towns = useQuery<PanelOption[]>({
    queryKey: townsKey(paused),
    queryFn: () => fetchTowns(paused),
    enabled: asked,
    staleTime: 5 * 60_000,
    placeholderData: keepPreviousData,
  })
  const ready = query === paused && !towns.isPlaceholderData
  const offered = useMemo(
    () => (query.trim().length < 2 || !asked ? undefined : ready ? towns.data : stillMatching(towns.data, query)),
    [asked, ready, towns.data, query],
  )
  return {
    offered,
    looking: asked && towns.isFetching,
    /** The answer for exactly these words has come, and it names no town. */
    none: asked && ready && towns.isSuccess && towns.data.length === 0,
    failed: asked && ready && towns.isError,
  }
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
  const onlyTowns = types?.length === 1 && types[0] === 'jurisdictions'
  const { stateCode, city, countyFips } = scope
  const debounced = usePaused(query)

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
    // Towns have their own list below.
    enabled: open && debounced.trim().length >= 2 && !onlyTowns,
    staleTime: 5000,
  })
  const { offered, looking } = useTownOffers(query, debounced, open && (!types || onlyTowns))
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

  const typing = query.trim().length >= 2
  const loading = typing && (query !== debounced || preview.isFetching || looking)
  const results = query !== debounced || preview.isFetching ? undefined : preview.data?.results
  const top = stateCode ? (inState.data ?? []) : all.data
  const where = stateCode ? expandStateName(stateCode) || stateCode : 'National'
  const panel = useMemo(
    () => searchPanel({ query, recent, questions: all.data ?? [], top, where, results, towns: offered }),
    [query, recent, all.data, top, where, results, offered],
  )
  return { panel, loading }
}
