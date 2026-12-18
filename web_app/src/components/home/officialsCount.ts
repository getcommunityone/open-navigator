/**
 * The count of meetings where officials were for it and most public speakers against that a state map states in its title (#1760).
 *
 * The map summed its states' rows, and the card's paragraph printed the nation's own count from the caption facts. A
 * meeting with no state is in the second and not the first, so one card said 22 in the map's title and 23 in the
 * paragraph under it. The title now states the figure the page gives for its scope, the one its paragraph prints, for
 * the nation and for a state alike. A page that gives none uses the rows, as before.
 */
export function officialsMeetingsFor({
  stance,
  zoomedState,
  scopeTotal,
}: {
  stance: ReadonlyArray<{ state_code: string; disagreement_meetings?: number | null }> | null | undefined
  /** The state the map is drawn for, or null for the nation. */
  zoomedState: string | null
  /**
   * The count for the scope in effect (the nation, or the state the map is drawn for) from the facts the page's own
   * paragraph prints. `null`: the page has such facts and they are not loaded, or carry no count, so nothing is stated
   * (the rows' figure must not show for a moment and then change). Left out: the page has no such facts; use the rows.
   */
  scopeTotal?: number | null
}): number {
  const own = (n: number | null | undefined) => Math.max(0, n ?? 0)
  if (scopeTotal !== undefined) return own(scopeTotal)
  const rows = stance ?? []
  if (zoomedState) return own(rows.find((r) => r.state_code === zoomedState)?.disagreement_meetings)
  return rows.reduce((a, r) => a + own(r.disagreement_meetings), 0)
}
