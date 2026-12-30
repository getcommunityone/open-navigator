/**
 * The measures the explorer's meeting map colours by (#5286). Places compare on a share, never a raw count, and a place
 * with too little on record has no value (CLAUDE.md, "Trends Are Shares").
 */
import type { ReadCounts } from '../api/questionReadings'

/** Recorded meetings a place needs before its share is shown. */
export const MIN_RECORDED = 20
export const MIN_TOPIC = 3
/** Meetings read, or votes taken, a place needs before its share is shown (the maps' POSITION_FLOOR). */
export const MIN_READ = 5

export type MeasureId = 'came_up' | 'for' | 'against' | 'both' | 'none' | 'passed' | 'failed'

/** `what` finishes "Showing …" and heads a caption: what the shades measure, in a reader's words. */
export const MEASURES: Record<MeasureId, { label: string; what: string; of: string; needs: string }> = {
  came_up: { label: 'Came up', what: 'how often the topic came up', of: 'recorded meetings', needs: `${MIN_RECORDED} recorded meetings and ${MIN_TOPIC} on the topic` },
  for: { label: 'Spoke for', what: 'how often the public spoke for', of: 'meetings read', needs: `${MIN_READ} meetings read` },
  against: { label: 'Spoke against', what: 'how often the public spoke against', of: 'meetings read', needs: `${MIN_READ} meetings read` },
  both: { label: 'Spoke both ways', what: 'how often the public spoke both ways', of: 'meetings read', needs: `${MIN_READ} meetings read` },
  none: { label: 'No side taken', what: 'how often the public took no side', of: 'meetings read', needs: `${MIN_READ} meetings read` },
  passed: { label: 'Votes passed', what: 'how often votes passed', of: 'votes', needs: `${MIN_READ} votes` },
  failed: { label: 'Votes failed', what: 'how often votes failed', of: 'votes', needs: `${MIN_READ} votes` },
}

export const parseMeasure = (v: string | null): MeasureId => (v && v in MEASURES ? (v as MeasureId) : 'came_up')

/** A share with what it is made of; `value` is a percentage. */
export interface Share {
  value: number
  n: number
  of: number
}

const share = (n: number, of: number, floor: number): Share | null => (of >= floor ? { value: (n / of) * 100, n, of } : null)

export function cameUpShare(meetings: number, recorded: number | null | undefined): Share | null {
  return meetings >= MIN_TOPIC && recorded ? share(meetings, recorded, MIN_RECORDED) : null
}

/** A place's share for every measure but "came up". */
export function readShare(c: ReadCounts, measure: MeasureId): Share | null {
  const read = c.meetings_read
  const passed = c.votes_passed ?? 0
  const failed = c.votes_failed ?? 0
  const votes = passed + failed
  switch (measure) {
    case 'for':
      return share(c.public_for, read, MIN_READ)
    case 'against':
      return share(c.public_against, read, MIN_READ)
    case 'both':
      return share(c.public_both, read, MIN_READ)
    case 'none':
      return share(Math.max(0, read - c.public_for - c.public_against - c.public_both), read, MIN_READ)
    case 'passed':
      return share(passed, votes, MIN_READ)
    case 'failed':
      return share(failed, votes, MIN_READ)
    default:
      return null
  }
}

export const pct = (v: number) => `${v < 10 ? v.toFixed(1) : Math.round(v)}%`
