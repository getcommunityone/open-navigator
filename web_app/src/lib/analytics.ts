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
 * The key events (conversions) GA receives from the page (#4121, owner 2026-12-16). GA allows 30 per property, so there is one
 * name per kind of conversion, and `content_type` says which one it was. `donation_completed` is the server's.
 * `python -m hosting.analytics.key_events` reads this type and marks these names in GA, so keep one quoted name per line.
 */
export type KeyEvent =
  /** The reader acted for themselves; `content_type` is the `ConversionAction`. */
  | 'take_action'
  /** The same on behalf of someone else (`share_*`), with `method` = text, voice_script, copy or native. */
  | 'share_action'
  /** A place's weekly email was turned on. */
  | 'subscribe_town_newsletter'
  /** An alert was turned on; `content_type` is an `AlertKind`. */
  | 'set_alert'
  /** A new follow; `content_type` is a `FollowKind`. */
  | 'follow'
  | 'sign_up'

/**
 * What a reader can do, one code per action. `track()` takes the code and sends `take_action` or `share_action` with the code
 * as `content_type`. A donation that follows an action carries the same code. Adding one here needs nothing in GA.
 */
export type ConversionAction =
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
  /** #4059: the reader opened a question to a city in their email, phone or clipboard (`method`). */
  | 'ask_city'
  /** #4059: the API stored the city's reply a reader sent in. */
  | 'city_reply_sent'

/** What can be followed (#3569). `follow` fires only after the API confirms a new follow, never on the click. */
export type FollowKind = 'place' | 'leader' | 'topic' | 'neighborhood'

/** What an alert can be set on. Only `topic` exists today (#3578); `place` and `person` are for when those alerts do. */
export type AlertKind = 'topic' | 'place' | 'person'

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
 * `donate_start` (#2348): the reader opened a donate link (Zeffy or PayPal for us, Every.org for another nonprofit;
 * engagement). A completed Every.org gift is the key event `donation_completed`, reported by the server from Every.org's
 * webhook, never from the page. Zeffy and PayPal gifts are not reported yet (#4224).
 */
/**
 * `unsubscribe` (#3576): the reader stopped email from a stop link, after the API confirmed it. `content_type` is
 * `weekly_email`, `topic_alert` or `all_email`; never an id, a token or an address.
 */
export type AnalyticsEvent =
  | ConversionAction
  | Exclude<KeyEvent, 'take_action' | 'share_action'>
  /** Every text sent from an action. Not a key event: the same text is a `share_action` with `method=text`. */
  | 'send_text'
  | 'map_drill'
  | 'select_content'
  | 'share'
  | 'donate_start'
  | 'login'
  | 'unsubscribe'
  /** #4251: the reader asked for a town's weekly email by address. `subscribe_town_newsletter` follows once they confirm. */
  | 'newsletter_signup_started'
  /** #4256: a data story was opened, and its "What you can do" screen was reached. Each once per story; neither is a key event. */
  | 'story_started'
  | 'story_completed'
  /** #4284: a reader's report was saved. `record_type` is what it is about and `content_type` the kind of mistake; no text is sent. */
  | 'report_mistake'
  | ActionReachEvent

/**
 * #4253: the kind of action, under its own name, sent beside `take_action`. Never a key event: `take_action` is the
 * conversion, so one call to an official is one conversion. Reports that count conversions leave these four out.
 */
export type ActionDetailEvent = 'call_official' | 'email_official' | 'ask_city' | 'add_to_calendar'

/**
 * #4253: an action was on the reader's screen, and it was pressed. Together they give each page's rate. `record_type` is the
 * kind of page and `action_type` the kind of action; `method` says where: `block` on the page, or `bar` on a phone.
 * Neither is a key event.
 */
export type ActionReachEvent = 'action_shown' | 'action_clicked'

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

/** Sends the one GA event for the sign-in this address is the return from, and says which; null when it isn't one (#4306). */
export function trackAuthReturn(search: string): 'sign_up' | 'login' | null {
  const event = authEventFromSearch(search)
  if (!event) return null
  track(event.name, { method: event.method })
  return event.name
}

/**
 * `index.html` holds GA back on an address with a sign-in token, since GA sends the address it finds (#4306). Called once
 * the token is out of the address bar; the events queued until then go out with the clean address.
 */
export function startHeldAnalytics(): void {
  const w = typeof window === 'undefined' ? undefined : (window as unknown as { __gaStart?: () => void })
  const start = w?.__gaStart
  if (!w || !start) return
  delete w.__gaStart
  start()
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
  /** #4253: the kind of page (`meeting`, `decision`, `place` …), never which one. */
  record_type?: string
  /** #4253: the kind of action (`officials`, `calendar`, `donate`, `newsletter` …). */
  action_type?: string
}

const KEYS: readonly (keyof AnalyticsParams)[] = ['topic', 'state_code', 'level', 'action', 'method', 'content_type', 'item_id', 'for_someone_else', 'record_type', 'action_type']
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

const ACTIONS: Record<ConversionAction, true> = {
  add_local_gov_meeting: true,
  share_local_gov_meeting: true,
  add_local_shelter_meeting: true,
  share_local_shelter_meeting: true,
  add_public_hearing: true,
  share_public_hearing: true,
  add_comment_deadline: true,
  share_comment_deadline: true,
  add_state_bill_action: true,
  share_state_bill_action: true,
  add_nonprofit_event: true,
  share_nonprofit_event: true,
  add_conference: true,
  share_conference: true,
  call_representative: true,
  email_representative: true,
  contact_shelter: true,
  call_health_center: true,
  add_to_home_screen: true,
  add_ai_assistant: true,
  share_representative: true,
  share_shelter: true,
  share_health_center: true,
  ask_city: true,
  city_reply_sent: true,
}

/** What GA receives for an event: an action goes out as its group, with the action as `content_type`. */
export function gaEvent(name: AnalyticsEvent, params?: AnalyticsParams): [string, AnalyticsParams] {
  if (!Object.prototype.hasOwnProperty.call(ACTIONS, name)) return [name, cleanParams(params)]
  return [name.startsWith('share_') ? 'share_action' : 'take_action', cleanParams({ ...params, content_type: name })]
}

/** The second event an action sends under its own name, or null (#4253). */
export function actionDetail(name: AnalyticsEvent): ActionDetailEvent | null {
  if (name === 'call_representative') return 'call_official'
  if (name === 'email_representative') return 'email_official'
  if (name === 'ask_city') return 'ask_city'
  return /^add_(?!to_home_screen$|ai_assistant$)/.test(name) ? 'add_to_calendar' : null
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
    const [event, sent] = gaEvent(name, params)
    w.gtag('event', event, { ...sent })
    const detail = actionDetail(name)
    if (detail) w.gtag('event', detail, { ...sent })
  } catch {
    // Analytics never breaks the page.
  }
}
