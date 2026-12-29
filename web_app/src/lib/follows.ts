/**
 * Follow a place, a local leader or a topic (#3569). The API is `api/routes/follows.py`:
 * `POST /follows`, `DELETE /follows?target_type=&target_id=`, `GET /follows` (sign-in required) and the public
 * `GET /follows/count`. Ids are stable ids: a place's `jurisdiction_id`, an official's person id (the one `/person/:id`
 * uses), a topic slug. Never a list position.
 *
 * Counts are the server's real numbers, fetched for signed-in readers only (anonymous views never wake the database).
 * When the count isn't fetched or can't be loaded (signed out, an error, or a target the API doesn't serve), `count`
 * stays null and nothing is shown: never a stand-in number (CLAUDE.md "No Fabricated Data").
 *
 * Weekly email (#3577): a new place follow turns that place's weekly email on (`weekly_email: true` in the answer), and
 * `PUT /follows/notify` turns it off or on again. The reader's current setting is the `notify` of their follow; it is
 * cached under `followKeys.notify` and comes only from the server, never assumed.
 *
 * Topic alerts (#3578): a new topic follow turns that topic's alerts on the same way (`topic_alerts: true`), and the
 * same `PUT /follows/notify` turns them off or on. Alerts go only for confirmed agenda items in a place the reader
 * follows; they land in the Monday email unless the reader chose daily (`lib/emailPrefs.ts`).
 */
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import api from './api'
import { siteAlertsKey } from './siteAlerts'
import { track, type FollowKind } from './analytics'

/** A neighborhood is saved on its own (`lib/myNeighborhood.ts`): it has no public follower count. */
export type FollowTargetType = Exclude<FollowKind, 'neighborhood'>

export interface FollowState {
  target_type: FollowTargetType
  target_id: string
  following: boolean
  follower_count: number
  created: boolean
  /** True when the reader gets this place's weekly email (#3577); false for a leader or a topic. */
  weekly_email: boolean
  /** True when the reader gets alerts for this topic (#3578); false for a place or a leader. */
  topic_alerts: boolean
}

export interface FollowItem {
  target_type: FollowTargetType
  target_id: string
  label: string | null
  url: string | null
  created_at: string | null
  /** A place: its weekly email is on. A topic: its alerts are on (#3577). */
  notify: boolean
  /** What kind of place it is (#5524): city, town, county, school_district or state. Null for a leader or a topic. */
  place_type?: string | null
}

/** Follows that can send email: a place's weekly email, a topic's alerts. */
export type NotifyTargetType = 'place' | 'topic'

