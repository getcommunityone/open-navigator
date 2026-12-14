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
  it('shows residents who took a side; the meetings for / against / both are in the ⓘ, not a second row (#3353, #3481)', () => {
    const html = renderToStaticMarkup(<SidesKpiRow sides={k()} />)
    expect(html).toContain('Residents who took a side in Testland')
    expect(html).toMatch(/data-side="for".*>10<.*>for</)
    expect(html).toMatch(/data-side="against".*>48<.*>against</)
    expect(html.indexOf('data-side="for"')).toBeLessThan(html.indexOf('data-side="against"'))
    expect(html).not.toContain('data-meetings-kpi')
    expect(html).not.toContain('>Meetings<')
    expect(html).not.toContain('where the public spoke')
    expect(html).toContain(`data-swatch="${readingColor('for', false, false)}"`)
    expect(html).toContain(`data-swatch="${readingColor('against', false, false)}"`)
    const s = k()!
    expect(s.basis).toContain('once per meeting')
    expect(s.basis).toContain('by the sides its residents took')
    expect(s.basis).toContain('against it in 2 meetings')
  })

  it('a place with nothing read draws no meetings row either (#3481)', () => {
    const html = renderToStaticMarkup(<SidesKpiRow sides={sidesKpi({ place: 'Otherland', counts: { meetings_read: 0 }, comparable: true, restrict: false })} />)
    expect(html).not.toContain('data-meeting-value')
  })

  it('names the two sides in the question\'s words when it has them (#3346), colours unchanged', () => {
    const sides = sidesKpi({ place: 'Testland', counts: { meetings_read: 9, public_for: 6, public_against: 2, public_speakers_for: 6, public_speakers_against: 2 }, comparable: true, restrict: false, sideWords: { for: 'Wants it here', against: 'Not here' } })
    const html = renderToStaticMarkup(<SidesKpiRow sides={sides} />)
    expect(html).toMatch(/data-side="against".*>2<.*not here/)
    // #3481: the side's words read as a phrase after a count of people: "6 want it here".
    expect(html).toMatch(/data-side="for".*>6<.*want it here/)
    expect(html).toContain(`data-swatch="${readingColor('for', false, false)}"`)
  })

  it('a missing speaker count shows "—", never a made-up 0', () => {
    const html = renderToStaticMarkup(<SidesKpiRow sides={sidesKpi({ place: 'Testland', counts: { meetings_read: 9, public_for: 1 }, comparable: true, restrict: false })} />)
    expect(html.match(/data-side-value="">—</g)?.length).toBe(2)
    expect(html).not.toMatch(/data-side-value="">0</)
  })

  it('switches with the scope: the hovered place replaces the label and the counts', () => {
    expect(renderToStaticMarkup(<SidesKpiRow sides={k({ place: 'Test County', f: 0, a: 1, b: 0 })} />)).toContain('Residents who took a side in Test County')
  })

  it('a place with no meeting read shows "—", never 0', () => {
    const html = renderToStaticMarkup(<SidesKpiRow sides={k({ place: 'Otherland', read: 0 })} />)
    expect(html).toContain('No meetings read in Otherland yet')
    expect(html).toContain('data-read="no"')
    expect(html.match(/data-side-value="">—</g)?.length).toBe(2)
    expect(html).not.toMatch(/data-side-value="">0</)
    expect(html).not.toContain('data-swatch')
  })

  it('draws nothing under All questions or without reads', () => {
    expect(renderToStaticMarkup(<SidesKpiRow sides={k({ comparable: false })} />)).toBe('')
    expect(renderToStaticMarkup(<SidesKpiRow sides={null} />)).toBe('')
  })

  it('keeps the meeting counts above it unchanged', () => {
    const html = renderToStaticMarkup(<MapMeetingKpis kpis={nationalKpis(10, null, null)} subject="data centers" variant="column" />)
    expect(html).toContain('meetings on data centers nationwide')
    expect(html).not.toContain('data-sides-kpi')
  })

  it('with no resident side in scope is one plain line, never a row of zeros (#3400)', () => {
    const html = renderToStaticMarkup(<SidesKpiRow sides={k({ f: 0, a: 0, b: 0, sf: 0, sa: 0 })} />)
    expect(html).toContain('Residents took no side on this topic in the meetings we read here.')
    expect(html).not.toContain('data-side=')
    expect(html).not.toContain('data-meetings-kpi')
    expect(html).not.toContain('data-swatch')
    expect(html).toContain('data-sides-info')
  })

  it('keeps the counts row where a resident took a side (#3400)', () => {
    const html = renderToStaticMarkup(<SidesKpiRow sides={k()} />)
    expect(html).not.toContain('took no side')
  })
})

describe('peopleSideLabel (#3481)', () => {
  it('reads as a phrase after a count of people', async () => {
    const { peopleSideLabel } = await import('./questionReads')
    expect(peopleSideLabel('Wants the project')).toBe('want the project')
    expect(peopleSideLabel('Supports the tax break')).toBe('support the tax break')
    expect(peopleSideLabel('Against the project')).toBe('against the project')
    expect(peopleSideLabel('Approve the permit')).toBe('approve the permit')
    expect(peopleSideLabel('for')).toBe('for')
  })
})
