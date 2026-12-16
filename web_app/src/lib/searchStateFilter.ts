/** The parts of a search that belong to the state before: its city and county, their body, and the page and tab shown. */
const TIED_TO_THE_OLD_STATE = ['city', 'county', 'body', 'jurisdiction_details', 'page', 'tab']

/**
 * The search page's URL after choosing a state (#4144), or "All States" (`''`). The other filters stay. A city, county or
 * body from the state before is dropped, and the results start again at page 1.
 */
export function withStateFilter(current: URLSearchParams, stateCode: string, query: string): URLSearchParams {
  const p = new URLSearchParams(current)
  for (const key of TIED_TO_THE_OLD_STATE) p.delete(key)
  if (query.trim()) p.set('q', query)
  else p.delete('q')
  if (stateCode) p.set('state', stateCode)
  else p.delete('state')
  return p
}
