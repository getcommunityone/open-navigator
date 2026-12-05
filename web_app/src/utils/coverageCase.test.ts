import { describe, expect, it } from 'vitest'
import { coverageCase, coverageCaseLine } from './coverageCase'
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
