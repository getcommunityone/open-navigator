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
 *
 * Undo (#5593): every follow and unfollow shows a message with Undo (`lib/notice.ts`). Undoing a follow takes it out only
 * when that press stored it. Undoing an unfollow follows again with the email setting the follow had.
 */
import { useIsMutating, useMutation, useQuery, useQueryClient, type QueryClient } from '@tanstack/react-query'
import api from './api'
import { emailPrefsKey, fetchEmailPrefs, type EmailPrefs } from './emailPrefs'
import { clearNotice, showNotice, type NoticeContent } from './notice'
import { siteAlertsKey } from './siteAlerts'
import { track, type FollowKind } from './analytics'
import { SUBSCRIPTIONS_PATH } from '../utils/headerPlace'
import { topicPhrase } from '../utils/rankings'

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
  /** A follow, an unfollow or an Undo on its way: every button for the target waits for it. */
  change: (t: FollowTargetType, id: string) => ['follows', 'change', t, id] as const,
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

/** What a press of Follow is about: the server's key, and the name the message says. */
export interface FollowTarget {
  type: FollowTargetType
  id: string
  name?: string | null
  stateCode?: string | null
}

const SETTINGS_LINK = { to: SUBSCRIPTIONS_PATH, label: 'Settings' }

function called({ type, name }: FollowTarget): string {
  if (!name) return type === 'leader' ? 'this official' : `this ${type}`
  // The sentence brings its own full stop: "Following Pat Test Jr."
  return type === 'topic' ? topicPhrase(name) : name.replace(/\.$/, '')
}

const emailOn = (s: FollowState): boolean => (s.target_type === 'topic' ? s.topic_alerts : s.weekly_email)

/** Whether a place's weekly email, or a topic's alerts, now come. `allOff`: the reader stopped all our email. */
function emailWords(type: FollowTargetType, on: boolean, allOff: boolean): string {
  if (type === 'leader') return ''
  if (type === 'topic') return on ? ' Its alerts are on.' : ' Its alerts are off.'
  if (!on) return ' Its weekly email is off.'
  return allOff ? ' You stopped all email from us, so its weekly email won’t come.' : ' Its weekly email is on.'
}

/** The server's answer into every cache a button, a switch or a list reads. */
async function applyFollow(qc: QueryClient, s: FollowState): Promise<void> {
  const { target_type: type, target_id: id } = s
  const mine = followKeys.mine(type, id)
  const count = followKeys.count(type, id)
  // A read that began before the change would put the old answer back.
  await Promise.all([mine, count].map((queryKey) => qc.cancelQueries({ queryKey })))
  qc.setQueryData(mine, s.following)
  qc.setQueryData<FollowCount>(count, { target_type: type, target_id: id, follower_count: s.follower_count })
  if (type !== 'leader') {
    await qc.cancelQueries({ queryKey: followKeys.notify(type, id) })
    qc.setQueryData(followKeys.notify(type, id), emailOn(s))
  }
  if (!s.following) {
    for (const key of [followKeys.list(), followKeys.list(type)]) {
      qc.setQueryData<FollowItem[]>(key, (old) => old?.filter((f) => f.target_type !== type || f.target_id !== id))
    }
  }
  void qc.invalidateQueries({ queryKey: ['follows', 'list'] })
  void qc.invalidateQueries({ queryKey: siteAlertsKey }) // what the reader is alerted to changed (#4295)
}

/** Runs a change outside a component, seen by every button for the target as one on its way. Offline, it fails and says so. */
export function runFollowChange<T>(qc: QueryClient, t: FollowTarget, change: () => Promise<T>): Promise<T> {
  const mutation = qc.getMutationCache().build(qc, { mutationKey: followKeys.change(t.type, t.id), mutationFn: change, networkMode: 'always' })
  return mutation.execute(undefined)
}

/**
 * An Undo that met an error: read what is true now and show it on the buttons. The server can have done the work and only
 * its answer been lost, so it says "couldn't" only when what is true isn't what Undo was for. `wanted`: the follow with its
 * email on or off, or null for no follow.
 */
async function undoFailed(qc: QueryClient, t: FollowTarget, wanted: boolean | null): Promise<void> {
  const item = await fetchMyFollows(t.type, t.id).then((f) => f[0] ?? null, () => undefined)
  if (item === undefined) {
    void qc.invalidateQueries({ queryKey: ['follows'] })
    showNotice({ text: `We couldn’t undo that. Check whether you follow ${called(t)} in Settings.`, link: SETTINGS_LINK })
    return
  }
  qc.setQueryData(followKeys.mine(t.type, t.id), item !== null)
  if (t.type !== 'leader') qc.setQueryData(followKeys.notify(t.type, t.id), item?.notify ?? false)
  void qc.invalidateQueries({ queryKey: ['follows', 'list'] })
  void qc.invalidateQueries({ queryKey: followKeys.count(t.type, t.id) })
  void qc.invalidateQueries({ queryKey: siteAlertsKey })
  if ((item?.notify ?? null) === wanted) return
  const allOff = qc.getQueryData<EmailPrefs>(emailPrefsKey)?.all_off === true
  showNotice(
    item
      ? { text: `We couldn’t undo that. You follow ${called(t)}.${emailWords(t.type, item.notify, allOff)}`, link: SETTINGS_LINK }
      : { text: `We couldn’t undo that. You don’t follow ${called(t)}.` },
  )
}

const undoFollow = (qc: QueryClient, t: FollowTarget) => () =>
  runFollowChange(qc, t, async () => {
    try {
      await applyFollow(qc, await unfollowTarget(t.type, t.id))
    } catch {
      await undoFailed(qc, t, null)
    }
  })

/** Follow again with the email as it was. If the email can't be put back, the follow doesn't stay either (#5593). */
const undoUnfollow = (qc: QueryClient, t: FollowTarget, email: boolean) => () =>
  runFollowChange(qc, t, async () => {
    const putEmailBack = async () => {
      if (t.type === 'leader') return
      try {
        await setFollowNotify(t.type, t.id, email)
      } catch (e) {
        await unfollowTarget(t.type, t.id)
        throw e
      }
    }
    try {
      let state = await followTarget(t.type, t.id).catch(async (lost: unknown) => {
        // The answer can be lost after the server stored the follow, and a new follow has its email on.
        if (!email) await putEmailBack()
        throw lost
      })
      // Not `created`: followed again somewhere else since, with the setting chosen there.
      if (t.type !== 'leader' && state.created && emailOn(state) !== email) {
        await putEmailBack()
        state = { ...state, ...(t.type === 'topic' ? { topic_alerts: email } : { weekly_email: email }) }
      }
      await applyFollow(qc, state)
    } catch {
      await undoFailed(qc, t, email)
    }
  })

/** The message after a follow: what is on now, and Undo when this press stored it. */
async function sayFollowed(qc: QueryClient, t: FollowTarget, state: FollowState): Promise<void> {
  const on = emailOn(state)
  // A reader who stopped all email gets none, whatever the follow says. Not known: the server's answer stands.
  const allOff =
    t.type === 'place' && on
      ? await qc.fetchQuery({ queryKey: emailPrefsKey, queryFn: fetchEmailPrefs, staleTime: 30_000, retry: false }).then((p) => p.all_off === true, () => false)
      : false
  const said: NoticeContent = { text: `${state.created ? 'Following' : 'You already follow'} ${called(t)}.${emailWords(t.type, on, allOff)}` }
  if (state.created) said.undo = undoFollow(qc, t)
  if (t.type !== 'leader' && (!on || allOff)) said.link = SETTINGS_LINK
  showNotice(said)
}

/** One press of Follow, from a button, Reels or the return from signing in: sent, counted and said once. */
export async function pressFollow(qc: QueryClient, t: FollowTarget): Promise<FollowState> {
  const state = await followTarget(t.type, t.id)
  await applyFollow(qc, state)
  reportSubscribe(state, t.stateCode)
  await sayFollowed(qc, t, state)
  return state
}

export async function pressUnfollow(qc: QueryClient, t: FollowTarget): Promise<FollowState> {
  // The email setting Undo puts back is the server's, read now: this page may have read it before a change made elsewhere.
  // When it can't be read there is no Undo, rather than one that guesses.
  const item = await fetchMyFollows(t.type, t.id).then((f) => f[0], () => undefined)
  const state = await unfollowTarget(t.type, t.id)
  await applyFollow(qc, state)
  showNotice({
    text: `Unfollowed ${called(t)}.${item?.notify ? emailWords(t.type, false, false) : ''}`,
    undo: item && undoUnfollow(qc, t, item.notify),
  })
  return state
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
    /** For the message after a press. */
    name?: string | null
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

  const target: FollowTarget = { type: targetType, id, name: opts.name, stateCode: opts.stateCode }
  const mutationKey = followKeys.change(targetType, id)
  const followM = useMutation({ mutationKey, mutationFn: () => pressFollow(qc, target) })
  const unfollowM = useMutation({ mutationKey, mutationFn: () => pressUnfollow(qc, target) })
  // This button, another one for the same target, or an Undo.
  const changing = useIsMutating({ mutationKey }) > 0

  // After a click the cache holds the server's answer; before it, the page's list (if given) or the status call.
  const following = opts.signedIn && (mineQ.data !== undefined ? mineQ.data === true : opts.following === true)
  const status = (countQ.error as { response?: { status?: number } } | null)?.response?.status
  return {
    count: countQ.data ? countQ.data.follower_count : null,
    available: status !== 404,
    following,
    busy: changing,
    error: followM.isError || unfollowM.isError,
    toggle: () => {
      if (!enabled || changing) return
      followM.reset()
      unfollowM.reset()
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
      clearNotice() // "Its weekly email is on" would now be untrue (#5593)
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
 * the account's address is already known. A press that also followed the town says so, with Undo (#5593).
 */
export function useSubscribeWeekly(jurisdictionId: string, name?: string | null) {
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
      if (follow.created) void sayFollowed(qc, { type: 'place', id: jurisdictionId, name }, follow)
      else clearNotice() // "Its weekly email is off" would now be untrue
    },
  })
}
