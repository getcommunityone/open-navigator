// #3566: "Why people were against / for" — the reasons residents gave for each side of the question shown, from the
// side-reason tags (`question-readings` `reasons`, `no_reason_speakers`, `other_reason_speakers`, `reason_list_version`).
// Plain counts of people, the reason list's own words, one checked quote per reason. Nothing is made up: no tags, no block.
// #3595: each reason is a For / Against card (web_docs/docs/development/frame-analysis.md): the group's moral judgment in
// plain words (the reason list's words when none is served), the cause under it, then "Name · Place · and N others →",
// which opens the people with their own checked quotes and Watch video. The topic's problem statement sits above.
import type { components } from '../../lib/api.types'
import type { SideWords } from './readingKey'

export type ReadReason = components['schemas']['ReadReason']
type ReasonPerson = components['schemas']['ReasonPerson']
type SideCounts = components['schemas']['SideCounts']

/** The reasons fields an area or the whole scope carries. */
export interface ReasonsData {
  reasons?: ReadReason[] | null
  no_reason_speakers?: SideCounts | null
  other_reason_speakers?: SideCounts | null
  reason_list_version?: number | null
}

/** Reasons shown per side (owner rule, the design of #3566): the top 4. */
export const REASONS_SHOWN = 4
/** A reason shows only when at least this many people gave it: one person's reason is a quote, not a reason people gave. */
export const REASON_MIN_SPEAKERS = 2

/** One person behind a card (#3595). */
export interface PersonLine {
  key: string
  role: 'resident' | 'applicant' | 'official'
  /** "First L.", "A resident", the stated company name for an applicant, or "The applicant". */
  name: string
  /** /person/<id> for uniquely roster-confirmed sitting officials (#6027). */
  personHref: string | null
  /** Stated business (including local business), company, or organization (#6027), non-officials only. */
  organization: string | null
  organizationRole: string | null
  /** /organizations/<master_org_id> when deterministically matched in mdm_organization (#6027). */
  organizationHref: string | null
  place: string | null
  quote: string | null
  href: string | null
}

export interface ReasonLine {
  key: string
  label: string
  /** #3595: the card's sentence: the group's moral judgment, or the reason list's words when none is served. */
  text: string
  /** True when `text` is a speaker's judgment, false when it is the reason list's words. */
  isJudgment: boolean
  cause: string | null
  /** The reason's frame in everyday words, a small tag. */
  frame: string | null
  /** "Pat R. · Tuscaloosa · and 4 others", or "8 people" when the people aren't served. */
  who: string
  people: PersonLine[]
  /** People who gave it (once per meeting each). */
  speakers: number
  quote: string | null
  /** "First L." for a resident, else null. */
  speaker: string | null
  /** Our meeting page at the quote's second, or null without a recording. */
  href: string | null
}

export interface ReasonSide {
  side: 'against' | 'for'
  heading: string
  color: string
  /** Residents' reasons, most people first, at most REASONS_SHOWN, each with 2 or more people. */
  lines: ReasonLine[]
  /** Officials' reasons in their public role (#5967); kept strictly separate from residents and applicants. */
  official: ReasonLine[]
  /** The applicant and people speaking for them, on their own line (owner, 2026-12-14); one speaker is enough. */
  applicant: ReasonLine[]
  /** One plain sentence when no reason reaches 2 people; null when there are lines. */
  empty: string | null
  /** "4 people gave no reason." — counted and shown, never hidden; null when none. */
  noReason: string | null
}

export interface ReasonSection {
  context: 'vote' | 'discussion'
  heading: string
  sides: ReasonSide[]
}

export interface SideReasonsView {
  /** #3595: the topic's neutral problem statement, or null when none is written. */
  problem: string | null
  /** The question shown, as a question, or null when the place already shows it. */
  question: string | null
  /** #5967: distinguishes general topic questions from specific project/permit decisions. */
  questionKind: 'general' | 'decision' | null
  /** #5982: vote (decision) vs general discussion sections, when decision_context is served. */
  sections: ReasonSection[]
  sides: ReasonSide[]
  /** The ⓘ text: how the reasons are tagged, what is left out, the list version. */
  basis: string
}

const fmt = (n: number) => n.toLocaleString('en-US')
const peopleWord = (n: number) => `${fmt(n)} ${n === 1 ? 'person' : 'people'}`

