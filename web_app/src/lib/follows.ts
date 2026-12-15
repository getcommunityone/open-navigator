/**
 * Follow a place, a local leader or a topic (#3569). The API is `api/routes/follows.py`:
 * `POST /follows`, `DELETE /follows?target_type=&target_id=`, `GET /follows` (sign-in required) and the public
 * `GET /follows/count`. Ids are stable ids: a place's `jurisdiction_id`, an official's person id (the one `/person/:id`
 * uses), a topic slug. Never a list position.
 *
 * Counts are the server's real numbers, fetched for signed-in readers only (anonymous views never wake the database).
 * When the count isn't fetched or can't be loaded (signed out, an error, or a target the API doesn't serve), `count`
 * stays null and nothing is shown: never a stand-in number (CLAUDE.md "No Fabricated Data").
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import api from './api'
import { track, type SubscribeContentType } from './analytics'

export type FollowTargetType = SubscribeContentType

export interface FollowState {
  target_type: FollowTargetType
  target_id: string
  following: boolean
  follower_count: number
  created: boolean
}

export interface FollowItem {
  target_type: FollowTargetType
  target_id: string
  label: string | null
  url: string | null
  created_at: string | null
}

export interface FollowCount {
  target_type: FollowTargetType
  target_id: string
  follower_count: number
}

export const followKeys = {
  count: (t: FollowTargetType, id: string) => ['follows', 'count', t, id] as const,
  mine: (t: FollowTargetType, id: string) => ['follows', 'mine', t, id] as const,
  list: (t?: FollowTargetType) => ['follows', 'list', t ?? 'all'] as const,
}

function query(t: FollowTargetType, id: string): string {
  return new URLSearchParams({ target_type: t, target_id: id }).toString()
}

export async function fetchFollowCount(t: FollowTargetType, id: string): Promise<FollowCount> {
  return (await api.get<FollowCount>('/follows/count', { params: { target_type: t, target_id: id } })).data
}

export async function fetchMyFollows(t?: FollowTargetType, id?: string): Promise<FollowItem[]> {
  const res = await api.get<{ follows: FollowItem[] }>('/follows', { params: { target_type: t, target_id: id } })
  return res.data.follows
}

export async function followTarget(t: FollowTargetType, id: string): Promise<FollowState> {
  return (await api.post<FollowState>('/follows', { target_type: t, target_id: id })).data
}

export async function unfollowTarget(t: FollowTargetType, id: string): Promise<FollowState> {
  return (await api.delete<FollowState>(`/follows?${query(t, id)}`)).data
}

/** The GA `subscribe` event, only for a follow the server just stored. */
export function reportSubscribe(state: FollowState, stateCode?: string | null): void {
  if (!state.created) return
  track('subscribe', {
    content_type: state.target_type,
    item_id: state.target_id,
    ...(stateCode ? { state_code: stateCode } : {}),
  })
}

export interface UseFollow {
  /** Real follower count, or null when signed out, while loading, on error, or for a target the API doesn't serve. */
  count: number | null
  /** False when the API says the target doesn't exist (404, checked for signed-in readers): callers hide the button. */
  available: boolean
  following: boolean
  busy: boolean
  error: boolean
  toggle: () => void
}

export function useFollow(
  targetType: FollowTargetType,
  targetId: string | null | undefined,
  opts: {
    signedIn: boolean
    stateCode?: string | null
    showCount?: boolean
    /** Known from a list the page already loaded (People Finder): skips the per-target status call. */
    following?: boolean
  },
): UseFollow {
  const qc = useQueryClient()
  const id = (targetId ?? '').trim()
  const enabled = id.length > 0

  const countQ = useQuery({
    queryKey: followKeys.count(targetType, id),
    queryFn: () => fetchFollowCount(targetType, id),
    // Signed-in readers only: an anonymous page view (or a crawler running the page) never wakes the database for a
    // count, so a cached page stays database-free (#3544, #3547). Signed out, no count is shown, never a stand-in.
    enabled: enabled && opts.showCount !== false && opts.signedIn,
    retry: false,
    staleTime: 30_000,
  })
  const mineQ = useQuery({
    queryKey: followKeys.mine(targetType, id),
    queryFn: async () => (await fetchMyFollows(targetType, id)).length > 0,
    enabled: enabled && opts.signedIn && opts.following === undefined,
    retry: false,
    staleTime: 30_000,
  })

  const apply = (state: FollowState) => {
    qc.setQueryData(followKeys.mine(targetType, id), state.following)
    qc.setQueryData<FollowCount>(followKeys.count(targetType, id), {
      target_type: targetType,
      target_id: id,
      follower_count: state.follower_count,
    })
    qc.invalidateQueries({ queryKey: ['follows', 'list'] })
  }

  const followM = useMutation({
    mutationFn: () => followTarget(targetType, id),
    onSuccess: (state) => {
      apply(state)
      reportSubscribe(state, opts.stateCode)
    },
  })
  const unfollowM = useMutation({
    mutationFn: () => unfollowTarget(targetType, id),
    onSuccess: apply,
  })

  // After a click the cache holds the server's answer; before it, the page's list (if given) or the status call.
  const following = opts.signedIn && (mineQ.data !== undefined ? mineQ.data === true : opts.following === true)
  const status = (countQ.error as { response?: { status?: number } } | null)?.response?.status
  return {
    count: countQ.data ? countQ.data.follower_count : null,
    available: status !== 404,
    following,
    busy: followM.isPending || unfollowM.isPending,
    error: followM.isError || unfollowM.isError,
    toggle: () => {
      if (!enabled) return
      if (following) unfollowM.mutate()
      else followM.mutate()
    },
  }
}
