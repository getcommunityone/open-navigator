import { describe, expect, it } from 'vitest'
import { activeNavKey, isDataExplorerPath } from './navActive'

describe('activeNavKey', () => {
  it('lights Home on home', () => {
    expect(activeNavKey('/')).toBe('home')
  })
  it('lights Topics / Stories on the hub and every story', () => {
    expect(activeNavKey('/stories')).toBe('stories')
    expect(activeNavKey('/stories/')).toBe('stories')
    expect(activeNavKey('/stories/data-centers')).toBe('stories')
    expect(activeNavKey('/challenge/data-centers')).toBe('stories')
    expect(activeNavKey('/stories-old')).toBeNull()
  })
  it("lights Your Town on a town's pages, its newsletter and the picker (#4138)", () => {
    expect(activeNavKey('/your-town')).toBe('places')
    expect(activeNavKey('/jurisdiction/0177256')).toBe('places')
    expect(activeNavKey('/jurisdiction/0177256/meetings')).toBe('places')
    expect(activeNavKey('/this-week/0177256/2026-12-07')).toBe('places')
    expect(activeNavKey('/jurisdictions')).toBeNull()
  })
  it('lights Maps / Explore on /data-explorer and subpaths (#5104, #5143)', () => {
    expect(activeNavKey('/data-explorer')).toBe('explore')
    expect(activeNavKey('/data-explorer/')).toBe('explore')
    expect(activeNavKey('/data-explorer/map/us/2024/median_household_income')).toBe('explore')
    expect(activeNavKey('/data-explorer/scorecard')).toBe('explore')
    expect(activeNavKey('/data-explorer-legacy')).toBeNull()
  })
  it('lights Search on /search only, and nothing on a page outside the four sections', () => {
    expect(activeNavKey('/search')).toBe('search')
    expect(activeNavKey('/how-it-works')).toBeNull()
    expect(activeNavKey('/chat')).toBeNull()
  })
})

describe('isDataExplorerPath', () => {
  it('matches /data-explorer and subpaths without matching sibling prefixes', () => {
    expect(isDataExplorerPath('/data-explorer')).toBe(true)
    expect(isDataExplorerPath('/data-explorer/')).toBe(true)
    expect(isDataExplorerPath('/data-explorer/map/us/2024/median_household_income')).toBe(true)
    expect(isDataExplorerPath('/data-explorer/scorecard')).toBe(true)
    expect(isDataExplorerPath('/data-explorer-legacy')).toBe(false)
    expect(isDataExplorerPath('/stories/data-centers')).toBe(false)
    expect(isDataExplorerPath('/')).toBe(false)
  })
})
