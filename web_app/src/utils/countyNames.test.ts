import { describe, expect, it } from 'vitest'
import { countiesNoun, countyTitle } from './countyNames'

describe('what a county is called (#5597)', () => {
  it('says County, and Parish in Louisiana', () => {
    expect(countyTitle('Chilton', '01021')).toBe('Chilton County')
    expect(countyTitle('Orleans', '22071')).toBe('Orleans Parish')
    expect(countyTitle('James City', '51095')).toBe('James City County')
  })

  it('tells a city that belongs to no county from the county it shares a name with', () => {
    expect(countyTitle('Richmond', '51760')).toBe('Richmond city')
    expect(countyTitle('Richmond', '51159')).toBe('Richmond County')
    expect(countyTitle('Baltimore', '24510')).toBe('Baltimore city')
    expect(countyTitle('Carson City', '32510')).toBe('Carson City')
  })

  it('never calls an area a county when it isn’t one', () => {
    expect(countyTitle('District of Columbia', '11001')).toBe('District of Columbia')
    expect(countyTitle('Anchorage', '02020')).toBe('Anchorage')
    expect(countyTitle('Juneau City and Borough', '02110')).toBe('Juneau City and Borough')
  })

  it('names a state’s counties together', () => {
    expect(countiesNoun('01')).toBe('counties')
    expect(countiesNoun('22')).toBe('parishes')
    expect(countiesNoun(null)).toBe('counties')
  })
})
