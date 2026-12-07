// Where a place's view is in its loading (#1708). Decided in one function so no surface can call a place that is still
// loading "empty", read a failed request as "no records", or show the last place's numbers under the new place's name.
import type { LoadState, ScreenText } from './dataStory'

/** pending: not known yet. failed: the meeting counts could not be loaded. loaded: they are in (with records or none). */
export type PlacePhase = 'pending' | 'failed' | 'loaded'

export interface PlacePhaseInput {
  /** The asked place is not yet the place the story speaks for (its level is still being decided). */
  settling: boolean
  /** The load state of the meeting counts (`meeting-mentions`), which the headline is built from; undefined is not started. */
  meetings: LoadState | undefined
}

/**
 * Only a loaded place may be said to have no records. A place that is settling, or whose meeting counts are still on
 * their way, is pending; one whose counts failed to load is failed, which is neither "loading" nor "none".
 */
export function placePhase({ settling, meetings }: PlacePhaseInput): PlacePhase {
  if (settling || !meetings || meetings === 'loading') return 'pending'
  return meetings === 'error' ? 'failed' : 'loaded'
}

/** The headline of a place that is loading: its name and no figure. */
export function placeLoadingText(place: string): ScreenText {
  return { headline: `Loading ${place}…`, context: '', empty: false, failed: false, loading: true }
}
