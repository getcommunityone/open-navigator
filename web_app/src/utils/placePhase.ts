// Where a place's view is in its loading (#1708). Three states, decided in one place so no surface can call a place that is
// still loading "empty", or show the last place's numbers under the new place's name.
import type { LoadState, ScreenText } from './dataStory'

export type PlacePhase = 'pending' | 'records' | 'none'

export interface PlacePhaseInput {
  /** The asked place is not yet the place the story speaks for (its level is still being decided or its data is arriving). */
  settling: boolean
  /** The load state of the meeting counts (`meeting-mentions`). */
  meetings: LoadState
  /** Every count the headline could state (meetings, passages, agendas); null / undefined / 0 are "nothing on record". */
  counts: (number | null | undefined)[]
}

/** pending while anything the answer depends on is loading; "none" only once it has loaded with no records. */
export function placePhase({ settling, meetings, counts }: PlacePhaseInput): PlacePhase {
  if (settling || meetings === 'loading') return 'pending'
  return counts.some((n) => typeof n === 'number' && n > 0) ? 'records' : 'none'
}

/** The headline of a place that is loading: its name and no figure. */
export function placeLoadingText(place: string): ScreenText {
  return { headline: `Loading ${place}…`, context: '', empty: false, failed: false }
}
