import { describe, expect, it } from 'vitest'
import { applyDrillParams, parseDrillParams } from './censusDrillUrl'

const p = (q: string) => new URLSearchParams(q)

describe('parseDrillParams', () => {
  it('defaults to nation', () => {
    expect(parseDrillParams(p(''))).toEqual({ stateFips: null, countyGeoid: null, view: 'nation' })
  })
  it('state only', () => {
    expect(parseDrillParams(p('state=al'))).toEqual({ stateFips: '01', countyGeoid: null, view: 'state' })
  })
  it('state, county and level', () => {
    expect(parseDrillParams(p('state=AL&county=01001&level=place'))).toEqual({
      stateFips: '01',
      countyGeoid: '01001',
      view: 'place',
    })
    expect(parseDrillParams(p('state=AL&county=01001&level=zip')).view).toBe('zip')
  })
  it('county without level opens the county view', () => {
    expect(parseDrillParams(p('state=AL&county=01001')).view).toBe('county')
  })
  it('drops invalid values', () => {
    expect(parseDrillParams(p('state=ZZ&county=01001&level=zip')).view).toBe('nation')
    expect(parseDrillParams(p('state=AL&county=06001')).countyGeoid).toBeNull()
    expect(parseDrillParams(p('state=AL&county=abc')).countyGeoid).toBeNull()
    expect(parseDrillParams(p('state=AL&level=county')).view).toBe('state')
    expect(parseDrillParams(p('state=AL&level=bogus')).view).toBe('state')
  })
})

describe('applyDrillParams', () => {
  it('sets and clears, keeping other params', () => {
    const a = applyDrillParams(p('viz=bubble'), { stateFips: '01', countyGeoid: '01001', level: 'place' })
    expect(a.toString()).toBe('viz=bubble&state=AL&county=01001&level=place')
    const b = applyDrillParams(a, { stateFips: null, countyGeoid: null, level: null })
    expect(b.toString()).toBe('viz=bubble')
  })
  it('round-trips', () => {
    const q = applyDrillParams(p(''), { stateFips: '48', countyGeoid: '48201', level: 'zip' })
    expect(parseDrillParams(q)).toEqual({ stateFips: '48', countyGeoid: '48201', view: 'zip' })
  })
})
