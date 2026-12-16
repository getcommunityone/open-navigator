/**
 * Google Analytics 4 events (#2323): the one way the app reports what readers do, so the actions can be measured as
 * conversions. Only known event names and parameter keys go out, with short coded values (a topic slug, a state code, an
 * action name). Never free text, a phone number, an email, a message or an address (AGENTS.md "Our users' data").
 *
 * GA itself is loaded by `index.html` only on a real host and only when the browser hasn't asked not to be tracked (Do Not
 * Track, Global Privacy Control); `shouldLoadAnalytics` is the same rule, tested here. Without GA, `track` does nothing.
 * The events, and which are marked as key events in GA Admin: web_docs/docs/development/analytics-events.md.
 */

/**
 * Key events (conversions) are one name per action (owner, 2026-12-07): the reader acting for themselves, and the same
 * action sent on behalf of someone else (`share_*`, with `method` = text, voice_script, copy or native). `send_text` also
 * fires for every text sent, with `content_type` saying what was sent; it overlaps the `share_*` events, so never add them up.
 * The rest (`select_content`, `map_drill`, `share`) are engagement, not conversions.
 */
export type ConversionEvent =
  | MeetingConversion
  | 'call_representative'
  | 'email_representative'
  | 'contact_shelter'
  | 'call_health_center'
  | 'add_to_home_screen'
  | 'add_ai_assistant'
  | 'share_representative'
  | 'share_shelter'
  | 'share_health_center'
  | 'send_text'
  | 'sign_up'
  | 'subscribe'
  /** #4059: the reader opened a question to a city in their email, phone or clipboard (`method`). */
  | 'ask_city'
  /** #4059: the API stored the city's reply a reader sent in. */
  | 'city_reply_sent'

/**
 * `subscribe` (#3569): one key event for every subscription, so the GA key-event cap holds. `content_type` says what was
 * followed. Fired only after the API confirms a new follow (its answer says `created`), never on the click and never for
 * a follow that was already there. Later kinds (topic_alert, place_alert, weekly_email, meeting_reminder) reuse it.
 */
export type SubscribeContentType = 'place' | 'leader' | 'topic'

/** Adding a meeting to a calendar, and sending it to someone, one pair per kind of meeting (#2325). */
export type MeetingConversion =
  | 'add_local_gov_meeting'
  | 'share_local_gov_meeting'
  | 'add_local_shelter_meeting'
  | 'share_local_shelter_meeting'
  | 'add_public_hearing'
  | 'share_public_hearing'
  | 'add_comment_deadline'
  | 'share_comment_deadline'
  | 'add_state_bill_action'
  | 'share_state_bill_action'
  | 'add_nonprofit_event'
  | 'share_nonprofit_event'
  | 'add_conference'
  | 'share_conference'

export type MeetingKind = 'meeting' | 'hearing' | 'deadline' | 'bill_action' | 'event' | 'conference'

const MEETING_NAME: Record<MeetingKind, string> = {
  meeting: 'local_gov_meeting',
  hearing: 'public_hearing',
  deadline: 'comment_deadline',
  bill_action: 'state_bill_action',
  event: 'nonprofit_event',
  conference: 'conference',
}

/**
 * The conversion pair for a meeting the reader adds to a calendar or sends to someone (#2325). An upcoming item's `kind`
 * picks it; a nonprofit event counts as a local shelter meeting only when the organization holding it is one of the served
 * shelter and housing resources (#2285), which the caller knows from the record, never from the event's wording.
 */
export function meetingConversion(kind: MeetingKind, isShelter = false): { add: MeetingConversion; share: MeetingConversion } {
  const name = kind === 'event' && isShelter ? 'local_shelter_meeting' : MEETING_NAME[kind]
  return { add: `add_${name}` as MeetingConversion, share: `share_${name}` as MeetingConversion }
}

/**
 * `donate_start` (#2348): the reader opened an Every.org donate link after an action (engagement). The completed donation is
 * the key event `donation_completed`, reported by the server from Every.org's webhook, never from the page.
 */
