import { describe, expect, it } from 'vitest'
import { buildingFactLines } from './siteDetails'

describe('buildingFactLines (#2815)', () => {
  it('rounds square feet and gives height in metres and feet', () => {
    expect(buildingFactLines(412_345, 21.4)).toEqual(['About 412,000 sq ft', 'About 21 m (70 ft) tall'])
    expect(buildingFactLines(48_760, null)).toEqual(['About 48,800 sq ft'])
  })
  it('shows nothing for a missing, zero or non-number value', () => {
    expect(buildingFactLines(null, undefined)).toEqual([])
    expect(buildingFactLines(0, Number.NaN)).toEqual([])
  })
})
