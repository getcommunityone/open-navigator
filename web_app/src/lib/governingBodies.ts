/**
 * Who governs a place (#1446): types for GET /api/jurisdictions/{id}/bodies and GET /api/bodies/{id}, and the pure
 * helpers the place page and the body page share. Every figure comes from the API; nothing here invents a body, a
 * member or a count (CLAUDE.md, No Fabricated Data).
 */

export interface BodyMember {
  body_membership_id: string
  person_id: string | null
  member_name: string
  role: string
  role_title: string | null
  district: string | null
  start_date: string | null
  end_date: string | null
  is_current: boolean
  source: string
  /** On the official's own government site, when we hold one (#4398). */
  photo_url?: string | null
  /** The start of their published biography, when we hold one. */
  biography?: string | null
  /** Read meetings for this body with a passed speaker-turn reading (#4677). */
  meetings_read?: number | null
  /** Read meetings in which a rules-matched official turn belonged to this member (#4677). */
  meetings_spoke?: number | null
}

export interface RecentSpeaker {
  person_id: string | null
  member_name: string
  role: string | null
  meetings_heard: number
  last_heard_date: string | null
  moment_url: string | null
  attribution_method: string | null
}

export interface GoverningBody {
  governing_body_id: string
  body_name: string
  body_type: string
  is_primary: boolean
  /** Where body_name comes from (#2536): a 'default' is the usual name for its state and type, not confirmed here. */
  name_source?: 'observed' | 'source' | 'default' | string | null
  meeting_count: number
  first_meeting_date: string | null
  last_meeting_date: string | null
  member_count: number
  /** Names given as the current mayor when no date says which one holds the office; none of them is in `members` (#5595). */
  unsettled_mayors?: string[]
  members: BodyMember[]
  recent_speakers: RecentSpeaker[]
}

/** Said in place of a mayor's card when our records name more than one, or null (#5595). */
export function unsettledMayorNote(body: Pick<GoverningBody, 'unsettled_mayors'> | undefined): string | null {
  const names = body?.unsettled_mayors ?? []
  if (names.length < 2) return null
  const listed = `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}`
  return `Our records name ${names.length === 2 ? 'two' : names.length} people as mayor, ${listed}, and don’t say who holds the office now.`
}

/** Where a list of members comes from and what it can miss, behind the ⓘ (#5595). */
export const MEMBERS_BASIS =
  'These are the people our sources list as current members. The sources are public lists of officials, governments’ own websites and meeting systems, and Open States. The list can miss someone or be behind an election.'

export interface JurisdictionBodies {
  jurisdiction_id: string
  jurisdiction_name: string
  state_code: string | null
  state: string | null
  /** #2762: the town, township or county that governs a place with no government of its own; null for a government. */
  governing_jurisdiction_id?: string | null
  governing_basis?: 'town_or_township' | 'county' | 'consolidated_city' | 'same_area_city' | 'none' | string | null
  governing_name?: string | null
  bodies: GoverningBody[]
}

/**
 * The plain words and the ⓘ text for a place governed by another (#2762), or null for a government. The headline says
 * only who governs it; the Census reason goes behind the ⓘ (AGENTS.md, plain words up front).
 */
export function governedBy(
  data: Pick<JurisdictionBodies, 'jurisdiction_name' | 'governing_jurisdiction_id' | 'governing_basis' | 'governing_name'>,
): { lead: string; headline: string; how: string; governingId: string; governingName: string } | null {
  const id = data.governing_jurisdiction_id
  const name = data.governing_name?.trim()
  if (!id || !name) return null
  if (data.governing_basis === 'consolidated_city') {
    return {
      lead: `${data.jurisdiction_name} is governed by `,
      headline: `${data.jurisdiction_name} is governed by ${name}.`,
      how: `${data.jurisdiction_name} and ${name} are one merged city-county government. Its meetings are filed under ${name}.`,
      governingId: id,
      governingName: name,
    }
  }
  if (data.governing_basis === 'same_area_city') {
    // #2763: a county with no government of its own whose area is one city or town (Virginia's independent cities,
    // Nantucket County).
    return {
      lead: `${data.jurisdiction_name} is governed by `,
      headline: `${data.jurisdiction_name} is governed by ${name}.`,
      how:
        `The Census Bureau lists ${data.jurisdiction_name} as a county with no government of its own. ` +
        `It covers the same area as ${name}, which governs it, so its meetings are filed under ${name}.`,
      governingId: id,
      governingName: name,
    }
  }
  const unit = data.governing_basis === 'town_or_township' ? 'the town or township' : 'the county'
  return {
    lead: `${data.jurisdiction_name} is part of `,
    headline: `${data.jurisdiction_name} is part of ${name}.`,
    how:
      `The Census Bureau treats ${data.jurisdiction_name} as a community with no government of its own. ` +
      `${name} is ${unit} that holds most of its area, so its meetings and decisions cover ${data.jurisdiction_name}.`,
    governingId: id,
    governingName: name,
  }
}

