import { describe, expect, it } from 'vitest'
import { kindFromUrl, kindInType, pageFromUrl, patchSearch, typesFromUrl, typesParam } from './searchUrl'

const ALL = ['leaders', 'meetings', 'organizations', 'bills']
const url = (s: string) => new URLSearchParams(s)

describe('patchSearch (#4267)', () => {
  it('keeps every filter it is not told about', () => {
    const out = patchSearch(url('q=zoning&state=AL&document_type=minutes&full_text=true&cause_id=housing&tab=meetings'), { page: '2' })
    expect(out.toString()).toBe('q=zoning&state=AL&document_type=minutes&full_text=true&cause_id=housing&tab=meetings&page=2')
  })

  it('takes a filter off and starts again at page 1', () => {
    expect(patchSearch(url('q=zoning&cause_id=housing&page=3'), { cause_id: null }).toString()).toBe('q=zoning')
    expect(patchSearch(url('q=zoning&page=3'), { sort: '' }).toString()).toBe('q=zoning')
  })

  it('leaves the address it was given alone', () => {
    const before = url('q=a&page=2')
    patchSearch(before, { q: 'b' })
    expect(before.toString()).toBe('q=a&page=2')
  })
})

describe('result types in the address (#4267)', () => {
  it('means every type when none is named', () => {
    expect(typesFromUrl(url('q=x'), ALL)).toEqual(ALL)
    expect(typesParam(ALL, ALL)).toBeNull()
    expect(typesFromUrl(url('types=unknown'), ALL)).toEqual(ALL)
  })

  it('round-trips any number of types, and none', () => {
    for (const picked of [['bills'], ['leaders', 'meetings', 'bills'], []]) {
      expect(typesFromUrl(patchSearch(url('q=x'), { types: typesParam(picked, ALL) }), ALL)).toEqual(picked)
    }
  })

  it('reads the old names', () => {
    expect(typesFromUrl(url('types=contacts'), ALL)).toEqual(['leaders'])
  })

  it('opens a place link with jurisdiction details on organizations', () => {
    expect(typesFromUrl(url('jurisdiction_details=%5B%5D'), ALL)).toEqual(['organizations'])
  })
})

it('a page that is not a positive number is page 1', () => {
  for (const s of ['', 'page=0', 'page=-2', 'page=abc']) expect(pageFromUrl(url(s))).toBe(1)
  expect(pageFromUrl(url('page=4'))).toBe(4)
})

describe('the kind of result in the address (#5568)', () => {
  const KINDS = ['decisions', 'meetings', 'leaders', 'legislation']
  it('opens on All, and on the kind `tab` or `type` names', () => {
    for (const all of ['q=x', 'q=x&type=all', 'q=x&tab=all']) expect(kindFromUrl(url(all), KINDS)).toBe('')
    expect(kindFromUrl(url('type=decisions'), KINDS)).toBe('decisions')
    expect(kindFromUrl(url('type=contacts'), KINDS)).toBe('leaders')
    expect(kindFromUrl(url('tab=meetings'), KINDS)).toBe('meetings')
  })
  it('leaves the Local laws list its own kinds of law', () => {
    expect(kindInType(url('tab=legislation&type=ordinance'), KINDS)).toBeNull()
    expect(kindFromUrl(url('tab=legislation&type=ordinance'), KINDS)).toBe('legislation')
  })
})
