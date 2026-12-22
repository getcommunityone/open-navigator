import { describe, expect, it } from 'vitest'
import { asTownSection, townPickPath } from './townPaths'

describe('a town picked in the header on a town page opens that town (#4561)', () => {
  const atlanta = { state: 'ga', city: ' Atlanta ' }

  it('opens the picked town from a town front page', () => {
    expect(townPickPath('/jurisdiction/city_4739560', atlanta)).toBe('/your-town?state=GA&city=Atlanta')
  })

  it('keeps the tab the reader was on', () => {
    expect(townPickPath('/jurisdiction/city_4739560/schools', atlanta)).toBe(
      '/your-town?state=GA&city=Atlanta&tab=schools',
    )
    expect(townPickPath('/jurisdiction/city_4739560/public-safety/', atlanta)).toBe(
      '/your-town?state=GA&city=Atlanta&tab=public-safety',
    )
  })

  it('opens the front page when the tab is not one it knows', () => {
    expect(townPickPath('/jurisdiction/city_4739560/old-tab', atlanta)).toBe('/your-town?state=GA&city=Atlanta')
  })

  it('opens a picked county through the saved place', () => {
    expect(townPickPath('/jurisdiction/city_4739560', { state: 'TN', city: '' })).toBe('/your-town?state=TN')
  })

  it('opens the picked town edition from a weekly edition page (#4619)', () => {
    expect(townPickPath('/this-week/123', atlanta)).toBe('/your-town?state=GA&city=Atlanta&tab=weekly')
    expect(townPickPath('/this-week/123/', atlanta)).toBe('/your-town?state=GA&city=Atlanta&tab=weekly')
    expect(townPickPath('/this-week/123/2026-12-14', atlanta)).toBe('/your-town?state=GA&city=Atlanta&tab=weekly')
    expect(townPickPath('/this-week/123/2026-12-14/', atlanta)).toBe('/your-town?state=GA&city=Atlanta&tab=weekly')
    expect(townPickPath('/this-week/123/archive', atlanta)).toBe('/your-town?state=GA&city=Atlanta&tab=weekly')
    expect(townPickPath('/this-week/123', { state: 'TN', city: '' })).toBe('/your-town?state=TN&tab=weekly')
  })

  it('leaves every other page to set ?state=&city= in place', () => {
    for (const path of ['/', '/stories/guns', '/your-town', '/jurisdictions', '/this-week', '/this-week/', '/this-week/123/2026-12-14/extra']) {
      expect(townPickPath(path, atlanta)).toBeNull()
    }
  })

  it('reads only known tabs', () => {
    expect(asTownSection('government')).toBe('government')
    expect(asTownSection('weekly')).toBeUndefined()
    expect(asTownSection(null)).toBeUndefined()
  })
})
