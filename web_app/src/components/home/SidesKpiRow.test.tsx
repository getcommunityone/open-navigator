import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import SidesKpiRow from './SidesKpiRow'
import MapMeetingKpis, { nationalKpis } from './MapMeetingKpis'
import { sidesKpi, withQuestion } from './questionReads'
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
    expect(html).toContain('meetings whose records mention data centers nationwide')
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

describe('SidesKpiRow: the question and the bar (#3497)', () => {
  const Q = 'Approve the proposed location for a homeless shelter?'
  it('names the question on top and draws the two counts as a bar in the swatches\' colours', () => {
    const html = renderToStaticMarkup(<SidesKpiRow sides={withQuestion(k({ sf: 5, sa: 1 }), Q)} />)
    expect(html).toContain(`data-sides-question="" title="${Q}">${Q}<`)
    expect(html.indexOf('data-sides-question')).toBeLessThan(html.indexOf('Residents who took a side in Testland'))
    expect(html).toContain('data-sides-bar')
    expect(html).toMatch(new RegExp(`width:83\\.3%;background:${readingColor('for', false, false)}`))
    expect(html).toMatch(new RegExp(`width:16\\.7%;background:${readingColor('against', false, false)}`))
    // the bar sits after the counts, so the swatches above it are its key
    expect(html.indexOf('data-side="against"')).toBeLessThan(html.indexOf('data-sides-bar'))
  })
  it('no bar when no resident took a side, a count is missing, or nothing was read (no colour without data)', () => {
    expect(renderToStaticMarkup(<SidesKpiRow sides={k({ sf: 0, sa: 0, f: 1, a: 0, b: 0 })} />)).not.toContain('data-sides-bar')
    expect(renderToStaticMarkup(<SidesKpiRow sides={sidesKpi({ place: 'T', counts: { meetings_read: 9, public_for: 1 }, comparable: true, restrict: false })} />)).not.toContain('data-sides-bar')
    expect(renderToStaticMarkup(<SidesKpiRow sides={k({ read: 0 })} />)).not.toContain('data-sides-bar')
  })
  it('one side only fills the bar with that side', () => {
    const html = renderToStaticMarkup(<SidesKpiRow sides={k({ sf: 0, sa: 4 })} />)
    expect(html).not.toContain('data-bar="for"')
    expect(html).toMatch(/width:100\.0%/)
  })
  it('the no-side line keeps the question (#3400)', () => {
    const html = renderToStaticMarkup(<SidesKpiRow sides={withQuestion(k({ sf: 0, sa: 0, f: 0, a: 0, b: 0 }), Q)} />)
    expect(html).toContain('data-no-side=""')
    expect(html).toContain('data-sides-question')
    expect(html).not.toContain('data-sides-bar')
  })
  it('the votes and divergence rows keep their own heading: no question, no bar', () => {
    const cells = { ...k()!, heading: 'Official votes in Testland', cells: [{ key: 'passed', value: 3, label: 'passed', color: '#000' }] }
    expect(withQuestion(cells, Q)).toBe(cells)
    const html = renderToStaticMarkup(<SidesKpiRow sides={{ ...cells, question: Q }} />)
    expect(html).not.toContain('data-sides-question')
    expect(html).not.toContain('data-sides-bar')
  })
  it('reads the lower-case label as a question', () => {
    expect(withQuestion(k(), 'approve the proposed location for a homeless shelter')?.question).toBe('Approve the proposed location for a homeless shelter?')
    expect(withQuestion(k(), Q)?.question).toBe(Q)
  })
  it('no question label leaves the row as it was', () => {
    const row = k()
    expect(withQuestion(row, null)).toBe(row)
    expect(withQuestion(row, '  ')).toBe(row)
  })
})

// #4566 (release review v1.0.0-rc.1): the base and the unit sit beside the numbers, not only behind the ⓘ.
describe('SidesKpiRow says what the numbers count (#4566)', () => {
  it('names the meetings read and that a person at two meetings counts twice', () => {
    const html = renderToStaticMarkup(<SidesKpiRow sides={k({ read: 9 })} />)
    expect(html).toContain('data-sides-unit=""')
    expect(html).toContain('In 9 meetings we read. A person who spoke at two meetings counts twice.')
    expect(k({ read: 1 })!.meetingsRead).toBe(1)
    expect(renderToStaticMarkup(<SidesKpiRow sides={k({ read: 1 })} />)).toContain('In 1 meeting we read.')
  })
  it('has no unit line where nothing was read', () => {
    const html = renderToStaticMarkup(<SidesKpiRow sides={k({ place: 'Otherland', read: 0 })} />)
    expect(html).not.toContain('data-sides-unit')
    expect(k({ read: 0 })!.meetingsRead).toBeNull()
  })
})