/** Our meeting page at the quoted second (the same link the quote cards use). */
export function reasonHref(r: Pick<ReadReason, 'video_id' | 'start_seconds'>): string | null {
  if (!r.video_id) return null
  const t = typeof r.start_seconds === 'number' && r.start_seconds > 0 ? `?t=${Math.floor(r.start_seconds)}` : ''
  return `/meetings/video/${encodeURIComponent(r.video_id)}${t}`
}

function personName(p: Pick<ReasonPerson, 'display' | 'role' | 'representing_organization'>): string {
  if (p.role === 'applicant') return p.representing_organization?.trim() || 'The applicant'
  if (p.role === 'official') return p.display?.trim() || 'An official'
  return p.display?.trim() || 'A resident'
}

function personLine(p: ReasonPerson, i: number): PersonLine {
  const role: PersonLine['role'] = p.role === 'applicant' ? 'applicant' : p.role === 'official' ? 'official' : 'resident'
  const org = role === 'official' ? null : p.representing_organization?.trim() || null
  const orgRole = org ? p.representative_role?.trim() || null : null
  const orgHref = org && p.master_org_id?.trim() ? `/organizations/${encodeURIComponent(p.master_org_id.trim())}` : null
  const personHref =
    role === 'official' && p.person_id?.trim() ? `/person/${encodeURIComponent(p.person_id.trim())}` : null
  return {
    key: `${p.video_id ?? 'v'}-${i}`,
    role,
    name: personName(p),
    personHref,
    organization: org,
    organizationRole: orgRole,
    organizationHref: orgHref,
    place: p.place ?? null,
    quote: p.quote ?? null,
    href: reasonHref(p),
  }
}

/** "Pat R. · Tuscaloosa · and 4 others" from the card's first person and its count; "8 people" with no people served. */
export function whoLine(people: readonly PersonLine[], count: number): string {
  const first = people[0]
  if (!first) return count > 0 ? peopleWord(count) : ''
  const others = Math.max(count - 1, 0)
  return [first.name, first.place, others ? `and ${fmt(others)} ${others === 1 ? 'other' : 'others'}` : null].filter(Boolean).join(' · ')
}

/** A question phrase ("keep the cameras") as a question ("Keep the cameras?"). */
function asQuestion(label: string | null | undefined): string | null {
  const t = label?.trim()
  if (!t) return null
  const q = t.charAt(0).toUpperCase() + t.slice(1)
  return /[?.!]$/.test(q) ? q : `${q}?`
}

function lines(reasons: readonly ReadReason[], minSpeakers = REASON_MIN_SPEAKERS): ReasonLine[] {
  return reasons
    .filter((r) => (r.speakers ?? 0) >= minSpeakers)
    .sort((a, b) => (b.speakers ?? 0) - (a.speakers ?? 0) || a.label.localeCompare(b.label))
    .slice(0, REASONS_SHOWN)
    .map((r) => {
      // A serving copy from before the cards has no people: the reason's one example quote stands in, as itself.
      const served = r.people?.length
        ? r.people
        : r.quote
          ? [{ display: r.voice === 'applicant' ? null : r.speaker_display, role: r.voice, place: null, quote: r.quote, video_id: r.video_id, start_seconds: r.start_seconds }]
          : []
      const people = served.map((p, i) => personLine(p as ReasonPerson, i))
      const count = r.people_count || r.speakers || 0
      const moral = r.moral_evaluation?.trim() || null
      return {
      key: r.reason_id,
      label: r.label,
      text: moral ?? r.label,
      isJudgment: moral != null,
      cause: r.cause?.trim() || null,
      frame: r.everyday_frame ?? null,
      who: whoLine(people, count),
      people,
      speakers: r.speakers ?? 0,
      quote: r.quote ?? null,
      speaker: r.voice === 'applicant' ? null : (r.speaker_display ?? null),
      href: reasonHref(r),
      }
    })
}

/**
 * The block's content for one place, or null when nothing was tagged there (no list version) or the question is not one
 * question (All questions). Against comes first, as the heading reads. A side with people but no reason given by 2 or more
 * gets one plain sentence, never a made-up reason.
 */
