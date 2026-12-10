/**
 * #3036 (owner, 10 Dec 2026): a topic map drawn from the unit readings counts a period, by the day of the meeting. The
 * default is the past 3 months; the reader can widen it to the past year or all time with one switch, and the choice is
 * carried in `?window=`. The values are the API's (`GET /api/topics/{slug}/unit-readings?window=`), the same windows the
 * home cards use (`utils/homeWindow.ts`).
 */
import { windowLabel } from '../../utils/homeWindow'

export type MapWindow = 'quarter' | 'year' | 'all'

/** Narrowest first: the order of the switch, and the order an empty period widens in. */
export const MAP_WINDOWS: readonly MapWindow[] = ['quarter', 'year', 'all']

export const DEFAULT_MAP_WINDOW: MapWindow = 'quarter'

const SWITCH_WORDS: Record<MapWindow, string> = { quarter: 'Past 3 months', year: 'Past year', all: 'All time' }

export function isMapWindow(v: unknown): v is MapWindow {
  return typeof v === 'string' && (MAP_WINDOWS as readonly string[]).includes(v)
}

/** The period the link asks for. No `window`, or one we don't know, is the default: the past 3 months. */
export function parseMapWindow(sp: Pick<URLSearchParams, 'get'>): MapWindow {
  const v = sp.get('window')
  return isMapWindow(v) ? v : DEFAULT_MAP_WINDOW
}

/** The link's parameters with the period set. The default is left out, so a plain link stays plain. */
export function withMapWindow(prev: URLSearchParams, w: MapWindow): URLSearchParams {
  const next = new URLSearchParams(prev)
  if (w === DEFAULT_MAP_WINDOW) next.delete('window')
  else next.set('window', w)
  return next
}

/** The words on the switch: "Past 3 months". */
export function mapWindowWords(w: MapWindow): string {
  return SWITCH_WORDS[w]
}

/**
 * The period inside a sentence or a title: "the past 3 months", "the past year". Null for all time, which a title
 * leaves unsaid, and for a value we don't know.
 */
export function periodWords(w: string | null | undefined): string | null {
  return w === 'quarter' || w === 'year' ? windowLabel(w) : null
}

/**
 * The periods that were tried and held nothing before `shown` was drawn: from the one asked for up to, not including, the
 * one shown. Empty when the map did not widen. The switch shows them as not pressable.
 */
export function emptyWindows(requested: string | null | undefined, shown: MapWindow): MapWindow[] {
  const from = MAP_WINDOWS.indexOf(requested as MapWindow)
  const to = MAP_WINDOWS.indexOf(shown)
  return from >= 0 && to > from ? MAP_WINDOWS.slice(from, to) : []
}
