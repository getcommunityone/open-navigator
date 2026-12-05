/** A label's box in map units: [x0, y0, x1, y1]. */
export type LabelBox = [number, number, number, number]

export const boxesOverlap = (a: LabelBox, b: LabelBox): boolean => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1]

/**
 * Which labels fit (#1707). Candidates come highest priority first (the scope's town, then the most meetings); each lists its
 * positions in the order to try. A candidate takes the first position inside the bounds that overlaps no label already placed;
 * one with no free position is hidden (it shows on hover or focus of its ring instead). Returns the chosen position index
 * by candidate key, so a hidden label is simply absent.
 */
export function pickLabelSlots(
  cands: readonly { key: string; tries: readonly LabelBox[] }[],
  bounds: { x0: number; x1: number },
): Map<string, number> {
  const placed: LabelBox[] = []
  const out = new Map<string, number>()
  for (const c of cands) {
    const at = c.tries.findIndex((b) => b[0] >= bounds.x0 && b[2] <= bounds.x1 && !placed.some((o) => boxesOverlap(b, o)))
    if (at < 0) continue
    placed.push(c.tries[at]!)
    out.set(c.key, at)
  }
  return out
}
