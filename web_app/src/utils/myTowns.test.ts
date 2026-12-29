// Every place here is a test stand-in.
import { describe, expect, it } from 'vitest'
import type { FollowItem } from '../lib/follows'
import { isTownId, myTowns, myTownsLabel, ownTown, placeLocation, sameTown } from './myTowns'
import { sameTabPath } from './townPaths'

const follow = (target_id: string, label: string | null, target_type: FollowItem['target_type'] = 'place'): FollowItem => ({ target_type, target_id, label, url: null, created_at: null, notify: true })
const testville = { stateCode: 'AL', name: 'Testville', id: 'testville_0100001' }
const otherton = { stateCode: 'GA', name: 'Otherton', id: 'otherton_1300002' }
// As the API sends them: the newest follow first.
const follows = [follow('farside_2500003', 'Farside'), follow('otherton_1300002', 'Otherton'), follow('zoning', 'Zoning', 'topic')]

describe('the reader’s towns (#5524)', () => {
  it('lists the account’s town, the places followed and the active town, each once, with its state', () => {
    expect(myTowns(testville, testville, follows)).toEqual([
      { id: 'testville_0100001', name: 'Testville, AL', active: true },
      { id: 'otherton_1300002', name: 'Otherton, GA', active: false },
      { id: 'farside_2500003', name: 'Farside, MA', active: false },
    ])
    expect(myTowns({ stateCode: 'TX', name: 'Visitville', id: 'visitville_4800004' }, null, [follows[1]!]).map((t) => t.name)).toEqual(['Otherton, GA', 'Visitville, TX'])
  })
  it('keeps the account’s town and the order when another town is made active', () => {
    const ids = (active: typeof testville) => myTowns(active, testville, follows).map((t) => t.id)
    expect(ids(otherton)).toEqual(ids(testville))
    expect(myTowns(otherton, testville, follows).filter((t) => t.active).map((t) => t.name)).toEqual(['Otherton, GA'])
  })
  it('leaves out a school district, a state, a place we no longer serve and a town with no record', () => {
    expect(myTowns({ stateCode: 'AL', name: 'Nowhere' }, null, [follow('test_school_district_0102370', 'Test School District'), follow('AL', 'Alabama'), follow('gone_0100009', null)])).toEqual([])
    expect(['testville_0100001', '01125', 'testville_2501748955', 'AL', 'a_school_district_0102370', 'zoning'].map(isTownId)).toEqual([true, true, true, false, false, false])
  })
  it('is called My Town, and My Towns from two up', () => {
    expect([0, 1, 2, 5].map(myTownsLabel)).toEqual(['My Town', 'My Town', 'My Towns', 'My Towns'])
  })
})

describe('one town in two records', () => {
  it('is the same by id, else by state and name', () => {
    expect(sameTown(testville, { stateCode: 'al'.toUpperCase(), name: 'testville ' })).toBe(true)
    expect(sameTown(testville, { ...testville, id: 'testville_0100077' })).toBe(false)
    expect(sameTown(testville, { stateCode: 'GA', name: 'Testville' })).toBe(false)
    expect(sameTown(null, null)).toBe(false)
  })
  it('a saved county is a town, a whole state is not', () => {
    expect(ownTown({ state: 'AL', county: 'Test County', city: '' })).toEqual({ stateCode: 'AL', name: 'Test County' })
    expect(ownTown({ state: 'AL', county: '', city: '', granularity: 'state' })).toBeNull()
  })
})

it('saves a place as the kind it is', () => {
  const place = { jurisdiction_id: 'testville_0100001', jurisdiction_type: 'city', name: 'Testville', state_code: 'AL', county_name: 'Test County' }
  expect(placeLocation(place)).toEqual({ state: 'AL', county: 'Test County', city: 'Testville', jurisdiction_id: 'testville_0100001' })
  expect(placeLocation({ ...place, jurisdiction_type: 'county', name: 'Test County' })).toEqual({ state: 'AL', county: 'Test County', city: '', granularity: 'county', jurisdiction_id: 'testville_0100001' })
  expect([placeLocation({ ...place, jurisdiction_type: 'school_district' }), placeLocation({ ...place, jurisdiction_type: 'state' }), placeLocation({ ...place, state_code: null })]).toEqual([null, null, null])
})

it('opens another town on the same tab', () => {
  const to = (path: string) => sameTabPath(path, 'otherton_1300002')
  expect([to('/jurisdiction/testville_0100001'), to('/jurisdiction/testville_0100001/meetings'), to('/jurisdiction/x/unknown'), to('/this-week/testville_0100001/2026-12-21')]).toEqual([
    '/jurisdiction/otherton_1300002', '/jurisdiction/otherton_1300002/meetings', '/jurisdiction/otherton_1300002', '/this-week/otherton_1300002',
  ])
})
