// #3566: "Why people were against / for" — the reasons residents gave for each side of the question shown, from the
// side-reason tags (`question-readings` `reasons`, `no_reason_speakers`, `other_reason_speakers`, `reason_list_version`).
// Plain counts of people, the reason list's own words, one checked quote per reason. Nothing is made up: no tags, no block.
import type { components } from '../../lib/api.types'
import type { SideWords } from './readingKey'

export type ReadReason = components['schemas']['ReadReason']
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

export interface ReasonLine {
  key: string
  label: string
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
  /** The applicant and people speaking for them, on their own line (owner, 2026-12-14); one speaker is enough. */
  applicant: ReasonLine[]
  /** One plain sentence when no reason reaches 2 people; null when there are lines. */
  empty: string | null
}

export interface SideReasonsView {
  sides: ReasonSide[]
  /** The ⓘ text: how the reasons are tagged, what is left out, the list version. */
  basis: string
}

const fmt = (n: number) => n.toLocaleString('en-US')
const people = (n: number) => `${fmt(n)} ${n === 1 ? 'person' : 'people'}`

/** Our meeting page at the quoted second (the same link the quote cards use). */
export function reasonHref(r: Pick<ReadReason, 'video_id' | 'start_seconds'>): string | null {
  if (!r.video_id) return null
  const t = typeof r.start_seconds === 'number' && r.start_seconds > 0 ? `?t=${Math.floor(r.start_seconds)}` : ''
  return `/meetings/video/${encodeURIComponent(r.video_id)}${t}`
}

function lines(reasons: readonly ReadReason[], minSpeakers = REASON_MIN_SPEAKERS): ReasonLine[] {
  return reasons
    .filter((r) => (r.speakers ?? 0) >= minSpeakers)
    .sort((a, b) => (b.speakers ?? 0) - (a.speakers ?? 0) || a.label.localeCompare(b.label))
    .slice(0, REASONS_SHOWN)
    .map((r) => ({
      key: r.reason_id,
      label: r.label,
      speakers: r.speakers ?? 0,
      quote: r.quote ?? null,
      speaker: r.voice === 'applicant' ? null : (r.speaker_display ?? null),
      href: reasonHref(r),
    }))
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
}): SideReasonsView | null {
  const d = o.data
  if (!o.comparable || !d || d.reason_list_version == null) return null
  const all = d.reasons ?? []
  const none = { for: d.no_reason_speakers?.for ?? 0, against: d.no_reason_speakers?.against ?? 0 }
  const other = { for: d.other_reason_speakers?.for ?? 0, against: d.other_reason_speakers?.against ?? 0 }
  const sides: ReasonSide[] = (['against', 'for'] as const).map((side) => {
    const resident = lines(all.filter((r) => r.side === side && r.voice !== 'applicant'))
    // The applicant is usually one party, so their own line needs no 2-person minimum: it is labelled as theirs.
    const applicant = lines(all.filter((r) => r.side === side && r.voice === 'applicant'), 1)
    const took = side === 'for' ? o.speakersFor : o.speakersAgainst
    const tagged = all.some((r) => r.side === side) || none[side] > 0 || other[side] > 0
    const empty =
      resident.length || applicant.length
        ? null
        : tagged || (took ?? 0) > 0
          ? `No reason was given by ${REASON_MIN_SPEAKERS} or more people on this side.`
          : 'No one we read took this side.'
    return { side, heading: `Why people were ${side}`, color: side === 'for' ? o.forColor : o.againstColor, lines: resident, applicant, empty }
  })
  const words = o.sideWords ? ` ("${o.sideWords.against}" and "${o.sideWords.for}")` : ''
  const basis =
    `We tag each resident's reason from their own words in the meeting, using a fixed list of reasons for this question${words} ` +
    `(list version ${d.reason_list_version}). A reason shows when ${REASON_MIN_SPEAKERS} or more people gave it, and a person counts once per meeting. ` +
    `Against: ${people(none.against)} gave no reason and ${people(other.against)} gave one not on the list. ` +
    `For: ${people(none.for)} gave no reason and ${people(other.for)} gave one not on the list. ` +
    'The applicant, and people speaking for them, are shown on their own line, not as residents. Every quote is checked word for word against the transcript.'
  return { sides, basis }
}
