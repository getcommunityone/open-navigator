import { describe, expect, it } from 'vitest'
import { OSM_OUTLINE_CREDIT, OUTLINE_CREDIT, addressCreditLine, capacityLines, countyLine, formatSiteDate, isApproximate, outlineCreditLine, outlineLine, siteAddressLine, sourcesLine, statusLine } from './siteDetails'
import { sitePopupHtml } from './clusterMapMath'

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
      expect(outlineLine(st, 'nearest', 42.4)).toBe('Nearest mapped building today, 42 m away')
      expect(outlineLine(st, 'nearest', null)).toBe('Nearest mapped building today')
    }
    expect(outlineLine('operating', 'nearest', 42.4)).toBe('Nearest mapped building, 42 m from the reported point')
    expect(outlineLine('operating', 'nearest', null)).toBe('Nearest mapped building to the reported point')
  })
  it('credits OpenStreetMap for ODbL outlines and USA Structures otherwise (#2642)', () => {
    expect(outlineCreditLine('© OpenStreetMap contributors', 'ODbL')).toBe(OSM_OUTLINE_CREDIT)
    expect(outlineCreditLine(null, 'ODbL')).toBe(OSM_OUTLINE_CREDIT)
    expect(outlineCreditLine('USA Structures: ORNL and FEMA', 'CC BY 4.0')).toBe(OUTLINE_CREDIT)
    expect(outlineCreditLine(null, null)).toBe(OUTLINE_CREDIT)
  })
})

// #3482: an address looked up from a site's point reads "Near ..."; a source's own address shows as is.
describe('site address line (#3482)', () => {
  it('says "Near" for a looked-up address and nothing extra for a source\'s own', () => {
    expect(siteAddressLine('Industrial Avenue, Janesville', true)).toBe('Near Industrial Avenue, Janesville')
    expect(siteAddressLine('2400 Data Way, Hoover, AL', false)).toBe('2400 Data Way, Hoover, AL')
    expect(siteAddressLine('2400 Data Way, Hoover, AL', null)).toBe('2400 Data Way, Hoover, AL')
    expect(siteAddressLine('  ', true)).toBeNull()
    expect(siteAddressLine(null, true)).toBeNull()
  })
  it('credits OpenStreetMap or USA Structures for a looked-up address, nothing for a source\'s own', () => {
    expect(addressCreditLine('nominatim_reverse')).toContain('© OpenStreetMap contributors')
    expect(addressCreditLine('usa_structures_building')).toContain('USA Structures')
    expect(addressCreditLine('source')).toBeNull()
    expect(addressCreditLine(null)).toBeNull()
  })
  it('the map popup says "Near" without repeating the city, and keeps a source\'s own address with its city', () => {
    const base = { name: 'Site', operator: null, status: null, city: 'Janesville', stateCode: 'WI', sourceName: null, sourceUrl: null }
    const near = sitePopupHtml({ ...base, address: 'Industrial Avenue, Janesville', addressApproximate: true, addressSource: 'nominatim_reverse' })
    expect(near).toContain('Near Industrial Avenue, Janesville, WI')
    expect(near).not.toContain('Janesville, Janesville')
    expect(near).toContain('© OpenStreetMap contributors')
    const own = sitePopupHtml({ ...base, address: '1 Data Way', addressApproximate: false, addressSource: 'source' })
    expect(own).toContain('1 Data Way, Janesville, WI')
    expect(own).not.toContain('Near')
    expect(own).not.toContain('OpenStreetMap')
  })
})
