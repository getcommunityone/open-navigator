// What a town's Coming up lists, on its front page and on home (release review v1.0.0-rc.1, 2026-12-18).
import { useQuery, useQueryClient } from '@tanstack/react-query'
import type { EditionDetail } from '../api/editions'
import { fetchTownUpcomingMeetings } from '../api/townUpcomingMeetings'
import { comingUp, linesComingUp, meetingsComingUp, type ComingUpItem } from '../utils/townFront'

export interface TownComingUp {
  items: ComingUpItem[]
  isPending: boolean
  isError: boolean
  refetch: () => void
}

/**
 * A place's posted meetings, with their time and room: the same list as its Meetings tab (GET
 * /api/places/{id}/upcoming-meetings, #4400), under the same query key, so it is fetched once. A county edition lists the
 * places in it, so it keeps the newest edition's agenda items and does not fetch. Empty until `ready`, so a county's list
 * doesn't flash a place's list while its edition loads. A failed fetch is `isError`, not an empty list (#4620).
 */
export function useTownComingUp({ id, rollup, newest, today, ready }: {
  id: string | undefined
  rollup: boolean
  newest: EditionDetail | null | undefined
  today: string
  ready: boolean
}): TownComingUp {
  const qc = useQueryClient()
  const meetings = useQuery({
    queryKey: ['town-upcoming-meetings', id],
    queryFn: () => fetchTownUpcomingMeetings(id!),
    staleTime: 10 * 60_000,
    enabled: Boolean(id) && !rollup,
  })
  const refetch = () => {
    void meetings.refetch()
  }
  if (!ready) return { items: [], isPending: true, isError: false, refetch }
  if (rollup) return { items: linesComingUp(comingUp(newest, today)), isPending: false, isError: false, refetch }
  if (!id) return { items: [], isPending: false, isError: false, refetch }
  const cached = qc.getQueryState<{ items?: Parameters<typeof meetingsComingUp>[0] }>(['town-upcoming-meetings', id])
  if (meetings.isError || cached?.status === 'error') return { items: [], isPending: false, isError: true, refetch }
  if (meetings.isPending && cached?.status !== 'success') return { items: [], isPending: true, isError: false, refetch }
  return {
    items: meetingsComingUp(meetings.data?.items ?? cached?.data?.items, today),
    isPending: false,
    isError: false,
    refetch,
  }
}
