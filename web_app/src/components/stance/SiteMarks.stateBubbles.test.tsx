import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import SiteMarks, { StateSiteBubbles } from './SiteMarks'
import { CLUSTER_FILL } from './siteMarkers'

// #2801: a national state circle and a drilled cluster circle are drawn the same way: solid navy (#3101), a white ring, a shadow.
const circleOf = (html: string, selector: RegExp) => html.match(selector)?.[0] ?? ''

describe('state circles are drawn like cluster circles (#2801)', () => {
  const unit = 2
  const state = renderToStaticMarkup(
    <svg>
      <StateSiteBubbles bubbles={[{ code: 'TX', n: 140, counts: { operating: 33, under_construction: 42, planned: 65 }, x: 10, y: 10, r: 8 } as never]} unit={unit} nameOf={() => 'Texas'} />
    </svg>,
  )
  const marks = Array.from({ length: 3 }, (_, i) => ({ site: { id: `s${i}`, name: `S${i}`, status: 'operating', latitude: 31, longitude: -97, stateCode: 'TX' }, x: 50 + i * 0.2, y: 50 }))
  const drilled = renderToStaticMarkup(
    <svg>
      <SiteMarks marks={marks as never} unit={unit} near={4} />
    </svg>,
  )
  const stateCircle = circleOf(state, /<circle[^>]*>/)
  const clusterCircle = circleOf(drilled, /<g[^>]*data-site-cluster[^>]*><circle[^>]*>/)

  it('a state circle is solid navy with a white ring and a shadow', () => {
    expect(stateCircle).toContain(`fill="${CLUSTER_FILL}"`)
    expect(stateCircle).not.toContain('fill-opacity')
    expect(stateCircle).toContain('stroke="#ffffff"')
    expect(stateCircle).toMatch(/filter="url\(#site-state-bubble-shadow\)"/)
    expect(state).toContain('<feDropShadow')
  })

  it('matches the cluster circle in fill and ring width', () => {
    expect(clusterCircle, 'the drilled map drew no cluster for three sites side by side').not.toBe('')
    const attr = (s: string, a: string) => s.match(new RegExp(`${a}="([^"]*)"`))?.[1]
    expect(attr(stateCircle, 'fill')).toBe(attr(clusterCircle, 'fill'))
    expect(attr(stateCircle, 'stroke-width')).toBe(attr(clusterCircle, 'stroke-width'))
  })
})
