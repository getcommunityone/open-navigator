// What a record page offers the reader to do next (#4210). Pure, so it is tested. Every value comes from the record's own
// API response; a field the record does not have means that action is left out, never filled in.
import type { UpcomingItem } from '../../api/topicUpcoming'

export type RecordKind =
  | 'decision'
  | 'meeting'
  | 'body'
  /** A state bill: its contact is a state legislator. */
  | 'bill'
  /** A local ordinance or a bill a local meeting took up: its contact is a local official. */
  | 'ordinance'
  | 'question'
  | 'topic'
  | 'cause'
  | 'organization'
  /** A place shown on another page (a dot on Compare communities). */
  | 'place'

/** The actions a record page can offer, as short codes. */
export type ActionType = 'calendar' | 'officials' | 'legislator' | 'donate' | 'topic' | 'nonprofits' | 'place'

export interface RecordActionInput {
  kind: RecordKind
  jurisdictionId?: string | null
  /** The place's own name as the record gives it ("Tuscaloosa", or "Tuscaloosa city"). */
  placeName?: string | null
  /** `jurisdiction_type` when the record has it. When it is missing, the name is checked instead. */
  jurisdictionType?: string | null
  stateCode?: string | null
  /** The record's own city field, when it has one (a decision does). */
  city?: string | null
  /** A curated topic the follow API serves (its slug), with its name. Never a free-text theme. */
  topic?: { slug: string; name: string } | null
  /** An organization's EIN, and whether it is a nonprofit rather than a company. */
  ein?: string | null
  orgName?: string | null
  isCompany?: boolean
  /** The API's word that a give link is allowed (#4319): never for a religious or political organization, or an unknown one. */
  canGive?: boolean
  /** A meeting's own date and details, when the record gives them; the calendar shows only while the date is ahead. */
  meeting?: { date?: string | null; title?: string | null; bodyName?: string | null; url?: string | null } | null
  /** A cause's name, for the search that finds nonprofits working on it. */
  causeName?: string | null
}

export interface RecordActionPlan {
  officials: { stateCode: string; city: string } | null
  place: { id: string; name: string } | null
  topic: { slug: string; name: string } | null
  donate: { ein: string; name: string; stateCode: string | null } | null
  calendar: UpcomingItem | null
  legislator: { stateCode: string } | null
  nonprofits: { cause: string; href: string } | null
}

/** Which action leads, from most to least direct. The first one the record really has is the page's one main action. */
const LEAD: readonly ActionType[] = ['calendar', 'officials', 'legislator', 'donate', 'nonprofits', 'topic', 'place']

/** The page's one main action, or null when the record offers none (#4252). */
export const primaryAction = (p: RecordActionPlan): ActionType | null => LEAD.find((a) => p[a]) ?? null

/** Today as YYYY-MM-DD where the reader is. */
export const localToday = (now = new Date()): string =>
  `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}-${String(now.getDate()).padStart(2, '0')}`

/** The calendar entry for a meeting still ahead. A past meeting, or one with no full date, gets none. */
export function upcomingMeeting(i: RecordActionInput, today: string): UpcomingItem | null {
  const date = (i.meeting?.date ?? '').slice(0, 10)
  if (i.kind !== 'meeting' || !/^\d{4}-\d{2}-\d{2}$/.test(date) || date < today) return null
  if (!/^[A-Za-z]{2}$/.test(i.stateCode ?? '') || !i.meeting?.url) return null
  return {
    upcoming_id: `${date}-${i.placeName ?? ''}`,
    kind: 'meeting',
    match_basis: 'agenda_text',
    date,
    time: null,
    jurisdiction_name: i.placeName ?? null,
    state_code: (i.stateCode as string).toUpperCase(),
    state: null,
    body_name: i.meeting.bodyName ?? null,
    title: i.meeting.title ?? null,
    location: null,
    source_url: i.meeting.url,
    source_label: 'Meeting page',
    matched_text: '',
    prior_meeting_date: null,
    prior_url: null,
    tentative: false,
  }
}

// Types whose officials are listed by the city/town name (GET /api/officials/contacts matches a city or town).
const CITY_TYPES = new Set(['city', 'town', 'village', 'borough', 'municipality', 'township', 'hamlet'])
// With no type on the record, a name that says it is not a city is refused: a county, a school district, a state body.
const NOT_A_CITY = /\b(county|parish|school|schools|district|isd|usd|board of education|state of|authority|commission)\b/i

/** A town as people say it: only the Census's lowercase suffix is dropped ("Casa Grande city" becomes "Casa Grande"). */
export const townNameOf = (name: string): string => name.trim().replace(/\s+(city|town|village|borough|CDP)$/, '')

/**
 * The city whose officials this record can show, or null. A county, a school district or a state record is not a city:
 * showing a city's officials there would send a reader to the wrong people.
 */
export function officialsCity(i: Pick<RecordActionInput, 'placeName' | 'jurisdictionType' | 'city' | 'stateCode'>): string | null {
  if (!/^[A-Za-z]{2}$/.test(i.stateCode ?? '')) return null
  const type = (i.jurisdictionType ?? '').trim().toLowerCase()
  if (type) {
    if (!CITY_TYPES.has(type)) return null
  } else if (!i.placeName || NOT_A_CITY.test(i.placeName)) {
    return null
  }
  const name = townNameOf((type ? i.city || i.placeName : i.placeName) ?? '')
  return name || null
}

