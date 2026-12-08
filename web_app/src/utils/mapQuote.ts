import type { Stance } from './boxSplit'

/**
 * Maps a box's position (`rank` of `total`) into `count` contiguous zones (`0..count-1`).
 *
 * Contiguous zones mean moving slightly within one meeting's area keeps its recording playing without jitter, while
 * moving across the state or across stance bands switches cleanly through every available meeting/speaker passage.
 */
export function pickZoneIndex(rank: number, total: number, count: number): number {
  if (count <= 1 || total <= 1 || rank <= 0) return 0
  const clamped = Math.min(total - 1, Math.max(0, Math.floor(rank)))
  return Math.min(count - 1, Math.floor((clamped * count) / total))
}

/**
 * Maps an API topic `public_stance` value (`against` | `for` | `split` | `silent` | null) to a map box band side.
 * `split` maps to `neutral` (the plum band on topic maps); `silent` and unknown values carry no side.
 */
export function stanceFromPublicLean(publicStance: string | null | undefined): Stance | null {
  if (publicStance === 'against') return 'against'
  if (publicStance === 'for') return 'for'
  if (publicStance === 'split') return 'neutral'
  return null
}
