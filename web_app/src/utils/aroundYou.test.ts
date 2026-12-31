// The words and picks of "What is around you" (#5864). Every number and name here is a test stand-in.
import { describe, expect, it } from 'vitest'
import { GROUPS, areaWords, cardWords, counted, groupDetail, headline, nameCase, rowsOf, groupsAt, itemDetail, itemName, linePoints, mapNote, noneWords, placed, sinceChoices, type MyBlock, type MyBlockItem, type MyBlockLevel } from './aroundYou'

const group = (id: string) => GROUPS.find((x) => x.id === id)!
const level = (over: Partial<MyBlockLevel> = {}): MyBlockLevel => ({ level: 'place', counts: {}, known_by_town_only: {}, parking_areas_with_spaces: 0, ...over }) as MyBlockLevel
const item = (over: Partial<MyBlockItem> = {}): MyBlockItem => ({ kind: 'parking', id: 'x', latitude: 1, longitude: 2, ...over }) as MyBlockItem

describe('what is around the reader', () => {
  it('has every kind the route answers in one group, once', () => {
    const kinds = GROUPS.flatMap((x) => x.kinds)
    expect(new Set(kinds).size).toBe(kinds.length)
    expect(kinds).toHaveLength(19)
    expect(new Set(GROUPS.map((x) => x.color)).size).toBe(GROUPS.length)
  })

  it('tells none from not read and from known only further out', () => {
    const at = level({ level: 'block_group', counts: { camera: 2, food: 0, park: 1, playground: 1, dog_park: 0, nature_reserve: 0, sports_field: 0 } })
    const got = groupsAt({ levels: [at], unavailable: ['parking'], wider_only: ['nonprofit'] } as MyBlock, at)
    expect(got.here.map((x) => [x.group.id, x.count])).toEqual([['cameras', 2], ['parks', 2]])
    expect(got.none.map((x) => x.id)).toEqual(['food'])
    expect(got.widerOnly.map((x) => x.id)).toEqual(['nonprofits'])
    expect(got.unread.map((x) => x.id)).toEqual(['parking'])
    expect(noneWords(got.none, areaWords('block_group'))).toBe('None on record in your neighborhood: food help.')
  })

  it('gives the parking spaces the map records, and never an estimate', () => {
    expect(groupDetail(group('parking'), level({ parking_spaces: 1410, parking_areas_with_spaces: 6 }))).toBe('1,410 spaces in the 6 areas where the map has the number.')
    expect(groupDetail(group('parking'), level({ parking_spaces: null }))).toBe('The map has no number of spaces for any of them.')
  })

  it('gives bike paths in miles, not in pieces, and what a mixed group is made of', () => {
    const biking = level({ bike_miles: 4.2, counts: { bike_path: 3, bike_parking: 1 } })
    expect(cardWords(group('biking'), 4, biking)).toEqual({ number: '4.2', label: 'Miles of bike paths and lanes' })
    expect(headline(group('biking'), 4, biking, 'in Testville')).toBe('4.2 miles of bike paths and lanes in Testville')
    expect(groupDetail(group('biking'), biking)).toBe('And 1 bike rack.')
    const racks = level({ bike_miles: null, counts: { bike_parking: 2 } })
    expect(headline(group('biking'), 2, racks, 'in Testville')).toBe('2 bike paths, lanes and racks in Testville')
    expect(groupDetail(group('parks'), level({ counts: { park: 1, playground: 2 } }))).toBe('1 park · 2 playgrounds')
    expect(groupDetail(group('cameras'), level({ counts: { camera: 2 } }))).toBeNull()
  })

  it('joins the pieces of one street into one row, and keeps two lots with no name apart', () => {
    const lane = (id: string, name: string) => item({ kind: 'bike_lane', id, name })
    expect(rowsOf([lane('a', '7th Avenue'), lane('b', '7th Avenue'), lane('c', 'Test Street')], group('biking')).map((r) => [r.name, r.detail])).toEqual([['7th Avenue', 'Bike lane · 2 stretches'], ['Test Street', 'Bike lane']])
    expect(rowsOf([item({ id: 'a' }), item({ id: 'b' })], group('parking'))).toHaveLength(2)
  })

  it('writes a name kept in capitals as it is usually written, and leaves the rest alone', () => {
    expect(nameCase('FRIENDS OF THE TEST PARK INC')).toBe('Friends of the Test Park Inc')
    expect(nameCase('YMCA OF TESTVILLE')).toBe('YMCA of Testville')
    expect(nameCase('McTest House')).toBe('McTest House')
    expect(nameCase('I-359')).toBe('I-359')
    expect(itemName(item({ kind: 'crash', name: 'MU-TEST BLVD' }))).toBe('Test Blvd')
  })

  it('says what the map leaves out', () => {
    expect(mapNote(group('nonprofits'), level(), 9, [])).toContain('not on the map')
    expect(mapNote(group('food'), level({ known_by_town_only: { food: 1 } }), 1, [item({ kind: 'food' })])).toBe('1 is known only by ZIP code or town, so it has no spot on the map.')
    expect(mapNote(group('parking'), level(), 623, Array.from({ length: 100 }, () => item()))).toContain('the first 100 of 623')
    expect(mapNote(group('parking'), level(), 1, [item()])).toBeNull()
  })

  it('counts time back from the newest crash on record, not from today', () => {
    expect(sinceChoices('2024-12-01').map((x) => [x.label, x.since])).toEqual([['All years we have', null], ['2022 to 2024', '2022-01-01'], ['2024 only', '2024-01-01']])
    expect(sinceChoices(undefined)).toEqual([])
  })

  it('names a place with no name by its kind, and says the kind once', () => {
    expect(itemName(item())).toBe('Parking area')
    expect(itemDetail(item({ parking_spaces: 40, detail: 'multi-storey · by permit' }))).toBe('40 spaces · parking deck · by permit')
    expect(itemDetail(item({ kind: 'data_center', name: 'Test Site', detail: 'under_construction' }), false)).toBe('Under construction')
    expect(itemDetail(item({ kind: 'park', name: 'Test Park' }))).toBe('Park')
    expect(itemDetail(item({ kind: 'crash', day: '2024-12-01' }))).toBe('December 2024')
    expect(counted(1, group('cameras'))).toBe('1 license plate camera')
  })

  it('draws a line as latitude then longitude, and leaves a place with no point off the map', () => {
    expect(linePoints('{"type":"LineString","coordinates":[[-87.5,33.2],[-87.6,33.3]]}')).toEqual([[[33.2, -87.5], [33.3, -87.6]]])
    expect(linePoints('not a line')).toEqual([])
    expect(placed([item(), item({ latitude: null, longitude: null })])).toHaveLength(1)
  })
})