/** The 9 digits of a valid EIN (dashes dropped), else null. */
export function validEin(ein: string | null | undefined): string | null {
  const d = (ein ?? '').replace(/-/g, '').trim()
  return /^\d{9}$/.test(d) ? d : null
}

export function recordActionPlan(i: RecordActionInput, today: string = localToday()): RecordActionPlan {
  const placeKinds: RecordKind[] = ['decision', 'meeting', 'body', 'ordinance', 'place']
  const local = placeKinds.includes(i.kind)
  const city = local ? officialsCity(i) : null
  const id = local ? (i.jurisdictionId ?? '').trim() : ''
  // A place can be followed only when the record names it by its id and a name to show; a county or a school district
  // can be followed too (it is a place the follow API serves), so no type check here.
  const name = (i.placeName ?? '').trim()
  const place = local && id && name ? { id, name: townNameOf(name) } : null
  const topic = (i.kind === 'topic' || i.kind === 'question' || i.kind === 'bill') && i.topic?.slug ? i.topic : null
  const ein = i.kind === 'organization' && !i.isCompany && i.canGive === true ? validEin(i.ein) : null
  const donate = ein && i.orgName?.trim() ? { ein, name: i.orgName.trim(), stateCode: /^[A-Za-z]{2}$/.test(i.stateCode ?? '') ? (i.stateCode as string).toUpperCase() : null } : null
  const cause = i.kind === 'cause' ? (i.causeName ?? '').trim() : ''
  return {
    officials: city && i.kind !== 'place' ? { stateCode: (i.stateCode as string).toUpperCase(), city } : null,
    place,
    topic,
    donate,
    calendar: upcomingMeeting(i, today),
    legislator: i.kind === 'bill' && /^[A-Za-z]{2}$/.test(i.stateCode ?? '') ? { stateCode: (i.stateCode as string).toUpperCase() } : null,
    nonprofits: cause ? { cause, href: `/search?${new URLSearchParams({ q: cause, types: 'organizations' })}` } : null,
  }
}

/** The plan without its donate action while giving is switched off, or not yet known to be on. */
export function withGiving(p: RecordActionPlan, config: { enabled: boolean; communityone_slug: string | null } | undefined): RecordActionPlan {
  return p.donate && !(config?.enabled && config.communityone_slug) ? { ...p, donate: null } : p
}

/**
 * The place to look up for the follow control: a decision or meeting names its city but carries no place id. Null when
 * the record has an id already, or shows no city.
 */
export const placeToLookUp = (p: RecordActionPlan): { state: string; city: string } | null =>
  p.officials && !p.place ? { state: p.officials.stateCode, city: p.officials.city } : null

/**
 * The plan with the looked-up place to follow. A name can match a different government (a town beside a city of the same
 * name, or a county), so the place is used only when it is a city or town, and of the record's own type when it has one.
 */
export function withPlace(
  p: RecordActionPlan,
  found: { jurisdiction_id: string; name: string; jurisdiction_type: string } | null | undefined,
  recordType?: string | null,
): RecordActionPlan {
  if (!placeToLookUp(p) || !found) return p
  const type = (recordType ?? '').trim().toLowerCase()
  const ok = type === 'city' || type === 'town' ? found.jurisdiction_type === type : ['city', 'town'].includes(found.jurisdiction_type)
  return ok ? { ...p, place: { id: found.jurisdiction_id, name: townNameOf(found.name) } } : p
}

/**
 * The plan once the officials' contacts are known: with none on record and a place to follow, following leads instead, so
 * the main action never opens on "nothing on record".
 */
export const withContacts = (p: RecordActionPlan, anyContact: boolean | undefined): RecordActionPlan =>
  anyContact === false && p.officials && p.place ? { ...p, officials: null } : p

export const hasAnyAction = (p: RecordActionPlan): boolean => primaryAction(p) !== null

/** Where a reader finds and writes to their state legislators by address. OpenStates' own finder sends readers here. */
export const FIND_LEGISLATOR_URL = 'https://pluralpolicy.com/find-your-legislator/'

/** The main action in words, for the bar at the bottom of a phone. */
export function primaryLabel(p: RecordActionPlan): string | null {
  switch (primaryAction(p)) {
    case 'calendar':
      return 'Add to calendar'
    case 'officials':
      return `Contact ${p.officials!.city}’s officials`
    case 'legislator':
      return 'Find your state legislators'
    case 'donate':
      return `Give to ${p.donate!.name}`
    case 'nonprofits':
      return `Find ${p.nonprofits!.cause} nonprofits`
    case 'topic':
      return `Follow ${p.topic!.name}`
    case 'place':
      return `Get ${p.place!.name}’s weekly email`
    default:
      return null
  }
}

/** What the email draft and call script say when the record has no curated topic (a decision, meeting or board). */
export const GENERAL_SUBJECT = 'local government decisions'

/**
 * The curated topic (its slug and name) for a Browse Topics id, from `GET /api/topics`. The follow API serves only curated
 * topics, so a CivicSearch topic, an unknown id or a missing slug gives null.
 */
export function curatedTopicOf(
  topics: readonly { topic_id: number; name: string; query_id: string | null; source?: string }[] | undefined,
  topicId: number | null | undefined,
): { slug: string; name: string } | null {
  if (topicId == null) return null
  const t = topics?.find((x) => x.topic_id === topicId)
  return t && t.source === 'curated' && t.query_id ? { slug: t.query_id, name: t.name } : null
}
