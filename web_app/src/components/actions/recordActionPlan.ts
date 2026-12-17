// What a record page offers the reader to do next (#4210). Pure, so it is tested. Every value comes from the record's own
// API response; a field the record does not have means that action is left out, never filled in.

export type RecordKind = 'decision' | 'meeting' | 'body' | 'bill' | 'question' | 'topic' | 'organization'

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
}

export interface RecordActionPlan {
  officials: { stateCode: string; city: string } | null
  place: { id: string; name: string } | null
  topic: { slug: string; name: string } | null
  donate: { ein: string; name: string; stateCode: string | null } | null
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

export function recordActionPlan(i: RecordActionInput): RecordActionPlan {
  const placeKinds: RecordKind[] = ['decision', 'meeting', 'body']
  const local = placeKinds.includes(i.kind)
  const city = local ? officialsCity(i) : null
  const id = local ? (i.jurisdictionId ?? '').trim() : ''
  // A place can be followed only when the record names it by its id and a name to show; a county or a school district
  // can be followed too (it is a place the follow API serves), so no type check here.
  const name = (i.placeName ?? '').trim()
  const place = local && id && name ? { id, name: townNameOf(name) } : null
  const topic = (i.kind === 'topic' || i.kind === 'question' || i.kind === 'bill') && i.topic?.slug ? i.topic : null
  const ein = i.kind === 'organization' && !i.isCompany ? validEin(i.ein) : null
  const donate = ein && i.orgName?.trim() ? { ein, name: i.orgName.trim(), stateCode: /^[A-Za-z]{2}$/.test(i.stateCode ?? '') ? (i.stateCode as string).toUpperCase() : null } : null
  return {
    officials: city ? { stateCode: (i.stateCode as string).toUpperCase(), city } : null,
    place,
    topic,
    donate,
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

export const hasAnyAction = (p: RecordActionPlan): boolean => Boolean(p.officials || p.place || p.topic || p.donate)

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
