// Every place here is a test stand-in.
import { describe, expect, it } from 'vitest'
import type { LocationData } from '../contexts/LocationContext'
import type { FollowItem } from '../lib/follows'
import { myTowns, myTownsLabel, ownTown, placeLocation, plainTownName, readerPlace, sameTown, townToLocation } from './myTowns'
import { sameTabPath } from './townPaths'

const follow = (target_id: string, label: string | null, place_type: string | null = 'city', target_type: FollowItem['target_type'] = 'place'): FollowItem => ({ target_type, target_id, label, url: null, created_at: null, notify: true, place_type })
const saved = (state: string, city: string, jurisdiction_id?: string): LocationData => ({ state, city, county: '', ...(jurisdiction_id ? { jurisdiction_id } : {}) })
const testville = saved('AL', 'Testville', 'testville_0100001')
const otherton = saved('GA', 'Otherton', 'otherton_1300002')
// As the API sends them: the newest follow first.
const follows = [follow('farside_2500003', 'Farside', 'town'), follow('otherton_1300002', 'Otherton'), follow('zoning', 'Zoning', null, 'topic')]
const labels = (...args: Parameters<typeof myTowns>) => myTowns(...args).map((t) => `${t.label}${t.active ? '*' : ''}`)

describe('the reader’s towns (#5524)', () => {
  it('lists the places followed and the one selected town, each once, with its state', () => {
    expect(labels(testville, testville, follows)).toEqual(['Otherton, GA', 'Farside, MA', 'Testville, AL*'])
    expect(labels(saved('TX', 'Visitville', 'visitville_4800004'), null, [follows[1]!])).toEqual(['Otherton, GA', 'Visitville, TX*'])
  })
  it('has the account’s town only while none is selected: one selected town at a time (owner, 2026-12-29, #5628)', () => {
    for (const account of [testville, saved('AL', 'Testville')]) {
      expect(labels(null, account, follows)).toEqual(['Testville, AL', 'Otherton, GA', 'Farside, MA'])
      expect(labels(otherton, account, follows)).toEqual(['Otherton, GA*', 'Farside, MA'])
    }
  })
  it('leaves out a school district whatever its id looks like, a state, a place we no longer serve and a whole state', () => {
    const out = [follow('test_public_schools_0100030', 'Test Public Schools', 'school_district'), follow('AL', 'Alabama', 'state'), follow('gone_0100009', null, null)]
    expect(labels({ state: 'AL', city: '', county: '', granularity: 'state' }, null, out)).toEqual([])
  })
  it('tells two towns of one name apart by their ids', () => {
    const twin = follow('testville_0100077', 'Testville')
    expect(myTowns(testville, testville, [twin]).map((t) => [t.id, t.active])).toEqual([['testville_0100077', false], ['testville_0100001', true]])
    expect(myTowns(saved('AL', 'Testville', 'testville_0100077'), testville, [twin]).map((t) => [t.id, t.active])).toEqual([['testville_0100077', true]])
  })
  it('never marks two towns active', () => {
    const twins = [follow('testville_0100077', 'Testville'), follow('testville_0100001', 'Testville')]
    expect(myTowns(saved('AL', 'Testville'), null, twins).filter((t) => t.active)).toHaveLength(1)
  })
  it('counts a merged city and county once, by its plain name', () => {
    expect(plainTownName('Testville (Metro Testville and Test County)')).toBe('Testville')
    expect(labels(saved('AL', 'Testville'), null, [follow('testville_0100001', 'Testville (Metro Testville and Test County)')])).toEqual(['Testville, AL*'])
  })
  it('is called My Town, and My Towns from two up', () => {
    expect([0, 1, 2, 5].map(myTownsLabel)).toEqual(['My Town', 'My Town', 'My Towns', 'My Towns'])
  })
})

