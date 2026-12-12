// The "Who spoke" screen's words on a topic story (#2161): the headline and the line under it name the group whose
// counts the screen prints, the public, the public and officials (Compare: All) or voting officials (Compare: Officials),
// so the label always matches the active Compare choice (web_app/CLAUDE.md, scope label rule).
import { positionsMajorityClause, whoWords, type Who } from './storyCaption'
import type { PositionVerdict } from './topicPositions'

const fmt = (n: number) => n.toLocaleString('en-US')
const meetingsWord = (n: number) => `${fmt(n)} ${n === 1 ? 'meeting' : 'meetings'}`
const cap1 = (t: string) => t.charAt(0).toUpperCase() + t.slice(1)

export interface PositionsScreenInput {
  who: Who
  /** Null while there are no counts or no verdict. */
  verdict: PositionVerdict | null
  /** Meetings where the group took a side (spokeOf). */
  spoke: number
  topicWord: string
  /** "in Alabama", "nationally". */
  where: string
  /** "Alabama", "America". */
  placeWord: string
  /** "In Alabama", "In Tuscaloosa, Alabama", "Across America". */
  scopeIntro: string
  againstVerb: string
  forVerb: string
}

/** The screen's headline: a short conclusion, no counts (owner 2026-11-26). */
export function positionsHeadline(i: PositionsScreenInput): string {
  const w = whoWords(i.who)
  const v = i.verdict
  if (!v) return `No position of ${w.actor} is on record for these meetings yet.`
  if (i.spoke === 0) return `${cap1(w.noneTook)} ${i.topicWord} in the meetings read ${i.where}.`
  if (v.kind === 'majority') {
    return `${i.scopeIntro}, ${positionsMajorityClause(v.side === 'against' ? i.againstVerb : i.forVerb, i.topicWord, i.who)}.`
  }
  if (v.kind === 'split') {
    if (i.who === 'all') return `The public and officials in ${i.placeWord} are divided on ${i.topicWord}.`
    if (i.who === 'council') return `Officials in ${i.placeWord} are divided on ${i.topicWord}.`
    return `The public in ${i.placeWord} is divided on ${i.topicWord}.`
  }
  return `Too few meetings where ${w.tookSide} to say which way ${i.placeWord} leans.`
}

/** The line under the headline: the counts, then what was read. */
export function positionsContext(i: PositionsScreenInput): string {
  const w = whoWords(i.who)
  const v = i.verdict
  const line =
    v && i.spoke > 0
      ? v.kind === 'majority'
        ? `${fmt(v.count)} of ${meetingsWord(v.of)} where ${w.tookSide}. `
        : `${cap1(w.tookSide)} in ${meetingsWord(i.spoke)}. `
      : ''
  return `${line}An AI read each meeting's transcript for ${w.poss} position: these are meetings, never counted speakers.`
}
