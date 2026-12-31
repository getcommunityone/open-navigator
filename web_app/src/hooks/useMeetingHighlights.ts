// The meeting sections a place shows (What's New, Contested, Raised Eyebrows): their data and the time window they share.
// Moved out of the home page so the Your town pages show the same cards (#4204). Home scopes by state and city, as the
// header does; a page about one government scopes by its jurisdiction_id, which is exact.
import { useMemo, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import api from '../lib/api'
import { fetchMeetings, type MeetingCard, type MeetingListParams } from '../api/meetings'
import { HOME_CARD_QUERY, fetchWidening } from '../utils/homeWindow'

export interface HighlightsScope {
  national?: boolean
  stateCode?: string
  city?: string
  /** One government, exactly (#4204); the state and city are then not sent. */
  jurisdictionId?: string
}

export const WHEN: { label: string; window: string }[] = [
  { label: 'Past month', window: 'month' },
  { label: 'Past 3 months', window: 'quarter' },
  { label: 'Past year', window: 'year' },
  { label: 'All time', window: 'all' },
]

// ---- /api/lenses response (the subset we render) ----
export interface LensActivity {
  icon: string
  value: string
  label: string
  query?: string
}
export interface LensCard {
  headline: string
  jurisdiction: string
  date?: string
  url?: string
  // The same /api/lenses cards also carry per-card stat chips ("5–4 Vote",
  // "1 Views raised") and a state code — rendered by the LensCarousel.
  stats: { value: string; label: string; tone?: 'plain' | 'green' | 'amber' | 'red' | 'blue' | 'purple' }[]
  badge?: string
  state_code?: string
  state?: string
}
export interface LensBlock {
  id: string
  label: string
  placeholder: boolean
  cards: LensCard[]
}
export interface LensesResp {
  lenses: LensBlock[]
  activity: LensActivity[]
  /** The window the cards cover: the requested one, or what `auto` resolved to (#1045). */
  window?: string
  location_label?: string
}

/** The query params for a scope: the place's id alone, else the state and city, else none (national). */
export function highlightsParams(scope: HighlightsScope): Record<string, string> {
  if (scope.jurisdictionId) return { jurisdiction_id: scope.jurisdictionId }
  const params: Record<string, string> = {}
  if (!scope.national && scope.stateCode) params.state = scope.stateCode
  if (!scope.national && scope.city) params.city = scope.city
  return params
}

/** Query params for the highlights meeting strip (#5343). National scope uses `interesting` so Home shows analysed meetings with decisions instead of unread recordings. */
export function recentMeetingsParams(scope: HighlightsScope): MeetingListParams {
  const national = scope.national ?? false
  return {
    state: scope.jurisdictionId || national ? undefined : scope.stateCode || undefined,
    city: scope.jurisdictionId || national ? undefined : scope.city || undefined,
    jurisdictionId: scope.jurisdictionId,
    sort: national ? 'interesting' : 'recent',
    limit: 6,
  }
}

/** No disputed decision in this window. "Minutes compared" doesn't count: it ignores the window, so its cards are in every one,
 *  and one of them used to stop the widening while Disputed decisions was still empty (#5824). */
export function noDisputed(d: LensesResp): boolean {
  const l = d.lenses?.find((x) => x.id === 'contested')
  return !l || l.placeholder || l.cards.length === 0
}

export function useMeetingHighlights(scope: HighlightsScope) {
  const { jurisdictionId } = scope
  const national = scope.national ?? false
  const { stateCode, city } = scope
  // null until the reader picks a window: the lenses ask for `auto`, the narrowest window that has decisions for the
  // place, and the chip for the window the API resolved to is highlighted (#1045), so an Alabama reader whose newest
  // analysed decision is months old isn't greeted by an empty "Past month".
  const [pickedWhen, setWhen] = useState<(typeof WHEN)[number] | null>(null)

  // A window with no disputed decision widens on its own (month -> 3 months -> year -> all time, #1877, #5824); the
  // reply carries the window it covers, and `widenedFrom` says what was asked first so the card can say so.
  const {
    data: lensesData,
    isPending: lensesPending,
    isError: lensesError,
    refetch: refetchLenses,
  } = useQuery<LensesResp & { widenedFrom?: string }>({
    queryKey: ['home-v9-lenses', national, stateCode, city, pickedWhen?.window ?? 'auto', jurisdictionId ?? null],
    queryFn: async () => {
      const start = pickedWhen?.window ?? 'auto'
      const r = await fetchWidening<LensesResp>(
        start,
        (window) => api.get('/lenses', { params: { window, ...highlightsParams(scope) } }).then((res) => res.data),
        noDisputed,
        (d) => d.window,
      )
      return { ...r.data, window: r.data.window ?? r.window, widenedFrom: r.widened ? r.requested : undefined }
    },
    staleTime: 5 * 60 * 1000,
    ...HOME_CARD_QUERY,
  })
  // The window the shown cards cover: the reader's pick, else what `auto` resolved to.
  const when: { label: string; window: string } = pickedWhen ??
    WHEN.find((w) => w.window === lensesData?.window) ??
    (lensesData?.window === 'fiveyear'
      ? { label: 'Past 5 years', window: 'fiveyear' }
      : { label: 'Recent', window: lensesData?.window ?? 'auto' })

  // ── Recent meetings (REAL /api/meetings, sort=recent) ──
  // Fallback content for the Contested / Raised Eyebrows lenses: when this place
  // has analyzed transcripts but no lens activity yet (no contested votes or
  // flagged patterns surfaced), we'd otherwise show two empty "No activity"
  // cards. Instead we show the most recent meetings here — a real, useful
  // signal — and hide the empty lens sections. Always a small page; only
  // actually rendered when both lenses come back empty.
  const { data: recentMeetingsData, isPending: recentPending, isError: recentError } = useQuery<MeetingCard[]>({
    queryKey: ['home-v9-recent-meetings', national, stateCode, city, jurisdictionId ?? null],
    queryFn: () => fetchMeetings(recentMeetingsParams(scope)).then((r) => r.items),
    staleTime: 5 * 60 * 1000,
    ...HOME_CARD_QUERY,
  })
  const recentMeetings = recentMeetingsData ?? []
  const lensById = useMemo(() => {
    const m: Record<string, LensBlock> = {}
    for (const l of lensesData?.lenses ?? []) m[l.id] = l
    return m
  }, [lensesData])

  return { when, setWhen, lensesData, lensesPending, lensesError, refetchLenses, lensById, recentMeetings, recentPending, recentError }
}

export type MeetingHighlightsData = ReturnType<typeof useMeetingHighlights>
