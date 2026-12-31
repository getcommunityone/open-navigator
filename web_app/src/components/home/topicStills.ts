// The real meetings on Home's topic cards (#5771). Each still is from a public meeting where the topic came up, picked by eye:
// officials at their table, no resident as the subject, no broadcaster's badge.
import type { CSSProperties } from 'react'

export interface TopicStill {
  videoId: string
  /** The place whose meeting it is, for the credit. */
  place: string
  /** The square to show: its centre, as a share of the still's width and height, and its side as a share of the height. */
  x: number
  y: number
  side: number
}

export const TOPIC_STILLS: Readonly<Record<string, TopicStill | undefined>> = {
  'data-centers': { videoId: 'wRBpb9o1XEU', place: 'Barron County, Wisconsin', x: 0.36, y: 0.58, side: 0.62 }, // county board, October 2026
  'license-plate-readers': { videoId: 'u9ip5bJeEaQ', place: 'Tuscaloosa, Alabama', x: 0.36, y: 0.36, side: 0.55 }, // city council, November 17, 2026
  'short-term-rentals': { videoId: 'dpsVXjug-q0', place: 'Orem, Utah', x: 0.5, y: 0.68, side: 0.36 }, // city council, December 8, 2026
}

/** Places the 16:9 still inside a square box, so only the chosen square shows. */
export function stillStyle({ x, y, side }: Pick<TopicStill, 'x' | 'y' | 'side'>): CSSProperties {
  const height = 100 / side
  const width = (height * 16) / 9
  const pct = (n: number) => `${n.toFixed(1)}%`
  return { width: pct(width), height: pct(height), left: pct(50 - x * width), top: pct(50 - y * height), maxWidth: 'none' }
}