export interface NotifyState {
  target_type: NotifyTargetType
  target_uid: string
  on: boolean
  /** True only when this call turned it on or off: GA fires on it, so a repeat click is never counted twice. */
  changed: boolean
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
  /** Whether the reader's follow of a place (or topic) has email on: the server's `notify`. */
  notify: (t: NotifyTargetType, id: string) => ['follows', 'notify', t, id] as const,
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

/** Turn one followed place's weekly email (or one followed topic's alerts) on or off. 404 when not followed. */
export async function setFollowNotify(t: NotifyTargetType, id: string, on: boolean): Promise<NotifyState> {
  return (await api.put<NotifyState>('/follows/notify', { target_type: t, target_uid: id, on })).data
}

/**
 * The GA `follow` event, only for a follow the server just stored. A new place follow that the server says turned the weekly
 * email on also sends `subscribe_town_newsletter` (#3577), and a new topic follow that turned its alerts on also sends
 * `set_alert` (#3578). Neither carries an id. Names: #4121.
 */
export function reportSubscribe(state: FollowState, stateCode?: string | null): void {
  if (!state.created) return
  track('follow', {
    content_type: state.target_type,
    item_id: state.target_id,
    ...(stateCode ? { state_code: stateCode } : {}),
  })
  if (state.target_type === 'place' && state.weekly_email) reportTurnedOn('place')
  if (state.target_type === 'topic' && state.topic_alerts) reportTurnedOn('topic')
}

/** A followed place's notice is its weekly email; a followed topic's is its alerts. */
function reportTurnedOn(t: NotifyTargetType): void {
  if (t === 'place') track('subscribe_town_newsletter')
  else track('set_alert', { content_type: 'topic' })
}

const EMAIL_CONTENT: Record<NotifyTargetType, string> = { place: 'weekly_email', topic: 'topic_alert' }

/** GA after the server changed an email setting: the sign-up when turned on, `unsubscribe` when turned off. No id. */
export function reportNotify(state: NotifyState): void {
  if (!state.changed) return
  if (state.on) reportTurnedOn(state.target_type)
  else track('unsubscribe', { content_type: EMAIL_CONTENT[state.target_type] })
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
    queryFn: async () => {
      const items = await fetchMyFollows(targetType, id)
      // The same answer says whether a followed place's weekly email is on: one call for both.
      if (targetType !== 'leader' && items[0]) qc.setQueryData(followKeys.notify(targetType, id), items[0].notify)
      return items.length > 0
    },
    enabled: enabled && opts.signedIn && opts.following === undefined,
    retry: false,
    staleTime: 30_000,
  })

  const apply = (state: FollowState) => {
    qc.setQueryData(followKeys.mine(targetType, id), state.following)
    if (targetType === 'place') qc.setQueryData(followKeys.notify('place', id), state.weekly_email)
    if (targetType === 'topic') qc.setQueryData(followKeys.notify('topic', id), state.topic_alerts)
    qc.setQueryData<FollowCount>(followKeys.count(targetType, id), {
      target_type: targetType,
      target_id: id,
      follower_count: state.follower_count,
    })
    qc.invalidateQueries({ queryKey: ['follows', 'list'] })
    qc.invalidateQueries({ queryKey: siteAlertsKey }) // what the reader is alerted to changed (#4295)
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

export interface UseFollowNotify {
  /** The server's setting, or null while unknown (loading, or an error): the switch is then not shown. */
  on: boolean | null
  /** The setting could not be read, so `on` stays null. */
  unread: boolean
  busy: boolean
  error: boolean
  set: (on: boolean) => void
}

/**
 * A followed place's weekly email switch (#3577). `known` is the setting when the page already has it (Settings lists
 * it); otherwise it is read from the reader's follow. GA fires only after the server says it changed.
 */
export function useFollowNotify(
  targetType: NotifyTargetType,
  targetId: string | null | undefined,
  opts: { enabled: boolean; known?: boolean },
): UseFollowNotify {
  const qc = useQueryClient()
  const id = (targetId ?? '').trim()
  const key = followKeys.notify(targetType, id)
  const q = useQuery({
    queryKey: key,
    queryFn: async () => (await fetchMyFollows(targetType, id))[0]?.notify ?? false,
    enabled: opts.enabled && id.length > 0 && opts.known === undefined,
    retry: false,
    staleTime: 30_000,
  })
  const m = useMutation({
    mutationFn: (on: boolean) => setFollowNotify(targetType, id, on),
    onSuccess: (state) => {
      qc.setQueryData(key, state.on)
      qc.invalidateQueries({ queryKey: ['follows', 'list'] })
      qc.invalidateQueries({ queryKey: siteAlertsKey }) // what the reader is alerted to changed (#4295)
      reportNotify(state)
    },
  })
  // With the page's own value (Settings' list): this switch's own click wins, then that value, which is refetched after every
  // change and so is fresher than a cache another page filled. Without one: the reader's follow, which holds this switch's
  // answer and also a later one from `useSubscribeWeekly`, so off and then on again reads as on (#5566).
  const on = opts.known !== undefined ? (m.data ? m.data.on : opts.known) : (q.data ?? null)
  return {
    on,
    unread: on === null && q.isError,
    busy: m.isPending,
    error: m.isError,
    set: (next: boolean) => {
      if (id) m.mutate(next)
    },
  }
}

/**
 * A signed-in reader subscribes to a town's weekly email (#5385): follow the place, and turn its email on when it was
 * followed with the email off. It succeeds only when the server says the email is on. No confirmation email is needed:
 * the account's address is already known.
 */
export function useSubscribeWeekly(jurisdictionId: string) {
  const qc = useQueryClient()
  return useMutation({
    mutationFn: async () => {
      const follow = await followTarget('place', jurisdictionId)
      if (follow.weekly_email) return { follow, notify: null }
      const notify = await setFollowNotify('place', jurisdictionId, true)
      if (!notify.on) throw new Error('weekly email not turned on')
      return { follow, notify }
    },
    onSuccess: ({ follow, notify }) => {
      qc.setQueryData(followKeys.mine('place', jurisdictionId), true)
      qc.setQueryData(followKeys.notify('place', jurisdictionId), true)
      qc.invalidateQueries({ queryKey: ['follows', 'list'] })
      qc.invalidateQueries({ queryKey: followKeys.count('place', jurisdictionId) })
      qc.invalidateQueries({ queryKey: siteAlertsKey })
      reportSubscribe(follow)
      if (notify) reportNotify(notify)
    },
  })
}
