import { describe, expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { enterState, initialLayer, leaveState } from './homeMapHandoff'

// The two maps are stand-ins: this tests the hand-off between them, not their drawing.
vi.mock('./StoryStatesMap', () => ({ default: (p: { plainDrill?: boolean }) => <div data-squares="" data-plain-drill={String(Boolean(p.plainDrill))} /> }))
vi.mock('./HomeShapeMap', () => ({
  default: (p: { topicSlug?: string; mapState: string | null; flyIn?: boolean }) => <div data-shape-map={p.mapState ?? 'national'} data-topic={p.topicSlug} data-fly-in={String(Boolean(p.flyIn))} />,
  warmStateMap: () => {},
}))
import HomeStoryMap from './HomeStoryMap'

const base = { byState: [] } as never
const html = (mapState: string | null, slug = 'short-term-rentals') =>
  renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <HomeStoryMap
        topicId={7}
        mapState={mapState}
        onMapState={() => {}}
        bar={<nav data-bar="" />}
        squares={base}
        shape={{ topicSlug: slug, subject: 'short-term rentals', side: 'public', compare: 'all', neutral: 'exclude', officialsValidated: false, href: () => '/', ...({} as object) } as never}
      />
    </QueryClientProvider>,
  )

describe('the home map hand-off on a topic that is not data centers (#2431)', () => {
  it('the country is the square map, drilling in place (no scaled-up squares), with no shape map and no Back bar', () => {
    const out = html(null)
    expect(out).toContain('data-squares')
    expect(out).toContain('data-plain-drill="true"')
    expect(out).not.toContain('data-shape-map')
    expect(out).not.toContain('data-bar')
  })

  it('a state in the address (a deep link) is the shape map of that topic, with the Back bar', () => {
    const out = html('GA')
    expect(out).toContain('data-shape-map="GA"')
    expect(out).toContain('data-topic="short-term-rentals"')
    expect(out).toContain('data-bar')
    expect(out).not.toContain('data-squares')
  })
})

describe('the hand-off rules', () => {
  it('opens on the squares for the country and on the shapes for a state', () => {
    expect(initialLayer(null)).toBe('squares')
    expect(initialLayer('GA')).toBe('shapes')
  })

  it('a click on a state: the squares are copied and fade, the camera flies in from the country', () => {
    expect(enterState({ layer: 'squares', mapState: 'GA', reduced: false, hasSvg: true })).toEqual({ layer: 'shapes', ghost: true, flyIn: true })
    // Nothing to copy (still loading): the shapes fly in without a copy.
    expect(enterState({ layer: 'squares', mapState: 'GA', reduced: false, hasSvg: false })).toEqual({ layer: 'shapes', ghost: false, flyIn: true })
  })

  it('reduced motion jumps: no copy, no flight', () => {
    expect(enterState({ layer: 'squares', mapState: 'GA', reduced: true, hasSvg: true })).toEqual({ layer: 'shapes', ghost: false, flyIn: false })
    expect(leaveState({ layer: 'shapes', mapState: null, reduced: true, hasSvg: true, landed: true })).toEqual({ layer: 'squares', ghost: false, flyIn: false })
  })

  it('Back waits for the camera to land, then the shapes give way to the squares', () => {
    expect(leaveState({ layer: 'shapes', mapState: null, reduced: false, hasSvg: true, landed: false })).toBeNull()
    expect(leaveState({ layer: 'shapes', mapState: null, reduced: false, hasSvg: true, landed: true })).toEqual({ layer: 'squares', ghost: true, flyIn: false })
  })

  it('Back with no map drawn (a locations layer, a skeleton) returns to the squares at once', () => {
    expect(leaveState({ layer: 'shapes', mapState: null, reduced: false, hasSvg: false, landed: false })).toEqual({ layer: 'squares', ghost: false, flyIn: false })
  })

  it('does nothing while the state is still asked for, or the other layer is showing', () => {
    expect(leaveState({ layer: 'shapes', mapState: 'GA', reduced: false, hasSvg: true, landed: true })).toBeNull()
    expect(enterState({ layer: 'shapes', mapState: 'GA', reduced: false, hasSvg: true })).toBeNull()
    expect(enterState({ layer: 'squares', mapState: null, reduced: false, hasSvg: true })).toBeNull()
  })
})