export interface BodyMeeting {
  meeting_body_id: string
  meeting_title: string | null
  meeting_date: string | null
  video_id: string | null
  video_url: string | null
  event_meeting_id: number | null
}

export interface BodyDetailResponse {
  body: Omit<GoverningBody, 'members' | 'recent_speakers'> & {
    jurisdiction_id: string
    jurisdiction_name: string
    state_code: string | null
    state: string | null
  }
  members: BodyMember[]
  recent_speakers: RecentSpeaker[]
  meetings: BodyMeeting[]
}

const ROLE_LABEL: Record<string, string> = {
  mayor: 'Mayor',
  president: 'President',
  president_pro_tem: 'President pro tem',
  vice_mayor: 'Vice mayor',
  chair: 'Chair',
  vice_chair: 'Vice chair',
  council_member: 'Council member',
  alderman: 'Alderman',
  commissioner: 'Commissioner',
  supervisor: 'Supervisor',
  member: 'Member',
  legislator: 'Legislator',
  clerk: 'Clerk',
  staff: 'Staff',
}

/** The role as the source titles it when it has one ("City Councilor"), else our label for the role key. */
export function roleLabel(role: string | null | undefined, roleTitle?: string | null): string {
  const t = (roleTitle ?? '').trim()
  if (t) return t
  return (role && ROLE_LABEL[role]) || 'Member'
}

/** "City Councilor · District 2" */
export function memberLine(m: Pick<BodyMember, 'role' | 'role_title' | 'district'>): string {
  const parts = [roleLabel(m.role, m.role_title)]
  if (m.district) parts.push(m.district)
  return parts.join(' · ')
}

/**
 * One entry per person: a council member who is also president pro tem shows once with both roles. Current seats
 * first; a seat that ended (a vacancy) keeps its end date so the page can say so.
 */
export interface PersonSeat {
  key: string
  person_id: string | null
  member_name: string
  lines: string[]
  is_current: boolean
  end_date: string | null
}

export function groupMembers(members: BodyMember[]): PersonSeat[] {
  const out: PersonSeat[] = []
  const index = new Map<string, PersonSeat>()
  for (const m of members) {
    const key = `${m.person_id ?? m.member_name}|${m.is_current ? 'c' : 'p'}`
    let seat = index.get(key)
    if (!seat) {
      seat = { key, person_id: m.person_id, member_name: m.member_name, lines: [], is_current: m.is_current, end_date: m.end_date }
      index.set(key, seat)
      out.push(seat)
    }
    const line = memberLine(m)
    if (!seat.lines.includes(line)) seat.lines.push(line)
  }
  return out
}

/** "36 meetings on file" / "No meetings on file yet" */
export function meetingCountLabel(n: number): string {
  if (!n) return 'No meetings on file yet'
  return `${n.toLocaleString()} meeting${n === 1 ? '' : 's'} on file`
}

export function memberCountLabel(n: number): string {
  if (!n) return 'Members not on file'
  return `${n.toLocaleString()} ${n === 1 ? 'person' : 'people'}`
}

/** Meetings asked for on a board's page: the most GET /api/bodies/{id} allows. Asking for more is refused (422). */
export const BODY_MEETINGS_LIMIT = 25

/** A date from the API ('2026-11-17') as "Nov 17, 2026", without a timezone shift. */
export function formatDay(iso: string | null | undefined): string {
  if (!iso) return '—'
  const [y, m, d] = iso.slice(0, 10).split('-').map(Number)
  if (!y || !m || !d) return '—'
  return new Date(Date.UTC(y, m - 1, d)).toLocaleDateString('en-US', {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    timeZone: 'UTC',
  })
}

const HOW: Record<string, string> = {
  chair_call: 'called on by the chair',
  roll_call: 'answered the roll call',
  self_intro: 'introduced themself',
  official_roster_match: 'introduced themself',
}

export function howHeard(method: string | null | undefined): string {
  return (method && HOW[method]) || 'heard'
}

/**
 * Officials heard most recently across a place's bodies: one row per person, the latest moment wins, with the body
 * it was in. Residents are never in this list: the API returns roster members only.
 */
export interface HeardOfficial extends RecentSpeaker {
  body_name: string
  governing_body_id: string
}

