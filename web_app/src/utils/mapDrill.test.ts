import { describe, expect, it } from 'vitest'
import { mapDrillState, withMapState } from './mapDrill'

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
