/**
 * #2431: the rules of the home map's hand-off between the square country map and a state's shape map, kept pure so every
 * home topic card (data centers, a topic story, a candidate topic) shares one tested decision. `HomeStoryMap` carries them out.
 */
export type HomeMapLayer = 'squares' | 'shapes'

export interface HandoffState {
  /** What is drawn now. */
  layer: HomeMapLayer
  /** The state the map is drilled into (the URL's), or null for the country. */
  mapState: string | null
  /** The reader asked for less motion: every move is a jump. */
  reduced: boolean
  /** The map on screen has an `<svg>` to copy (it is drawn, not a skeleton or a locations layer). */
  hasSvg: boolean
}

export interface Handoff {
  layer: HomeMapLayer
  /** Cross-fade a frozen copy of the old map over the new one. */
  ghost: boolean
  /** The shape map's camera starts on the whole country and flies to the state. */
  flyIn: boolean
}

/** The layer a map starts on: a deep link to a state opens on its shapes; the country opens on the squares. */
export const initialLayer = (mapState: string | null): HomeMapLayer => (mapState ? 'shapes' : 'squares')

/** A state is asked for while the squares are showing: give way to the shapes, copying the squares so they fade, not scale. */
export function enterState(s: HandoffState): Handoff | null {
  if (!s.mapState || s.layer !== 'squares') return null
  return { layer: 'shapes', ghost: s.hasSvg && !s.reduced, flyIn: !s.reduced }
}

/**
 * The country is asked for while the shapes are showing. Wait for the camera to land (`landed`), unless there is nothing to
 * fly (no svg): then the squares come back at once. A reader who asked for less motion gets them with no fade.
 */
export function leaveState(s: HandoffState & { landed: boolean }): Handoff | null {
  if (s.mapState || s.layer !== 'shapes') return null
  if (!s.hasSvg || s.landed) return { layer: 'squares', ghost: s.hasSvg && !s.reduced, flyIn: false }
  return null
}
