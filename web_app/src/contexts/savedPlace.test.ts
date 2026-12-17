import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { savedPlace } from './savedPlace'

const typed = {
  address: '100 Example St, Tuscaloosa, AL 35401',
  state: 'AL',
  county: 'Tuscaloosa County',
  city: 'Tuscaloosa',
  latitude: 33.2,
  longitude: -87.5,
}

describe('savedPlace (#4258)', () => {
  it('keeps the place and drops the address and its coordinates', () => {
    expect(savedPlace(typed)).toEqual({ state: 'AL', county: 'Tuscaloosa County', city: 'Tuscaloosa' })
  })

  it('keeps the kind of place and the school board', () => {
    const county = { state: 'AL', county: 'Tuscaloosa County', city: '', granularity: 'county' as const, school_board: 'Tuscaloosa County Schools' }
    expect(savedPlace(county)).toEqual(county)
  })

  it('is used for every save and for what an earlier visit saved, and the picker prints nothing', () => {
    const ctx = readFileSync(new URL('./LocationContext.tsx', import.meta.url), 'utf8')
    expect(ctx).toContain('savedPlace(JSON.parse(savedLocation)')
    expect(ctx).toContain('const newLocation = savedPlace(picked)')
    const lookup = readFileSync(new URL('../components/AddressLookup.tsx', import.meta.url), 'utf8')
    expect(lookup).not.toContain('console.log')
  })
})
