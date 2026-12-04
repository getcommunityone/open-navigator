import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import type { Dot, DotsSpec } from '../../utils/stanceGame'
import UnitMatrixChart from './UnitMatrixChart'

// Test-only wording: nothing here is served by the app.
const dots: Dot[] = ['a', 'b', 'c'].map((id) => ({ id, title: `Test record ${id}`, place: 'Testville', date: '2024', url: null }))
const spec: DotsSpec = {
  kind: 'dots',
  title: 'Test records',
  source: 'test',
  note: null,
  unit: 'record',
  groups: [{ key: 'g', label: 'Group', shown: dots.length, total: dots.length, share: null, heading: 'Group', dots }],
  drawn: dots.length,
  grandTotal: dots.length,
  perDot: 1,
  dotMeans: 'One square is one record',
}

describe('UnitMatrixChart: where a square is drawn (#1727)', () => {
  const html = renderToStaticMarkup(<UnitMatrixChart spec={spec} chartKey="sites" placeGrain="town" idBase="t" scopeLabel="Testland" />)
  const squares = html.match(/<rect[^>]*class="sc-sq[^>]*>/g) ?? []

  it('draws one square per record', () => {
    expect(squares).toHaveLength(dots.length)
  })
  it('places each square by a percentage of its own box', () => {
    for (const sq of squares) {
      expect(sq).toMatch(/style="[^"]*transform-box:fill-box/)
      expect(sq).toMatch(/style="[^"]*transform:translate\(-?[\d.]+%, ?-?[\d.]+%\)/)
    }
  })
  it('never places a square by a CSS pixel length: under the phone layout’s zoom Safari’s engine shrinks it twice', () => {
    for (const sq of squares) expect(sq).not.toMatch(/translate\([^)]*px/)
  })
  it('puts the second square one step to the right of the first, the same step as its size plus the gap', () => {
    const pct = squares.map((sq) => Number(sq.match(/transform:translate\((-?[\d.]+)%/)?.[1]))
    expect(pct[0]).toBe(0)
    // More than its own width (100%), less than two: squares sit side by side with a gap, never on each other.
    expect(pct[1]).toBeGreaterThan(100)
    expect(pct[1]).toBeLessThan(200)
  })
})
