// A topic story's four-colour map (#1127): the AI reading of each state's meetings (`topic_meeting_lean`, #1126) in the
// shape the box map splits by. The counts are meetings, not speakers: the public mostly opposed, mostly supported, or split. Meetings
// the AI didn't read stay grey. Pure, so the rule is tested without rendering.

import type { TopicCompare, TopicDivergence, TopicNeutral, TopicSide, TopicStanceMap } from '../api/topics'
import type { StateStance } from '../components/home/StoryStatesMap'
import { compareReading, divergenceNote, divergentAreas, isReadNoSide, readingLine, readingSingle, readingThin, shownFill, stateReading } from '../components/home/readingKey'

/**
 * The map's `stance` prop for a topic story.
 * - Not loaded yet, or failed: undefined (the map shows meetings only and claims nothing about a stance).
 * - Loaded, but the topic has no AI reading yet: [] (grey meetings, with the "no AI reading yet" note).
 * - Loaded with a reading: one entry per state that has one; its boxes split against / for / mixed by meeting counts.
 */
export function topicStanceForMap(
  map: TopicStanceMap | null | undefined,
  side: TopicSide = 'public',
  compare?: { compare: TopicCompare; divergence?: TopicDivergence | null; neutral?: TopicNeutral },
): StateStance[] | undefined {
  if (!map) return undefined
  if (!map.available) return []
  if (map.reading === 'v4') return v4StanceForMap(map, side, compare)
  return map.by_state
    .filter((s) => s.lean_meetings > 0)
    .map((s) => ({
      state_code: s.state_code,
      meetings: s.meetings,
      speakers_against: Math.max(0, s.public_against_meetings),
      speakers_for: Math.max(0, s.public_for_meetings),
      // Split (#1200): the public spoke but was divided or the reading unsure. Silent meetings stay out of the boxes.
      speakers_neutral: Math.max(0, s.no_side_meetings),
      silent_meetings: Math.max(0, s.silent_meetings ?? 0),
      speakers_question: 0,
      // Public-against is already a band; only the officials-against-the-public outline is carried as a lean count.
      disagreement_meetings: Math.max(0, s.disagreement_meetings),
    }))
}

/**
 * The v4 reading (#2016): one entry per state with at least one meeting read for the side's position. `readingFill` is the
 * state's whole fill (readingKey.readingFill: teal or red only where publishable, plum for the rest read, never a side
 * otherwise). The for / against / split counts are carried only where publishable, so nothing below the floor reaches a
 * band, a headline or a count; the hover line (`readingNote`) states the real counts either way.
 */
function v4StanceForMap(
  map: TopicStanceMap,
  side: TopicSide,
  compare?: { compare: TopicCompare; divergence?: TopicDivergence | null; neutral?: TopicNeutral },
): StateStance[] {
  const out: StateStance[] = []
  const mode = compare?.compare ?? 'all'
  // Divergence (#2038): colours are the public's reading, and are "not checked yet" until the officials axis is validated.
  const validated = compare?.divergence?.officials_validated === true
  const divergent = mode === 'divergence' ? divergentAreas(compare?.divergence, 'state') : new Map()
  for (const s of map.by_state) {
    const r = compareReading(stateReading(s), mode, validated)
    if (r.read <= 0) continue
    // Neutral excluded (the default, #2042): a read state with no clear side has no fill and carries no side counts, so it is
    // drawn in the flat "read; no one took a side" grey (#2141); its hover line still states the real counts.
    const fill = shownFill(r, compare?.neutral)
    const sided = fill != null
    out.push({
      state_code: s.state_code,
      meetings: s.meetings,
      speakers_for: r.publishable && sided ? r.for : 0,
      speakers_against: r.publishable && sided ? r.against : 0,
      speakers_neutral: r.publishable && sided ? r.split : 0,
      speakers_question: 0,
      silent_meetings: r.silent,
      disagreement_meetings: 0,
      readingFill: fill,
      readingThin: readingThin(r),
      readingSingle: readingSingle(r),
      readingNoSide: isReadNoSide(r, compare?.neutral),
      readingNote: [readingLine(r, side), divergenceNote(divergent.get(s.state_code))].filter(Boolean).join(' '),
      readingDivergent: divergent.has(s.state_code),
      readingNotChecked: r.publishReason === 'not_validated',
    })
  }
  return out
}