export function officialsHeard(bodies: GoverningBody[], limit = 8): HeardOfficial[] {
  const best = new Map<string, HeardOfficial>()
  for (const b of bodies) {
    for (const s of b.recent_speakers) {
      const key = s.person_id ?? s.member_name
      const cur = best.get(key)
      if (!cur || (s.last_heard_date ?? '') > (cur.last_heard_date ?? '')) {
        best.set(key, { ...s, body_name: b.body_name, governing_body_id: b.governing_body_id })
      }
    }
  }
  return [...best.values()]
    .sort((a, b) => (b.last_heard_date ?? '').localeCompare(a.last_heard_date ?? '') || b.meetings_heard - a.meetings_heard)
    .slice(0, limit)
}

/** Said wherever a body is shown under its usual name rather than one a meeting or source gives (#2536). */
export const USUAL_NAME_NOTE = 'Usual name for this kind of body. We have not confirmed it here.'

/** Bodies worth listing: a body with meetings or members. Primary first, then by meetings on file (API order). */
export function listedBodies(bodies: GoverningBody[]): GoverningBody[] {
  return bodies.filter((b) => b.meeting_count > 0 || b.member_count > 0)
}

/** Minimum read meetings before showing a speaking line or share (CLAUDE.md, Trends Are Shares). */
export const SPEAKING_MIN_READ_MEETINGS = 20

/**
 * Plain-language speaking count for a body member card (#4677), or null when fewer than 20 meetings
 * have been read for the body (or counts are unavailable).
 */
export function speakingLine(
  m: Pick<BodyMember, 'meetings_read' | 'meetings_spoke'>,
): { text: string; how: string } | null {
  const read = m.meetings_read
  const spoke = m.meetings_spoke
  if (read == null || spoke == null || read < SPEAKING_MIN_READ_MEETINGS) return null
  return {
    text: `Spoke in ${spoke.toLocaleString('en-US')} of ${read.toLocaleString('en-US')} meetings we've read`,
    how:
      `Counts distinct recorded meetings for this body that have a speaker-turn reading (${read.toLocaleString('en-US')}) ` +
      `where at least one official turn matched this member's roster name by self-introduction, roll call, chair call, or heard speaker name. ` +
      `Unmatched turns and committees without a roster are left out. Below ${SPEAKING_MIN_READ_MEETINGS} read meetings, no share or count line is shown.`,
  }
}

/** One card per current member of the place's main body (#4398), with the place's other bodies they sit on. */
export interface MemberCard {
  key: string
  person_id: string | null
  name: string
  line: string
  photo_url: string | null
  biography: string | null
  otherBodies: string[]
  meetings_read: number | null
  meetings_spoke: number | null
}

export function memberCards(bodies: GoverningBody[]): MemberCard[] {
  const main = bodies.find((b) => b.is_primary)
  if (!main) return []
  const cards: MemberCard[] = []
  const seen = new Map<string, MemberCard>()
  // A person with two roles shows each role once and their district once:
  // "President Pro Tempore · City Councilor · District 2", not the district twice.
  const parts = new Map<string, { roles: string[]; districts: string[] }>()
  const lineOf = (p: { roles: string[]; districts: string[] }) => [...p.roles, ...p.districts].join(' · ')
  for (const m of main.members.filter((x) => x.is_current)) {
    const key = m.person_id ?? m.member_name
    const role = roleLabel(m.role, m.role_title)
    const p = parts.get(key) ?? { roles: [], districts: [] }
    if (!p.roles.includes(role)) p.roles.push(role)
    if (m.district && !p.districts.includes(m.district)) p.districts.push(m.district)
    parts.set(key, p)
    const line = lineOf(p)
    const have = seen.get(key)
    if (have) {
      have.line = line
      have.photo_url ??= m.photo_url ?? null
      have.biography ??= m.biography ?? null
      have.meetings_read ??= m.meetings_read ?? null
      have.meetings_spoke ??= m.meetings_spoke ?? null
      continue
    }
    const card: MemberCard = {
      key,
      person_id: m.person_id,
      name: m.member_name,
      line,
      photo_url: m.photo_url ?? null,
      biography: m.biography ?? null,
      otherBodies: [],
      meetings_read: m.meetings_read ?? null,
      meetings_spoke: m.meetings_spoke ?? null,
    }
    seen.set(key, card)
    cards.push(card)
  }
  for (const b of bodies) {
    if (b === main) continue
    for (const m of b.members) {
      const card = m.is_current ? seen.get(m.person_id ?? m.member_name) : undefined
      if (card && !card.otherBodies.includes(b.body_name)) card.otherBodies.push(b.body_name)
    }
  }
  return cards
}

/** "Lee Busby" → "LB"; for a card with no photo. */
export const initials = (name: string) =>
  name
    .replace(/,.*$/, '')
    .split(/\s+/)
    .filter((w) => /^[A-Za-z]/.test(w))
    .map((w) => w[0]!.toUpperCase())
    .filter((_, i, a) => i === 0 || i === a.length - 1)
    .join('')
