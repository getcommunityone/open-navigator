import { describe, expect, it } from 'vitest'
import { capacityLines, countyLine, formatSiteDate, isApproximate, outlineLine, sourcesLine, statusLine } from './siteDetails'

describe('site details', () => {
  it('shows nothing for unknown fields', () => {
    expect(countyLine(null)).toBeNull()
    expect(countyLine('  ')).toBeNull()
    expect(capacityLines(null, 0)).toEqual([])
    expect(sourcesLine(null)).toBeNull()
    expect(sourcesLine(0)).toBeNull()
    expect(isApproximate(null)).toBe(false)
    expect(statusLine(null, '2026-10-30')).toBeNull()
    expect(formatSiteDate('nope')).toBeNull()
  })
  it('words what is known', () => {
    expect(countyLine('King')).toBe('King County')
    expect(countyLine('King County')).toBe('King County')
    expect(statusLine('planned', '2026-10-30')).toBe('planned as of 30 Oct 2026')
    expect(statusLine('under_construction', null)).toBe('under construction')
    expect(capacityLines(120, null)).toEqual(['120 MW planned'])
    expect(capacityLines(120, 40)).toEqual(['40 MW operating', '120 MW planned'])
    expect(sourcesLine(2)).toBe('Reported by 2 sources')
    expect(sourcesLine(1)).toBe('Reported by 1 source')
    expect(isApproximate('approximate')).toBe(true)
    expect(isApproximate('exact')).toBe(false)
  })
  it('words the outline by status and match, never calling a planned site the data center', () => {
    expect(outlineLine('operating', 'contains_point', 0)).toBe('The building at this point')
    expect(outlineLine('operating', 'nearest_large', 39.6)).toBe('Nearest large building, 40 m from the reported point')
    for (const st of ['planned', 'under_construction', 'cancelled']) {
      expect(outlineLine(st, 'contains_point', 0)).toBe('The building on this spot today')
      expect(outlineLine(st, 'nearest_large', 39.6)).toBe('Nearest large building today, 40 m away')
    }
  })
})
