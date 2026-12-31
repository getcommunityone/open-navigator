// The line of numbered marks of one meeting (#5590), kept pure so it is tested: which moments it has, where it ends, and
// where each mark goes. Nothing is estimated: we don't have the length of most recordings, so the line ends with the last clip.
import type { ReelClip } from '../api/reels'
import { formatTimestamp } from '../lib/timestamp'
import { reelFromClip, type Reel } from './reels'

export interface NumberedMoment {
  /** The moment's place in the meeting: the number on its mark and on its row. */
  n: number
  reel: Reel
}

/**
 * The clips Prev and Next go through in one meeting: the list's own, and, where the list allows, the meeting's other moments.
 * The list's clips are all in, topic clips too, so none is passed over and no step leads back the way it came (#5900).
 */
export function clipsOfMeeting(shown: readonly Reel[], moments: readonly Reel[], meetingId: number | null | undefined, walk: boolean): Reel[] {
  if (meetingId == null) return []
  const listed = shown.filter((r) => r.meetingId === meetingId)
  if (!walk) return listed
  const have = new Set(listed.map((r) => r.id))
  return [...listed, ...moments.filter((m) => m.meetingId === meetingId && !have.has(m.id))]
}

/** The meeting's moments, numbered in the order the API gives them: as they happened. */
export const numbered = (clips: readonly ReelClip[]): NumberedMoment[] =>
  clips.flatMap((c) => reelFromClip(c) ?? []).map((reel, i) => ({ n: i + 1, reel }))

/**
 * The meeting's clip just after (`1`) or before (`-1`) this one in time, passing over any the reader skipped; null at that
 * end of the meeting. `clips` are the meeting's, in any order.
 */
export function meetingStep(clips: readonly Reel[], reel: Pick<Reel, 'id' | 'start'>, step: 1 | -1, skipped: readonly string[]): Reel | null {
  const order = (a: Pick<Reel, 'id' | 'start'>, b: Pick<Reel, 'id' | 'start'>) => a.start - b.start || a.id.localeCompare(b.id)
  return clips.filter((c) => order(c, reel) * step > 0 && !skipped.includes(c.id)).sort((a, b) => order(a, b) * step)[0] ?? null
}

/** A start past this is a fault in the recording's times, not a long meeting. */
export const LATEST_START = 12 * 3600

/** The second the line ends at: the end of the last clip. Null when there is no line: one moment, or a time past 12 hours. */
export function trackEnd(moments: readonly NumberedMoment[]): number | null {
  if (moments.length < 2 || moments.some((m) => m.reel.start > LATEST_START)) return null
  return Math.max(...moments.map((m) => m.reel.end))
}

/** "6 moments, from 50:20 to 2:12:19": the first start and the last. After a lead, the times alone, to fit a phone's line. */
export function trackTitle(moments: readonly NumberedMoment[], lead = ''): string {
  const starts = moments.map((m) => m.reel.start)
  const times = `${formatTimestamp(Math.min(...starts))} to ${formatTimestamp(Math.max(...starts))}`
  return lead ? `${lead}: ${times}` : `${moments.length} moments, from ${times}`
}

/**
 * Where to centre marks `size` wide on a line `width` wide, so that none covers another and each is as near its own place
 * as it can be. `at` is in order. Marks that crowd are moved apart together, around the middle of their places.
 */
export function spread(at: readonly number[], size: number, width: number): number[] {
  const groups: { sum: number; n: number }[] = []
  at.forEach((x, i) => {
    let g = { sum: x - i * size, n: 1 }
    for (let last = groups[groups.length - 1]; last && last.sum / last.n > g.sum / g.n; last = groups[groups.length - 1]) {
      groups.pop()
      g = { sum: last.sum + g.sum, n: last.n + g.n }
    }
    groups.push(g)
  })
  const room = Math.max(width - size * at.length, 0)
  return groups
    .flatMap(({ sum, n }) => Array<number>(n).fill(size / 2 + Math.min(Math.max(sum / n - size / 2, 0), room)))
    .map((x, i) => x + i * size)
}

export interface TrackMark extends NumberedMoment {
  /** The moment's own place on the line. */
  at: number
  /** Where its mark is centred, and in which row from the top. */
  x: number
  row: number
}

/** Each moment's place on a line `width` wide, and its mark's. Marks share the rows in turn when one row can't hold them. */
export function layTrack(moments: readonly NumberedMoment[], end: number, size: number, width: number): { rows: number; marks: TrackMark[] } {
  const rows = Math.max(1, Math.ceil((moments.length * size) / width))
  const at = moments.map((m) => (m.reel.start / end) * width)
  const x = new Array<number>(moments.length)
  for (let row = 0; row < rows; row++) {
    const mine = at.flatMap((_, i) => (i % rows === row ? [i] : []))
    spread(mine.map((i) => at[i]!), size, width).forEach((p, k) => {
      x[mine[k]!] = p
    })
  }
  return { rows, marks: moments.map((m, i) => ({ ...m, at: at[i]!, x: x[i]!, row: i % rows })) }
}

const STEPS = [60, 300, 600, 900, 1800, 3600, 7200, 14400]

/** The times written between 0:00 and the end: round ones, `gap` pixels apart or more, none too near either end. */
export function trackTicks(end: number, width: number, gap = 90): number[] {
  const step = STEPS.find((s) => (s / end) * width >= gap)
  if (!step) return []
  return Array.from({ length: Math.floor(end / step) }, (_, i) => (i + 1) * step).filter((t) => ((end - t) / end) * width >= gap * 0.75)
}
