/**
 * The count of meetings where officials sided against the public that a state map states in its title (#1760).
 *
 * The map summed its states' rows, and the card's paragraph printed the nation's own count from the caption facts. A
 * meeting with no state is in the second and not the first, so one card said 22 in the map's title and 23 in the
 * paragraph under it. The nation's title now states the nation's count when the card has it. On one state the map states
 * that state's own row, never the nation's: summed over every state, a state's title carried the country's number.
 */
export function officialsMeetingsFor({
  stance,
  zoomedState,
  nationalTotal,
}: {
  stance: ReadonlyArray<{ state_code: string; disagreement_meetings?: number | null }> | null | undefined
  /** The state the map is drawn for, or null for the nation. */
  zoomedState: string | null
  /** The nation's count from the facts the card's own paragraph prints, when the card has them. */
  nationalTotal?: number | null
}): number {
  const rows = stance ?? []
  const own = (n: number | null | undefined) => Math.max(0, n ?? 0)
  if (zoomedState) return own(rows.find((r) => r.state_code === zoomedState)?.disagreement_meetings)
  if (nationalTotal != null) return own(nationalTotal)
  return rows.reduce((a, r) => a + own(r.disagreement_meetings), 0)
}
