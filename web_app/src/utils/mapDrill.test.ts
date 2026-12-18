import { describe, expect, it } from 'vitest'
import { mapCounty, mapDrillState, withMapCounty, withMapState } from './mapDrill'

describe('map drill in the URL (#2304)', () => {
  it('reads a valid two-letter state, upper-cased, else null', () => {
    expect(mapDrillState(new URLSearchParams('map_state=al'))).toBe('AL')
    expect(mapDrillState(new URLSearchParams('map_state=Alabama'))).toBeNull()
    expect(mapDrillState(new URLSearchParams('state=AL'))).toBeNull()
  })

  it("sets or clears the map's state and leaves the story's own params alone", () => {
    const sp = new URLSearchParams('state=TX&screen=overview&layer=sites')
    expect(withMapState(sp, 'AL').toString()).toBe('state=TX&screen=overview&layer=sites&map_state=AL')
    expect(withMapState(new URLSearchParams('layer=sites&map_state=AL&site=x'), null).toString()).toBe('layer=sites')
  })

  it('a pin opened on one state does not carry to another', () => {
    expect(withMapState(new URLSearchParams('map_state=AL&site=x'), 'GA').toString()).toBe('map_state=GA')
  })
})

describe('the county opened on a map (#4254)', () => {
  it('reads a 5-digit county of the state the map shows, else null', () => {
    expect(mapCounty(new URLSearchParams('county=01125'), 'AL')).toBe('01125')
    expect(mapCounty(new URLSearchParams('county=01125'), 'GA')).toBeNull()
    expect(mapCounty(new URLSearchParams('county=01125'), null)).toBeNull()
    expect(mapCounty(new URLSearchParams('county=Tuscaloosa'), 'AL')).toBeNull()
  })

  it('opens and closes a county, leaving the other params alone', () => {
    const sp = new URLSearchParams('map_state=AL&layer=comments')
    expect(withMapCounty(sp, '01125').toString()).toBe('map_state=AL&layer=comments&county=01125')
    expect(withMapCounty(new URLSearchParams('map_state=AL&county=01125'), null).toString()).toBe('map_state=AL')
  })

  it('leaves the county behind when the map moves to another state or the country', () => {
    expect(withMapState(new URLSearchParams('map_state=AL&county=01125'), 'GA').toString()).toBe('map_state=GA')
    expect(withMapState(new URLSearchParams('map_state=AL&county=01125'), null).toString()).toBe('')
  })
})
