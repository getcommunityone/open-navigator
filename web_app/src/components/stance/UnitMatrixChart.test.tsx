import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { isRecordDot, type Dot, type DotsSpec } from '../../utils/stanceGame'
import UnitMatrixChart from './UnitMatrixChart'

// Test-only wording: nothing here is served by the app.
const dot = (extra: Partial<Dot> = {}): Dot => ({ id: '1', title: 'Test Site', place: 'Testville', date: '2024', url: 'https://example.test/s', ...extra })
const spec = (dots: Dot[]): DotsSpec => ({
  kind: 'dots',
  title: 'Test sites',
  source: 'test',
  note: null,
  unit: 'data center site',
  groups: [{ key: 'operating', label: 'Operating', shown: dots.length, total: dots.length, share: null, heading: 'Operating', dots }],
  drawn: dots.length,
  grandTotal: dots.length,
  perDot: 1,
  dotMeans: 'One square is one site',
})
const render = (dots: Dot[]) => renderToStaticMarkup(<UnitMatrixChart spec={spec(dots)} chartKey="sites" placeGrain="town" idBase="t" scopeLabel="Testland" />)

describe('UnitMatrixChart record squares (#1700)', () => {
  it('treats a dot with a source and no video as a record dot', () => {
    expect(isRecordDot(dot({ source: { name: 'A', url: null } }))).toBe(true)
    expect(isRecordDot(dot({ source: { name: 'A', url: null }, video: { videoId: 'v', start: null } }))).toBe(false)
    expect(isRecordDot(dot())).toBe(false)
  })
  it('says a record dot opens its record, and the hint says so', () => {
    const html = render([dot({ source: { name: 'Epoch AI', url: 'https://epoch.ai/x' } })])
    expect(html).toContain('(opens its record)')
    expect(html).not.toContain('(opens the source)')
    expect(html).toContain('Tap a square to see its record.')
  })
  it('keeps today\'s words for a square that only has a url', () => {
    const html = render([dot()])
    expect(html).toContain('(opens the source)')
    expect(html).toContain('Tap a square to open it.')
  })
  it('draws no record overlay until a square is activated', () => {
    expect(render([dot({ source: { name: 'Epoch AI', url: null } })])).not.toContain('dc-tl-card-wrap')
  })
})