/**
 * `unsubscribe` (#3576): the reader stopped email from a stop link, after the API confirmed it. `content_type` is
 * `weekly_email`, `topic_alert` or `all_email`; never an id, a token or an address.
 */
export type AnalyticsEvent =
  | ConversionEvent
  | 'map_drill'
  | 'select_content'
  | 'share'
  | 'donate_start'
  | 'login'
  | 'unsubscribe'

/**
 * #2595: the sign-in the API's OAuth callback just finished, from its redirect (`auth=sign_up|login`, `auth_method=<provider>`).
 * `sign_up` (a new account) is a key event; `login` (an existing account) is engagement. GA4's recommended names, with only
 * the provider as `method`. Null without both parameters, for anything else, or when the callback reported an error.
 */
export function authEventFromSearch(search: string): { name: 'sign_up' | 'login'; method: string } | null {
  const q = new URLSearchParams(search)
  if (q.get('error') || !q.get('token')) return null
  const name = q.get('auth')
  const method = q.get('auth_method')
  if ((name !== 'sign_up' && name !== 'login') || !method || !/^[a-z0-9_-]{1,32}$/.test(method)) return null
  return { name, method }
}

/**
 * The GA client id from the `_ga` cookie ("GA1.1.123.456" -> "123.456"), so a donation reported later by the server lands
 * on the session whose action prompted it (#2348). Null without GA or the cookie.
 */
export function gaClientId(cookie: string = typeof document === 'undefined' ? '' : document.cookie): string | null {
  const m = cookie.match(/(?:^|;\s*)_ga=GA\d+\.\d+\.(\d{1,20}\.\d{1,20})(?:;|$)/)
  return m ? m[1]! : null
}

/** How an on-behalf action was sent. */
export type ShareMethod = 'text' | 'voice_script' | 'copy' | 'native'

export interface AnalyticsParams {
  topic?: string
  state_code?: string
  level?: string
  action?: string
  method?: string
  content_type?: string
  item_id?: string
  for_someone_else?: boolean
}

const KEYS: readonly (keyof AnalyticsParams)[] = ['topic', 'state_code', 'level', 'action', 'method', 'content_type', 'item_id', 'for_someone_else']
const MAX = 64
// A coded value: letters, digits, dashes, underscores, dots and colons. No spaces, so no sentences; no @ or +, so no emails.
const CODE = /^[A-Za-z0-9_.:-]+$/
// Seven or more digits in a value read as a phone number (or an id we don't need): dropped.
const MANY_DIGITS = /\d[\d\s().-]{5,}\d/

export function cleanParams(params: AnalyticsParams = {}): AnalyticsParams {
  const out: AnalyticsParams = {}
  for (const k of KEYS) {
    const v = (params as Record<string, unknown>)[k]
    if (k === 'for_someone_else') {
      if (typeof v === 'boolean') out.for_someone_else = v
      continue
    }
    if (typeof v !== 'string' || !v || v.length > MAX || !CODE.test(v) || MANY_DIGITS.test(v)) continue
    if (k === 'state_code') {
      if (/^[A-Za-z]{2}$/.test(v)) out.state_code = v.toUpperCase()
      continue
    }
    Object.assign(out, { [k]: v })
  }
  return out
}

/** The rule `index.html` applies before it loads GA. */
export function shouldLoadAnalytics(env: { hostname: string; doNotTrack: string | null | undefined; gpc: boolean | undefined }): boolean {
  const h = env.hostname
  if (h === 'localhost' || h === '127.0.0.1' || h === '[::1]' || h.endsWith('.local')) return false
  if (env.doNotTrack === '1' || env.doNotTrack === 'yes' || env.gpc === true) return false
  return true
}

type Gtag = (command: 'event', name: string, params: Record<string, unknown>) => void

export function track(name: AnalyticsEvent, params?: AnalyticsParams): void {
  if (typeof window === 'undefined') return
  const w = window as unknown as { gtag?: Gtag; __gaOn?: boolean }
  if (!w.__gaOn || typeof w.gtag !== 'function') return
  try {
    w.gtag('event', name, { ...cleanParams(params) })
  } catch {
    // Analytics never breaks the page.
  }
}
