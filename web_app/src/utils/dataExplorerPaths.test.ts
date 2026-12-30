import { describe, expect, it } from 'vitest'
import { mapKindOf } from '../components/explorer/MapKindSwitch'
import { DATA_EXPLORER_ENTRY, mapsEntryHref, resolveMapLegacyRedirect, townMapHref } from './dataExplorerPaths'

describe('resolveMapLegacyRedirect (#1942)', () => {
  it('redirects /data-explorer/map-legacy/us/:vintage/:metric to /data-explorer/map/us/:vintage/:metric', () => {
    expect(resolveMapLegacyRedirect('/data-explorer/map-legacy/us/2024/median_household_income')).toBe(
      '/data-explorer/map/us/2024/median_household_income',
    )
    expect(resolveMapLegacyRedirect('/data-explorer/map-legacy/us/2024/median_household_income/')).toBe(
      '/data-explorer/map/us/2024/median_household_income',
    )
    expect(resolveMapLegacyRedirect('/data-explorer/Map-Legacy/us/2024/median_household_income')).toBe(
      '/data-explorer/map/us/2024/median_household_income',
    )
    expect(resolveMapLegacyRedirect('/data-explorer/map-legacy/us/2024/median_household_income', '?mode=trend')).toBe(
      '/data-explorer/map/us/2024/median_household_income?mode=trend',
    )
  })

  it('redirects state and place legacy drilldown URLs directly to /data-explorer/map/us/:vintage/:metric in one hop', () => {
    expect(resolveMapLegacyRedirect('/data-explorer/map-legacy/state/13/2024/median_household_income')).toBe(
      '/data-explorer/map/us/2024/median_household_income',
    )
    expect(resolveMapLegacyRedirect('/data-explorer/map-legacy/state/13/2024/median_household_income/')).toBe(
      '/data-explorer/map/us/2024/median_household_income',
    )
    expect(resolveMapLegacyRedirect('/data-explorer/map-legacy/place/13/2024/poverty_rate', '?tab=table')).toBe(
      '/data-explorer/map/us/2024/poverty_rate?tab=table',
    )
  })

  it('redirects bare /data-explorer/map-legacy to /data-explorer/map', () => {
    expect(resolveMapLegacyRedirect('/data-explorer/map-legacy')).toBe('/data-explorer/map')
    expect(resolveMapLegacyRedirect('/data-explorer/map-legacy/')).toBe('/data-explorer/map')
    expect(resolveMapLegacyRedirect('/data-explorer/map-legacy', '?foo=1')).toBe('/data-explorer/map?foo=1')
  })
})

describe('where Maps opens (#5597, #5633)', () => {
  const LOCAL = `${DATA_EXPLORER_ENTRY}?meeting=data-centers`
  it('is local issues, on the saved place’s state or the whole country', () => {
    expect(mapsEntryHref({ state: 'AL' })).toBe(`${LOCAL}&map_state=AL`)
    expect(mapsEntryHref({ state: ' va ' })).toBe(`${LOCAL}&map_state=VA`)
    expect(mapsEntryHref(null)).toBe(LOCAL)
    expect(mapsEntryHref({})).toBe(LOCAL)
    // Not a state we can draw: the country, never a broken address.
    expect(mapsEntryHref({ state: 'ZZ' })).toBe(LOCAL)
    expect(mapsEntryHref({ state: 'Alabama' })).toBe(LOCAL)
    // The page reads it as the local issues map, not the community data one.
    expect(mapKindOf(new URLSearchParams(LOCAL.split('?')[1]))).toBe('government')
  })
})

// #5595: the Map link under a town's name.
describe('townMapHref', () => {
  it('opens the same map on the town’s own state and county', () => {
    const county = new URLSearchParams(townMapHref({ state_code: 'AL', county_geoid: '01125' }).split('?')[1])
    expect([county.get('map_state'), county.get('county')]).toEqual(['AL', '01125'])
  })
  it('opens on the state when no county is on record, or the one on record is another state’s', () => {
    expect(townMapHref({ state_code: 'AL', county_geoid: null })).toBe(mapsEntryHref({ state: 'AL' }))
    expect(townMapHref({ state_code: 'AL', county_geoid: '13121' })).toBe(mapsEntryHref({ state: 'AL' }))
  })
})
