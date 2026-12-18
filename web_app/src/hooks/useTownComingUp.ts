// What a town's Coming up lists, on its front page and on home (release review v1.0.0-rc.1, 2026-12-18).
import { useQuery } from '@tanstack/react-query'
import type { EditionDetail } from '../api/editions'
import { fetchTownUpcomingMeetings } from '../api/townUpcomingMeetings'
import { comingUp, linesComingUp, meetingsComingUp, type ComingUpItem } from '../utils/townFront'

/**
 * A place's posted meetings, with their time and room: the same list as its Meetings tab (GET
 * /api/places/{id}/upcoming-meetings, #4400), under the same query key, so it is fetched once. A county edition lists the
 * places in it, so it keeps the newest edition's agenda items. Empty until `ready`, so a county's list doesn't flash a
 * place's list while its edition loads.
 */
export function useTownComingUp({ id, rollup, newest, today, ready }: {
  id: string | undefined
  rollup: boolean
  newest: EditionDetail | null | undefined
  today: string
  ready: boolean
}): ComingUpItem[] {
  const meetings = useQuery({
    queryKey: ['town-upcoming-meetings', id],
    queryFn: () => fetchTownUpcomingMeetings(id!),
    staleTime: 10 * 60_000,
    enabled: Boolean(id) && !rollup,
  })
  if (!ready) return []
  return rollup ? linesComingUp(comingUp(newest, today)) : meetingsComingUp(meetings.data?.items, today)
}