export function sideReasonsView(o: {
  data: ReasonsData | null | undefined
  comparable: boolean
  forColor: string
  againstColor: string
  sideWords?: SideWords | null
  speakersFor?: number | null
  speakersAgainst?: number | null
  /** #3595: the topic's problem statement (`problem_statement`), shown above the cards. */
  problem?: string | null
  /** The question phrase (`question_label`), shown above the cards where the place doesn't show it already. */
  question?: string | null
  /** #5967: distinguishes general topic questions from specific project/permit decisions. */
  questionKind?: 'general' | 'decision' | null
}): SideReasonsView | null {
  const d = o.data
  if (!o.comparable || !d || d.reason_list_version == null) return null
  const all = d.reasons ?? []
  const none = { for: d.no_reason_speakers?.for ?? 0, against: d.no_reason_speakers?.against ?? 0 }
  const other = { for: d.other_reason_speakers?.for ?? 0, against: d.other_reason_speakers?.against ?? 0 }
  const buildSides = (ctx: 'vote' | 'discussion' | null): ReasonSide[] =>
    (['against', 'for'] as const).map((side) => {
      const scoped = ctx ? all.filter((r) => r.decision_context === ctx) : all
      const resident = lines(scoped.filter((r) => r.side === side && r.voice === 'resident'))
      // Officials and applicants speak in their own roles, so even 1 on record shows on a separate card (#5967).
      const official = lines(scoped.filter((r) => r.side === side && r.voice === 'official'), 1)
      const applicant = lines(scoped.filter((r) => r.side === side && r.voice === 'applicant'), 1)
      const took = side === 'for' ? o.speakersFor : o.speakersAgainst
      const tagged = scoped.some((r) => r.side === side) || (!ctx && (none[side] > 0 || other[side] > 0))
      const empty =
        resident.length || official.length || applicant.length
          ? null
          : ctx
            ? tagged
              ? `No reason was given by ${REASON_MIN_SPEAKERS} or more people on this side.`
              : 'No reasons recorded on this side.'
            : tagged || (took ?? 0) > 0
              ? `No reason was given by ${REASON_MIN_SPEAKERS} or more people on this side.`
              : 'No one we read took this side.'
      const noReason = !ctx && none[side] > 0 ? `${peopleWord(none[side])} gave no reason.` : null
      return { side, heading: side === 'for' ? 'For' : 'Against', color: side === 'for' ? o.forColor : o.againstColor, lines: resident, official, applicant, empty, noReason }
    })
  const sides = buildSides(null)
  const hasContext = all.some((r) => r.decision_context === 'vote' || r.decision_context === 'discussion')
  const sections: ReasonSection[] = hasContext
    ? ([
        { context: 'vote', heading: 'Reasons from votes (decisions)', sides: buildSides('vote') },
        { context: 'discussion', heading: 'Reasons from general discussion', sides: buildSides('discussion') },
      ] as const)
        .filter((sec) => sec.sides.some((s) => s.lines.length || s.official.length || s.applicant.length))
        .map((sec) => ({ context: sec.context, heading: sec.heading, sides: sec.sides }))
    : []
  const words = o.sideWords ? ` ("${o.sideWords.against}" and "${o.sideWords.for}")` : ''
  const basis =
    `We tag each speaker's reason from their own words in the meeting, using a fixed list of reasons for this question${words} ` +
    `(list version ${d.reason_list_version}). Resident reasons show when ${REASON_MIN_SPEAKERS} or more residents gave them, and a person counts once per meeting. ` +
    `Against: ${peopleWord(none.against)} gave no reason and ${peopleWord(other.against)} gave one not on the list. ` +
    `For: ${peopleWord(none.for)} gave no reason and ${peopleWord(other.for)} gave one not on the list. ` +
    (hasContext
      ? 'Meetings with a recorded vote on the topic (decisions) and meetings with general discussion only are shown in separate sections. '
      : '') +
    'Residents, officials, and applicants (or people speaking for them) are shown on separate cards and never mixed. ' +
    "Each card's sentence is one speaker's own judgment, put in plain words and picked by a fixed rule from the people who gave that reason; " +
    "where no judgment is served it shows the reason list's words. The line under it is what that speaker said causes the problem. " +
    'Every person listed has their own quote, checked word for word against the transcript.'
  return { problem: o.problem?.trim() || null, question: asQuestion(o.question), questionKind: o.questionKind ?? null, sections, sides, basis }
}
