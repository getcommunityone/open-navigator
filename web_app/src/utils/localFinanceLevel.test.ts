import { describe, expect, it } from 'vitest'
import { canFetchFinanceLevel } from './localFinanceLevel'

describe('#4877 local-finance levels a place can ask for', () => {
  it('a county page (no city) never asks for the city level, which the API answers 400', () => {
    const tuscaloosaCounty = { county: 'Tuscaloosa County' }
    expect(canFetchFinanceLevel('city', tuscaloosaCounty)).toBe(false)
    expect(canFetchFinanceLevel('county', tuscaloosaCounty)).toBe(true)
    expect(canFetchFinanceLevel('state', tuscaloosaCounty)).toBe(true)
    expect(canFetchFinanceLevel('school_district', tuscaloosaCounty)).toBe(true)
  })

  it('a city page with no county never asks for the county level', () => {
    expect(canFetchFinanceLevel('county', { city: 'Tuscaloosa' })).toBe(false)
    expect(canFetchFinanceLevel('city', { city: 'Tuscaloosa' })).toBe(true)
  })

  it('blank names count as missing; the state level needs neither', () => {
    expect(canFetchFinanceLevel('city', { city: '  ', county: null })).toBe(false)
    expect(canFetchFinanceLevel('school_district', {})).toBe(false)
    expect(canFetchFinanceLevel('state', {})).toBe(true)
  })
})

describe('#4877 the money modal only asks for levels the place can name', () => {
  it('every level=… fetch in MoneyGameModal is gated by canFetchFinanceLevel', async () => {
    const { readFileSync } = await import('node:fs')
    const { fileURLToPath } = await import('node:url')
    const src = readFileSync(fileURLToPath(new URL('../components/MoneyGameModal.tsx', import.meta.url)), 'utf8')
    const levelFetches = src.split('\n').filter((l) => /fetchLocalFinance\(\{[^}]*level/.test(l)).length
    expect(levelFetches).toBe(2)
    expect(src).toMatch(/enabled: open && !!stateCode && canFetchFinanceLevel\(l\.level, \{ city, county \}\)/)
    expect(src).toMatch(/const canAsk = canFetchFinanceLevel\(level, \{ city, county \}\)/)
    expect(src).toMatch(/enabled: open && !!stateCode && canAsk/)
  })
})
