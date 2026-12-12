import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import SidesKpiRow from './SidesKpiRow'
import MapMeetingKpis, { nationalKpis } from './MapMeetingKpis'
import { sidesKpi } from './questionReads'
import { readingColor } from './readingKey'

// Test stand-ins, not warehouse figures.
const k = (o: { sf?: number; sa?: number; place?: string; read?: number; f?: number; a?: number; b?: number; comparable?: boolean; restrict?: boolean } = {}) =>
  sidesKpi({
    place: o.place ?? 'Testland',
    counts: { meetings_read: o.read ?? 9, public_for: o.f ?? 1, public_against: o.a ?? 2, public_both: o.b ?? 2, ...(o.sf === undefined && o.sa === undefined ? { public_speakers_for: 10, public_speakers_against: 48 } : { public_speakers_for: o.sf, public_speakers_against: o.sa }) },
    comparable: o.comparable ?? true,
    restrict: o.restrict ?? false,
  })

describe('SidesKpiRow (#3179)', () => {
  it('counts people who spoke, with the map swatches, and keeps the meeting counts behind the i', () => {
    const html = renderToStaticMarkup(<SidesKpiRow sides={k()} />)
    expect(html).toContain('People who spoke at meetings we read in Testland:')
    expect(html).toMatch(/data-side="against".*>48<.*spoke against/)
    expect(html).toMatch(/data-side="for".*>10<.*spoke for/)
    expect(html).not.toContain('both ways</span>')
    expect(html).not.toContain('against it</span>')
    expect(html).toContain(`data-swatch="${readingColor('for', false, false)}"`)
    expect(html).toContain(`data-swatch="${readingColor('against', false, false)}"`)
    const s = k()!
    expect(s.basis).toContain('counts twice')
    expect(s.basis).toContain('against it in 2 meetings')
    expect(s.basis).toContain("map's colours come from those meetings")
  })

  it('names the two sides in the question\'s words when it has them (#3346), colours unchanged', () => {
    const sides = sidesKpi({ place: 'Testland', counts: { meetings_read: 9, public_for: 6, public_against: 2, public_speakers_for: 6, public_speakers_against: 2 }, comparable: true, restrict: false, sideWords: { for: 'Wants it here', against: 'Not here' } })
    const html = renderToStaticMarkup(<SidesKpiRow sides={sides} />)
    expect(html).toMatch(/data-side="against".*>2<.*Not here/)
    expect(html).toMatch(/data-side="for".*>6<.*Wants it here/)
    expect(html).not.toContain('spoke against')
    expect(html).toContain(`data-swatch="${readingColor('for', false, false)}"`)
  })

  it('a missing speaker count shows "—", never a made-up 0', () => {
    const html = renderToStaticMarkup(<SidesKpiRow sides={sidesKpi({ place: 'Testland', counts: { meetings_read: 9, public_for: 1 }, comparable: true, restrict: false })} />)
    expect(html.match(/—/g)?.length).toBe(2)
    expect(html).not.toMatch(/data-side-value="">0</)
  })

  it('switches with the scope: the hovered place replaces the label and the counts', () => {
    expect(renderToStaticMarkup(<SidesKpiRow sides={k({ place: 'Test County', f: 0, a: 1, b: 0 })} />)).toContain('People who spoke at meetings we read in Test County:')
  })

  it('a place with no meeting read shows "—", never 0', () => {
    const html = renderToStaticMarkup(<SidesKpiRow sides={k({ place: 'Otherland', read: 0 })} />)
    expect(html).toContain('No meetings read in Otherland yet')
    expect(html).toContain('data-read="no"')
    expect(html.match(/—/g)?.length).toBe(2)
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
