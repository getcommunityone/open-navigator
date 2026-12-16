import { describe, expect, it } from 'vitest'
import { countyRecorded, coverageCase, coverageCaseLine, recordedAllPlaceable } from './coverageCase'
import { stanceMapKey, NO_RECORDINGS_LABEL, QUIET_LABEL } from '../components/home/StoryStatesMap'

describe('coverageCase (#1693)', () => {
  it('is came_up when the topic has meetings, whatever the coverage', () => {
    expect(coverageCase(3, null)).toBe('came_up')
    expect(coverageCase(1, 0)).toBe('came_up')
  })
  it('is quiet when we record meetings and none are on the topic', () => {
    expect(coverageCase(0, 120)).toBe('quiet')
    expect(coverageCase(undefined, 5)).toBe('quiet')
  })
  it('is none only when coverage is served and is zero', () => {
    expect(coverageCase(0, 0)).toBe('none')
  })
  it('is unknown, never none, when coverage is not served or not loaded', () => {
    expect(coverageCase(0, null)).toBe('unknown')
    expect(coverageCase(0, undefined)).toBe('unknown')
  })
})

describe('coverageCaseLine', () => {
  it('says how many meetings we record and that none mention the topic', () => {
    expect(coverageCaseLine('Utah', 'quiet', 1, 'a data center')).toBe('Utah: we record 1 meeting here; none mention a data center.')
    expect(coverageCaseLine('Utah', 'quiet', 1200, 'a data center')).toBe('Utah: we record 1,200 meetings here; none mention a data center.')
  })
  it('says there are no recordings', () => {
    expect(coverageCaseLine('Wyoming', 'none', 0, 'a data center')).toBe('Wyoming: no recordings from here yet.')
  })
  it('has no line for a place that came up or whose coverage is unknown', () => {
    expect(coverageCaseLine('Ohio', 'came_up', 9, 'x')).toBeNull()
    expect(coverageCaseLine('Ohio', 'unknown', null, 'x')).toBeNull()
  })
})

describe('the key entries', () => {
  it('has a quiet fill and an outline-only entry, apart', () => {
    expect(stanceMapKey.quiet()).toMatchObject({ key: 'quiet', label: QUIET_LABEL })
    expect(stanceMapKey.noRecordings()).toMatchObject({ key: 'no-recordings', label: NO_RECORDINGS_LABEL, shape: 'box' })
    expect(stanceMapKey.noRecordings().color).not.toBe(stanceMapKey.quiet().color)
  })
})

describe('countyRecorded (#1918)', () => {
  it('is unknown until recorded coverage is served, 0 for a county no recorded government falls in, else its count', () => {
    expect(countyRecorded(null, '01001')).toBeUndefined()
    const shares = new Map([['01001', { recorded: 40 }]])
    expect(countyRecorded(shares, '01001')).toBe(40)
    expect(countyRecorded(shares, '01005')).toBe(0)
    expect(coverageCase(0, countyRecorded(shares, '01005'))).toBe('none')
    expect(coverageCase(0, countyRecorded(null, '01005'))).toBe('unknown')
  })

  it('reads a county with no recorded count as unknown, not none', () => {
    expect(countyRecorded(new Map([['01001', { recorded: null }]]), '01001')).toBeUndefined()
  })

  it('draws "no recordings" only when every recorded government can be placed', () => {
    const r = (o: object) => ({ jurisdiction_type: 'city', geoid: '0100124', county_geoid: null, latitude: null, longitude: null, ...o })
    expect(recordedAllPlaceable(null)).toBe(false)
    expect(recordedAllPlaceable([r({ county_geoid: '01001' }), r({ latitude: 33, longitude: -86 }), r({ jurisdiction_type: 'county', geoid: '01003' })])).toBe(true)
    expect(recordedAllPlaceable([r({ county_geoid: '01001' }), r({})])).toBe(false)
  })
})
