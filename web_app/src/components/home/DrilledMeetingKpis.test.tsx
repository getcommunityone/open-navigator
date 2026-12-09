import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import DrilledMeetingKpis, { countyKpiCount } from './DrilledMeetingKpis'
import { countySumNote } from './HomeShapeMap'

const html = (k: Parameters<typeof DrilledMeetingKpis>[0]['kpis']) => renderToStaticMarkup(<DrilledMeetingKpis subject="data centers" kpis={k} />)
const values = (h: string) => [...h.matchAll(/data-kpi-value="">([^<]*)</g)].map((m) => m[1])
const byCounty = new Map([['01125', 12], ['01001', 3]])

describe('the drilled map title (#2665)', () => {
  it('shows the state and the county side by side, each a large number with a short label', () => {
    const h = html({ stateName: 'Alabama', stateCount: 89, countyName: 'Tuscaloosa County', countyCount: 12 })
    expect(values(h)).toEqual(['89', '12'])
    expect(h).toContain('meetings in Alabama')
    expect(h).toContain('in Tuscaloosa County')
  })
  it('the hover changes the county, never the state', () => {
    const own = countyKpiCount(true, '01125', byCounty)
    const hovered = countyKpiCount(true, '01001', byCounty)
    expect(values(html({ stateName: 'Alabama', stateCount: 89, countyName: 'Tuscaloosa County', countyCount: own }))).toEqual(['89', '12'])
    expect(values(html({ stateName: 'Alabama', stateCount: 89, countyName: 'Autauga County', countyCount: hovered }))).toEqual(['89', '3'])
  })
  it('a county with no meetings is 0; one not loaded yet is "—"', () => {
    expect(countyKpiCount(true, '01999', byCounty)).toBe(0)
    expect(countyKpiCount(false, '01125', byCounty)).toBeNull()
    expect(values(html({ stateName: 'Alabama', stateCount: 89, countyName: 'Tuscaloosa County', countyCount: null }))).toEqual(['89', '—'])
    expect(values(html({ stateName: 'Alabama', stateCount: 89, countyName: 'Perry County', countyCount: 0 }))).toEqual(['89', '0'])
  })
  it('with no county hovered and no own county, the second number is "—" and says to point at one', () => {
    const h = html({ stateName: 'Alabama', stateCount: 89, countyName: null, countyCount: countyKpiCount(true, null, byCounty) })
    expect(values(h)).toEqual(['89', '—'])
    expect(h).toContain('point at one')
  })
  it('never wraps to a second row: the two numbers stay side by side, a long county label shortens (#2706)', () => {
    const h = html({ stateName: 'Alabama', stateCount: 89, countyName: 'St. John the Baptist Parish County', countyCount: 4 })
    expect(h).toMatch(/class="[^"]*flex-nowrap[^"]*" data-drilled-kpis=""/)
    expect(h).not.toContain('flex-wrap ')
    expect(h).toMatch(/class="[^"]*truncate[^"]*" data-kpi-label="">in St. John the Baptist Parish County<\/span>/)
  })
  it('says whether the counties add up to the state, or what the gap is', () => {
    expect(countySumNote('Alabama', 89, 89)).toContain('add up to Alabama')
    expect(countySumNote('Alabama', 89, 80)).toContain('9 of Alabama')
    expect(countySumNote('Alabama', 89, 95)).toContain('more than')
  })
})
