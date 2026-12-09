import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import MapMeetingKpis, { countyKpiCount, drilledKpis, nationalKpis } from './MapMeetingKpis'
import { countySumNote } from './HomeShapeMap'

const html = (k: ReturnType<typeof drilledKpis>) => renderToStaticMarkup(<MapMeetingKpis subject="data centers" kpis={k} />)
const values = (h: string) => [...h.matchAll(/data-kpi-value="">([^<]*)</g)].map((m) => m[1])
const byCounty = new Map([['01125', 12], ['01001', 3]])

describe('the national map title (#2716)', () => {
  const nat = (total: number | null, hoverName: string | null, hoverCount: number | null) => renderToStaticMarkup(<MapMeetingKpis subject="data centers" kpis={nationalKpis(total, hoverName, hoverCount)} />)
  it('shows the nation and the pointed-at state side by side, in the same markup as the drilled pair', () => {
    const h = nat(2493, 'North Carolina', 128)
    expect(values(h)).toEqual(['2,493', '128'])
    expect(h).toContain('meetings nationwide')
    expect(h).toContain('in North Carolina')
    expect(h).toMatch(/class="[^"]*flex-nowrap[^"]*" data-map-kpis=""/)
  })
  it('the hover changes the state, never the nation', () => {
    expect(values(nat(2493, 'Texas', 152))).toEqual(['2,493', '152'])
    expect(values(nat(2493, 'Ohio', 0))).toEqual(['2,493', '0'])
  })
  it('with nothing hovered, the second number is "—" and says to point at a state', () => {
    const h = nat(2493, null, null)
    expect(values(h)).toEqual(['2,493', '—'])
    expect(h).toContain('point at a state')
  })
  it('while the counts load, both are "—"', () => {
    expect(values(nat(null, null, null))).toEqual(['—', '—'])
  })
})

describe('the drilled map title (#2665)', () => {
  it('shows the state and the county side by side, each a large number with a short label', () => {
    const h = html(drilledKpis({ stateName: 'Alabama', stateCount: 89, countyName: 'Tuscaloosa County', countyCount: 12 }))
    expect(values(h)).toEqual(['89', '12'])
    expect(h).toContain('meetings in Alabama')
    expect(h).toContain('in Tuscaloosa County')
  })
  it('the hover changes the county, never the state', () => {
    const own = countyKpiCount(true, '01125', byCounty)
    const hovered = countyKpiCount(true, '01001', byCounty)
    expect(values(html(drilledKpis({ stateName: 'Alabama', stateCount: 89, countyName: 'Tuscaloosa County', countyCount: own })))).toEqual(['89', '12'])
    expect(values(html(drilledKpis({ stateName: 'Alabama', stateCount: 89, countyName: 'Autauga County', countyCount: hovered })))).toEqual(['89', '3'])
  })
  it('a county with no meetings is 0; one not loaded yet is "—"', () => {
    expect(countyKpiCount(true, '01999', byCounty)).toBe(0)
    expect(countyKpiCount(false, '01125', byCounty)).toBeNull()
    expect(values(html(drilledKpis({ stateName: 'Alabama', stateCount: 89, countyName: 'Tuscaloosa County', countyCount: null })))).toEqual(['89', '—'])
    expect(values(html(drilledKpis({ stateName: 'Alabama', stateCount: 89, countyName: 'Perry County', countyCount: 0 })))).toEqual(['89', '0'])
  })
  it('with no county hovered and no own county, the second number is "—" and says to point at one', () => {
    const h = html(drilledKpis({ stateName: 'Alabama', stateCount: 89, countyName: null, countyCount: countyKpiCount(true, null, byCounty) }))
    expect(values(h)).toEqual(['89', '—'])
    expect(h).toContain('point at one')
  })
  it('never wraps to a second row: the two numbers stay side by side, a long county label shortens (#2706)', () => {
    const h = html(drilledKpis({ stateName: 'Alabama', stateCount: 89, countyName: 'St. John the Baptist Parish County', countyCount: 4 }))
    expect(h).toMatch(/class="[^"]*flex-nowrap[^"]*" data-map-kpis=""/)
    expect(h).not.toContain('flex-wrap ')
    expect(h).toMatch(/class="[^"]*truncate[^"]*" data-kpi-label="">in St. John the Baptist Parish County<\/span>/)
  })
  it('says whether the counties add up to the state, or what the gap is', () => {
    expect(countySumNote('Alabama', 89, 89)).toContain('add up to Alabama')
    expect(countySumNote('Alabama', 89, 80)).toContain('9 of Alabama')
    expect(countySumNote('Alabama', 89, 95)).toContain('more than')
  })
})
