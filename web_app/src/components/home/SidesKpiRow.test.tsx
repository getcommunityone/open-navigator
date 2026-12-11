import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import SidesKpiRow from './SidesKpiRow'
import MapMeetingKpis, { nationalKpis } from './MapMeetingKpis'
import { sidesKpi } from './questionReads'
import { readingColor } from './readingKey'

// Test stand-ins, not warehouse figures.
const k = (o: { place?: string; read?: number; f?: number; a?: number; b?: number; comparable?: boolean; restrict?: boolean } = {}) =>
  sidesKpi({
    place: o.place ?? 'Testland',
    counts: { meetings_read: o.read ?? 9, public_for: o.f ?? 1, public_against: o.a ?? 2, public_both: o.b ?? 2 },
    comparable: o.comparable ?? true,
    restrict: o.restrict ?? false,
  })

describe('SidesKpiRow (#3179)', () => {
  it('names the place and shows for, against and both ways with the map swatches', () => {
    const html = renderToStaticMarkup(<SidesKpiRow sides={k()} />)
    expect(html).toContain('Meetings we read in Testland where the public spoke:')
    expect(html).toMatch(/data-side="for".*>1<.*for it/)
    expect(html).toMatch(/data-side="against".*>2<.*against it/)
    expect(html).toMatch(/data-side="both".*>2<.*both ways/)
    expect(html).toContain(`data-swatch="${readingColor('for', false, false)}"`)
    expect(html).toContain(`data-swatch="${readingColor('against', false, false)}"`)
  })

  it('switches with the scope: the hovered place replaces the label and the counts', () => {
    expect(renderToStaticMarkup(<SidesKpiRow sides={k({ place: 'Test County', f: 0, a: 1, b: 0 })} />)).toContain('Meetings we read in Test County where the public spoke:')
  })

  it('a place with no meeting read shows "—", never 0', () => {
    const html = renderToStaticMarkup(<SidesKpiRow sides={k({ place: 'Otherland', read: 0 })} />)
    expect(html).toContain('No meetings read in Otherland yet')
    expect(html).toContain('data-read="no"')
    expect(html.match(/—/g)?.length).toBe(3)
    expect(html).not.toMatch(/data-side-value="">0</)
    expect(html).not.toContain('data-swatch')
  })

  it('draws nothing under All questions or without reads', () => {
    expect(renderToStaticMarkup(<SidesKpiRow sides={k({ comparable: false })} />)).toBe('')
    expect(renderToStaticMarkup(<SidesKpiRow sides={null} />)).toBe('')
  })

  it('keeps the meeting counts above it unchanged', () => {
    const html = renderToStaticMarkup(<MapMeetingKpis kpis={nationalKpis(10, null, null)} subject="data centers" variant="column" />)
    expect(html).toContain('data centers meetings nationwide')
    expect(html).not.toContain('data-sides-kpi')
  })
})