// Owner, 2026-12-29 (#5628): "I am following only Tuscaloosa, it should show up under My Town".
describe('the one place My Town opens', () => {
  const state: LocationData = { state: 'AL', city: '', county: '', granularity: 'state' }
  const one = [follows[1]!, follows[2]!]
  it('is the selected town, else the account’s, else the only town followed; a whole state hides none of them', () => {
    expect(readerPlace(otherton, testville, follows)).toBe(otherton)
    expect(readerPlace(state, testville, follows)).toBe(testville)
    for (const saved of [state, null]) expect(readerPlace(saved, state, one)).toEqual(otherton)
  })
  it('is none of them when two towns are followed: the reader picks', () => {
    expect(readerPlace(state, null, follows)).toBe(state)
    expect(readerPlace(null, null, follows)).toBeNull()
  })
  it('is the town, not its county, when both are followed; and the county when only that is', () => {
    const county = follow('test_13125', 'Test County', 'county')
    expect(readerPlace(null, null, [county, ...one])).toEqual(otherton)
    expect(readerPlace(null, null, [county])).toEqual({ state: 'GA', county: 'Test County', city: '', granularity: 'county', jurisdiction_id: 'test_13125' })
  })
  it('is never a school district or a topic', () => {
    expect(readerPlace(null, null, [follow('test_public_schools_0100030', 'Test Public Schools', 'school_district'), follows[2]!])).toBeNull()
  })
})

describe('one town in two records', () => {
  it('is the same by id, else by state and name', () => {
    const a = ownTown(testville)
    expect(sameTown(a, { stateCode: 'AL', name: 'testville ' })).toBe(true)
    expect(sameTown(a, { ...a!, id: 'testville_0100077' })).toBe(false)
    expect(sameTown(a, { stateCode: 'GA', name: 'Testville' })).toBe(false)
    expect(sameTown(null, null)).toBe(false)
  })
  it('a saved county is a town, a whole state is not', () => {
    expect(ownTown({ state: 'AL', county: 'Test County', city: '' })).toEqual({ stateCode: 'AL', name: 'Test County' })
    expect(ownTown({ state: 'AL', county: '', city: '', granularity: 'state' })).toBeNull()
  })
})

describe('what is saved when a town is made active', () => {
  const account: LocationData = { ...saved('AL', 'Testville'), county: 'Test County', school_board: 'Test Board' }
  const town = (active: LocationData | null, acc: LocationData | null, fs: FollowItem[], label: string) => myTowns(active, acc, fs).find((t) => t.label === label)!
  it('the account’s town comes back with its county and school board', () => {
    const t = town(null, { ...account, jurisdiction_id: 'testville_0100001' }, follows, 'Testville, AL')
    expect(townToLocation(t, { ...account, jurisdiction_id: 'testville_0100001' })).toEqual({ ...account, jurisdiction_id: 'testville_0100001' })
    expect(townToLocation(town(null, account, follows, 'Testville, AL'), account)).toEqual(account)
  })
  it('a followed town is saved by its id, with its county when that is known; a county as a county', () => {
    expect(townToLocation(town(testville, account, follows, 'Otherton, GA'), account, 'Other County')).toEqual({ ...otherton, county: 'Other County' })
    const county = follow('test_01125', 'Test County', 'county')
    expect(townToLocation(town(testville, null, [county], 'Test County, AL'), null)).toEqual({ state: 'AL', county: 'Test County', city: '', granularity: 'county', jurisdiction_id: 'test_01125' })
  })
  it('a place’s record is saved as the kind it is, under the name it can be looked up by', () => {
    const place = { jurisdiction_id: 'testville_0100001', jurisdiction_type: 'city', name: 'Testville (Metro Testville)', state_code: 'AL', county_name: 'Test County' }
    expect(placeLocation(place)).toEqual({ state: 'AL', county: 'Test County', city: 'Testville', jurisdiction_id: 'testville_0100001' })
    expect(placeLocation({ ...place, jurisdiction_type: 'county', name: 'Test County' })).toEqual({ state: 'AL', county: 'Test County', city: '', granularity: 'county', jurisdiction_id: 'testville_0100001' })
    expect([placeLocation({ ...place, jurisdiction_type: 'school_district' }), placeLocation({ ...place, jurisdiction_type: 'state' }), placeLocation({ ...place, state_code: null })]).toEqual([null, null, null])
  })
})

it('opens another town on the same tab', () => {
  const to = (path: string) => sameTabPath(path, 'otherton_1300002')
  expect([to('/jurisdiction/testville_0100001'), to('/jurisdiction/testville_0100001/meetings'), to('/jurisdiction/x/unknown'), to('/this-week/testville_0100001/2026-12-21')]).toEqual([
    '/jurisdiction/otherton_1300002', '/jurisdiction/otherton_1300002/meetings', '/jurisdiction/otherton_1300002', '/this-week/otherton_1300002',
  ])
})
