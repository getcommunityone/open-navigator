import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import MapMeetingKpis, { countyKpiCount, drilledKpis, kpiPlaceName, nationalKpis } from './MapMeetingKpis'
import { countySumNote } from './HomeShapeMap'

const html = (k: ReturnType<typeof drilledKpis>) => renderToStaticMarkup(<MapMeetingKpis subject="data centers" kpis={k} />)
const values = (h: string) => [...h.matchAll(/data-kpi-value=""[^>]*>([^<]*)</g)].map((m) => m[1])
/** #3495: the numbers a reader sees; a hint cell keeps its number's line invisible, so it isn't one. */
const shown = (h: string) => [...h.matchAll(/class="([^"]*)" data-kpi-value=""[^>]*>([^<]*)</g)].filter((m) => !/\binvisible\b/.test(m[1])).map((m) => m[2])
const byCounty = new Map([['01125', 12], ['01001', 3]])

describe('the national map title (#2716)', () => {
  const nat = (total: number | null, hoverName: string | null, hoverCount: number | null) => renderToStaticMarkup(<MapMeetingKpis subject="data centers" kpis={nationalKpis(total, hoverName, hoverCount)} />)
  it('shows the nation and the pointed-at state side by side, in the same markup as the drilled pair', () => {
    const h = nat(2493, 'North Carolina', 128)
    expect(values(h)).toEqual(['2,493', '128'])
    expect(h).toContain('meetings nationwide')
    expect(h).toContain('>meetings in North Carolina<')
    expect(h).toMatch(/class="[^"]*flex-nowrap[^"]*" data-map-kpis=""/)
  })
  it('the hover changes the state, never the nation', () => {
    expect(values(nat(2493, 'Texas', 152))).toEqual(['2,493', '152'])
    expect(values(nat(2493, 'Ohio', 0))).toEqual(['2,493', '0'])
  })
  it('with nothing hovered, the second cell is only a hint: no number, no dash (#3495)', () => {
    const h = nat(2493, null, null)
    expect(shown(h)).toEqual(['2,493'])
    expect(h).toContain('Point at a state to see its meetings')
    expect(h).toContain('text-stone-500')
    expect(nationalKpis(2493, null, null).words).toBe('2,493 meetings nationwide')
  })
  it('the second label says what it counts: "278 meetings in Iowa", not "278 in Iowa" (#3495)', () => {
    const k = nationalKpis(55679, 'Iowa', 278)
    expect(k.second.label).toBe('meetings in Iowa')
    expect(k.words).toBe('55,679 meetings nationwide, 278 meetings in Iowa')
    expect(shown(nat(55679, 'Iowa', 278))).toEqual(['55,679', '278'])
  })
  it('while the nation loads it is "—"; a pointed-at state still loading is "—", never a guess', () => {
    expect(shown(nat(null, null, null))).toEqual(['—'])
    expect(shown(nat(2493, 'Iowa', null))).toEqual(['2,493', '—'])
  })
})

describe('the drilled map title (#2665)', () => {
  it('shows the state and the county side by side, each a large number with a short label', () => {
    const h = html(drilledKpis({ stateName: 'Alabama', stateCount: 89, countyName: 'Tuscaloosa County', countyCount: 12 }))
    expect(values(h)).toEqual(['89', '12'])
    expect(h).toContain('meetings in Alabama')
    expect(h).toContain('>meetings in Tuscaloosa County<')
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
  it('with no county hovered and no own county, the second cell is only a hint (#3495)', () => {
    const h = html(drilledKpis({ stateName: 'Alabama', stateCount: 89, countyName: null, countyCount: countyKpiCount(true, null, byCounty) }))
    expect(shown(h)).toEqual(['89'])
    expect(h).toContain('Point at a county to see its meetings')
  })
  it('never wraps to a second row: the two numbers stay side by side, a long county label shortens (#2706)', () => {
    const h = html(drilledKpis({ stateName: 'Alabama', stateCount: 89, countyName: 'St. John the Baptist Parish County', countyCount: 4 }))
    expect(h).toMatch(/class="[^"]*flex-nowrap[^"]*" data-map-kpis=""/)
    expect(h).not.toContain('flex-wrap ')
    expect(h).toMatch(/class="[^"]*truncate[^"]*" data-kpi-label="">meetings in St. John the Baptist Parish County<\/span>/)
  })
  it('says whether the counties add up to the state, or what the gap is', () => {
    expect(countySumNote('Alabama', 89, 89)).toContain('add up to Alabama')
    expect(countySumNote('Alabama', 89, 80)).toContain('9 of Alabama')
    expect(countySumNote('Alabama', 89, 95)).toContain('more than')
  })
})

describe('the county name (#2917)', () => {
  it('a county is named alone; the state is already in the first number', () => {
    expect(kpiPlaceName('county', 'Halifax County', 'North Carolina')).toBe('Halifax County')
    expect(kpiPlaceName('state', null, 'North Carolina')).toBe('North Carolina')
  })
})

describe('the first number names the topic (#2961)', () => {
  it('says "meetings on health care in Virginia", not just "meetings in Virginia" (#2961, #3481)', () => {
    const h = renderToStaticMarkup(<MapMeetingKpis subject="health care" kpis={drilledKpis({ stateName: 'Virginia', stateCount: 50, countyName: null, countyCount: null })} />)
    expect(h).toContain('meetings on health care in Virginia')
    expect(renderToStaticMarkup(<MapMeetingKpis subject="health care" kpis={nationalKpis(900, null, null)} />)).toContain('meetings on health care nationwide')
  })
})

describe('the counts at the top of the left panel (#3107)', () => {
  const col = (k: ReturnType<typeof drilledKpis>) => renderToStaticMarkup(<MapMeetingKpis subject="data centers" kpis={k} variant="column" />)
  it('the drilled pair sits in a two-column grid, like the rows under it, the same numbers as the strip (#3481)', () => {
    const k = drilledKpis({ stateName: 'Alabama', stateCount: 107, countyName: 'Lauderdale County', countyCount: 0 })
    const h = col(k)
    expect(h).toContain('data-map-kpis="column"')
    expect(h).toContain('grid-cols-2')
    expect(values(h)).toEqual(['107', '0'])
    expect(values(h)).toEqual(values(html(k)))
    expect(h).toContain('meetings whose records mention data centers in Alabama')
  })
  it('each label holds two lines, so a hover never changes the height and nothing under it moves', () => {
    const h = col(drilledKpis({ stateName: 'Alabama', stateCount: 107, countyName: 'A Very Long Named County Somewhere', countyCount: 3 }))
    expect((h.match(/line-clamp-2 min-h-\[2\.5em\]/g) ?? []).length).toBe(2)
  })
  it('national: the nation, and a hint to point at a state until one is pointed at', () => {
    const h = renderToStaticMarkup(<MapMeetingKpis subject="data centers" kpis={nationalKpis(7978, null, null)} variant="column" />)
    expect(shown(h)).toEqual(['7,978'])
    expect(h).toContain('Point at a state to see its meetings')
    // #3107: the hint keeps the number's line, so the panel's height holds when a state is pointed at.
    expect(values(h)).toEqual(['7,978', '—'])
  })
})
