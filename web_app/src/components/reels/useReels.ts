// The reels for a set of topics: their meetings (`/api/topics/{id}/meetings`), then each meeting's speaker turns
// (`/api/meetings/{id}/turns`) for the clip's end. Turns are asked for a few meetings at a time.
import { useQueries } from '@tanstack/react-query'
import { fetchTopicMeetings } from '../../api/topics'
import api from '../../lib/api'
import { clipWindow, interleave, reelCandidate, type Reel, type ReelCandidate, type Turn } from '../../utils/reels'

export interface ReelTopic {
  slug: string
  topicId: number
  name: string
}

export function useReels(topics: readonly ReelTopic[], count: number) {
  const lists = useQueries({
    queries: topics.map((t) => ({
      queryKey: ['reels', 'topic', t.topicId],
      queryFn: async (): Promise<ReelCandidate[]> => {
        const data = await fetchTopicMeetings(t.topicId, { limit: 12 })
        return data.items.flatMap((m) => reelCandidate(m, t.slug, t.name) ?? [])
      },
      staleTime: 10 * 60_000,
      retry: 1,
    })),
  })
  const listing = lists.some((q) => q.isPending)
  const candidates = listing ? [] : interleave(lists.map((q) => q.data ?? []))
  const turns = useQueries({
    queries: candidates.slice(0, count).map((c) => ({
      queryKey: ['meeting-turns', c.meetingId],
      queryFn: async () => (await api.get<Turn[]>(`/meetings/${c.meetingId}/turns`)).data,
      staleTime: 10 * 60_000,
      retry: 1,
    })),
  })
  // In order, up to the first one still loading, so a reel never moves once shown.
  const reels: Reel[] = []
  let checking = false
  for (let i = 0; i < turns.length; i++) {
    if (turns[i].isPending) {
      checking = true
      break
    }
    const data = turns[i].data
    const clip = Array.isArray(data) ? clipWindow(data, candidates[i].start) : null
    if (clip) reels.push({ ...candidates[i], start: clip.start, end: clip.end })
  }
  return {
    reels,
    pending: listing || checking,
    failed: topics.length > 0 && !listing && lists.every((q) => q.isError),
    /** More meetings are waiting to be checked. */
    more: candidates.length > count,
  }
}
