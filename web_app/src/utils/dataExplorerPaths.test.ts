import { describe, expect, it } from 'vitest'
import { DATA_EXPLORER_ENTRY, mapsEntryHref, resolveMapLegacyRedirect } from './dataExplorerPaths'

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

describe('where Maps opens (#5597)', () => {
  it('is the saved place’s state, or the whole country', () => {
    expect(mapsEntryHref({ state: 'AL' })).toBe(`${DATA_EXPLORER_ENTRY}?state=AL`)
    expect(mapsEntryHref({ state: ' va ' })).toBe(`${DATA_EXPLORER_ENTRY}?state=VA`)
    expect(mapsEntryHref(null)).toBe(DATA_EXPLORER_ENTRY)
    expect(mapsEntryHref({})).toBe(DATA_EXPLORER_ENTRY)
    // Not a state we can draw: the country, never a broken address.
    expect(mapsEntryHref({ state: 'ZZ' })).toBe(DATA_EXPLORER_ENTRY)
    expect(mapsEntryHref({ state: 'Alabama' })).toBe(DATA_EXPLORER_ENTRY)
  })
})
