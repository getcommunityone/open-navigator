/**
 * The map's own drill (#2304), kept in the URL apart from the story's scope: `map_state` is the state the map shows,
 * whatever place the story speaks for. Clicking the map changes only this; the story is a separate link.
 */

export const MAP_STATE_PARAM = 'map_state'

export function mapDrillState(sp: Pick<URLSearchParams, 'get'>): string | null {
  const v = sp.get(MAP_STATE_PARAM)
  return v && /^[A-Za-z]{2}$/.test(v) ? v.toUpperCase() : null
}

/** The params with the map drilled to `code` (or back to the country). An open site pin belongs to the old view. */
export function withMapState(sp: URLSearchParams, code: string | null): URLSearchParams {
  const next = new URLSearchParams(sp)
  next.delete('site')
  if (code) next.set(MAP_STATE_PARAM, code.toUpperCase())
  else next.delete(MAP_STATE_PARAM)
  return next
}
