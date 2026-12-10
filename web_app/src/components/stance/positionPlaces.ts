/**
 * #2400: a data-centers state map reads the same speaker counts as the national map. The national map colours a state
 * from `GET /api/data-centers/positions` → `by_state`; the drilled map draws `GET /api/topics/{id}/places`, whose sides come
 * from the topic lean reading and can be empty for every place. These helpers carry the positions' `by_place` counts onto
 * the places rows, and tell the map when the state's sides still can't be placed on any town.
 */
import type { DataCenterPositionPlace, PositionStateCount } from '../../api/dataCenters'

/** The place fields the merge reads and writes (a subset of `TopicPlaceCount` / `PlaceCount`). */
export interface MergeablePlace {
  jurisdiction_id: string
  jurisdiction_name?: string | null
  lean_meetings?: number
  speakers_for?: number
  speakers_against?: number
  speakers_question?: number
  speakers_neutral?: number
}

/** Both sides the state map colours: a speaker for or against. */
export interface StateSplit {
  against: number
  for: number
}

const sidesOf = (p: MergeablePlace) =>
  Math.max(0, p.speakers_for ?? 0) + Math.max(0, p.speakers_against ?? 0) + Math.max(0, p.speakers_question ?? 0) + Math.max(0, p.speakers_neutral ?? 0)

/**
 * The places rows with the positions' speaker counts merged in by `jurisdiction_id`. Only when no places row in the state
 * has a side of its own (no lean reading and no counts): a read state's `speakers_*` are MEETINGS in the topic's words, and
 * speakers must never be mixed into them. A row with no match keeps its zeros; nothing is invented.
 */
export function mergePositionPlaces<T extends MergeablePlace>(rows: readonly T[], byPlace: readonly DataCenterPositionPlace[] | null | undefined): T[] {
  if (!byPlace?.length || rows.some((r) => (r.lean_meetings ?? 0) > 0 || sidesOf(r) > 0)) return [...rows]
  const byId = new Map(byPlace.map((p) => [p.jurisdiction_id, p]))
  return rows.map((r) => {
    const p = byId.get(r.jurisdiction_id)
    if (!p) return r
    return {
      ...r,
      speakers_for: Math.max(0, p.speakers_for),
      speakers_against: Math.max(0, p.speakers_against),
      speakers_question: Math.max(0, p.speakers_question),
      speakers_neutral: Math.max(0, p.speakers_neutral),
    }
  })
}

/**
 * The places rows recounted in speakers only: every row's `speakers_*` from the positions row with the same
 * `jurisdiction_id` (0 where none), and the topic reading's meeting counts cleared, so the two units never mix. Used when a
 * v4 reading colours nothing in the state but the national map's speakers do (#2400): the map then draws speakers, as the
 * national map does.
 */
export function speakerPlaces<
  T extends MergeablePlace & { silent_meetings?: number; public_against_meetings?: number; disagreement_meetings?: number; publishable?: boolean | null },
>(
  rows: readonly T[],
  byPlace: readonly DataCenterPositionPlace[] | null | undefined,
): T[] {
  const byId = new Map((byPlace ?? []).map((p) => [p.jurisdiction_id, p]))
  return rows.map((r) => {
    const p = byId.get(r.jurisdiction_id)
    return {
      ...r,
      lean_meetings: 0,
      silent_meetings: 0,
      public_against_meetings: 0,
      disagreement_meetings: 0,
      publishable: null,
      speakers_for: Math.max(0, p?.speakers_for ?? 0),
      speakers_against: Math.max(0, p?.speakers_against ?? 0),
      speakers_question: Math.max(0, p?.speakers_question ?? 0),
      speakers_neutral: Math.max(0, p?.speakers_neutral ?? 0),
    }
  })
}

/** The public comment counts a places row carries (#2961, `topic_place_comment`). */
export interface CommentCounts {
  jurisdiction_id: string
  comments_for?: number
  comments_against?: number
  comments_question?: number
  comments_neutral?: number
}

/**
 * #2961: the places rows recounted from what the public said at the microphone, for a state whose AI reading colours
 * nothing. Each row's own `comments_*` become its `speakers_*` (for, against, asked a question, no side), with the reading's
 * meeting counts cleared, the same speaker mode the data-centers map uses (#2400), so the colours and key line up.
 */
export function commentPlaces<T extends Parameters<typeof speakerPlaces>[0][number] & CommentCounts>(rows: readonly T[]): T[] {
  return speakerPlaces(
    rows,
    rows.map((r) => ({
      jurisdiction_id: r.jurisdiction_id,
      speakers_for: r.comments_for ?? 0,
      speakers_against: r.comments_against ?? 0,
      speakers_question: r.comments_question ?? 0,
      speakers_neutral: r.comments_neutral ?? 0,
    })) as unknown as DataCenterPositionPlace[],
  )
}

/** The v4 fields that say a place or county is drawn with a side (#2016): published, with for or against meetings. */
export function v4HasSides(
  byPlace: readonly { publishable?: boolean | null; speakers_for?: number; speakers_against?: number }[],
  byCounty: readonly { publishable: boolean; for_meetings: number; against_meetings: number }[] | null | undefined,
): boolean {
  return (
    byPlace.some((p) => p.publishable === true && ((p.speakers_for ?? 0) > 0 || (p.speakers_against ?? 0) > 0)) ||
    (byCounty ?? []).some((a) => a.publishable && a.for_meetings + a.against_meetings > 0)
  )
}

/** True when some row now carries a speaker for or against: the comments layer has something to colour. */
export function placesHaveSides(rows: readonly MergeablePlace[]): boolean {
  return rows.some((r) => (r.speakers_for ?? 0) > 0 || (r.speakers_against ?? 0) > 0)
}

/** The state's national for/against split from `by_state`, or null when it has none. */
export function stateSplitOf(byState: readonly PositionStateCount[] | null | undefined, stateCode: string): StateSplit | null {
  const row = byState?.find((s) => s.state_code === stateCode)
  if (!row) return null
  const against = Math.max(0, row.speakers_against ?? 0)
  const forN = Math.max(0, row.speakers_for ?? 0)
  return against + forN > 0 ? { against, for: forN } : null
}

/**
 * The split to footnote on the drilled map: the national row's sides when none of them could be placed on a town
 * (after the merge), else null (the towns are coloured, or the state has no sides at all).
 */
export function unplacedStateSplit(rows: readonly MergeablePlace[], split: StateSplit | null): StateSplit | null {
  return split && !placesHaveSides(rows) ? split : null
}

/**
 * Whether a click on the national map may open the state's counties ("we should not drill down if nothing is there", owner,
 * 7 Dec 2026). Unknown (still loading) counts as yes, so a click is never swallowed on a guess.
 */
export function stateHasRecord(meetings: number | null | undefined, stance?: { meetings?: number | null; speakers_for?: number | null; speakers_against?: number | null; speakers_question?: number | null; speakers_neutral?: number | null } | null, loaded = true): boolean {
  if (!loaded) return true
  if ((meetings ?? 0) > 0) return true
  if (!stance) return false
  return (
    (stance.meetings ?? 0) > 0 ||
    (stance.speakers_for ?? 0) + (stance.speakers_against ?? 0) + (stance.speakers_question ?? 0) + (stance.speakers_neutral ?? 0) > 0
  )
}
