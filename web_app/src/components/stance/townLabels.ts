import { boxesOverlap, type LabelBox } from './labelCollision'

/** A town bubble to name: its (nudged) place and radius in map units, its name and its meetings (the priority). */
export interface TownBubble {
  id: string
  x: number
  y: number
  r: number
  text: string
  meetings: number
}

export interface TownLabel {
  id: string
  x: number
  y: number
  anchor: 'start' | 'end' | 'middle'
  text: string
}

/** Whether a circle touches a box. */
const circleHitsBox = (cx: number, cy: number, r: number, b: LabelBox): boolean => {
  const nx = Math.max(b[0], Math.min(cx, b[2]))
  const ny = Math.max(b[1], Math.min(cy, b[3]))
  return (cx - nx) ** 2 + (cy - ny) ** 2 < r * r
}

/**
 * #2436: town names for the state bubble map, placed the way `StoryCountyMap` places them (#1115, #1707): largest meetings
 * first, each town tries right, left, above, below its bubble and takes the first spot that is inside the frame, overlaps no
 * label already placed and touches no bubble (its own included). A town with no free spot has no label here and shows its
 * name on hover or focus instead. Deterministic: ties by id.
 */
export function placeTownLabels(
  bubbles: readonly TownBubble[],
  o: { size: number; frame: [number, number, number, number]; gap?: number; width?: (text: string) => number },
): TownLabel[] {
  const { size, frame } = o
  const gap = o.gap ?? size * 0.3
  const width = o.width ?? ((t: string) => t.length * size * 0.55)
  const h = size * 1.1
  const order = [...bubbles].sort((a, b) => b.meetings - a.meetings || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0))
  const placed: LabelBox[] = []
  const out: TownLabel[] = []
  for (const b of order) {
    if (!b.text) continue
    const w = width(b.text)
    const d = b.r + gap
    const tries: { box: LabelBox; x: number; y: number; anchor: TownLabel['anchor'] }[] = [
      { box: [b.x + d, b.y - h / 2, b.x + d + w, b.y + h / 2], x: b.x + d, y: b.y, anchor: 'start' },
      { box: [b.x - d - w, b.y - h / 2, b.x - d, b.y + h / 2], x: b.x - d, y: b.y, anchor: 'end' },
      { box: [b.x - w / 2, b.y - d - h, b.x + w / 2, b.y - d], x: b.x, y: b.y - d - h / 2, anchor: 'middle' },
      { box: [b.x - w / 2, b.y + d, b.x + w / 2, b.y + d + h], x: b.x, y: b.y + d + h / 2, anchor: 'middle' },
    ]
    const at = tries.find(
      (t) =>
        t.box[0] >= frame[0] && t.box[2] <= frame[2] && t.box[1] >= frame[1] && t.box[3] <= frame[3] &&
        !placed.some((p) => boxesOverlap(t.box, p)) &&
        !bubbles.some((q) => circleHitsBox(q.x, q.y, q.r, t.box)),
    )
    if (!at) continue
    placed.push(at.box)
    out.push({ id: b.id, x: at.x, y: at.y, anchor: at.anchor, text: b.text })
  }
  return out
}
