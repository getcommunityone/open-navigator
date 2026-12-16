import { readFileSync } from 'node:fs'
import { describe, expect, it, vi } from 'vitest'
import { renderToString } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import MapSkeleton from './MapSkeleton'

// Two tiny "states" (Georgia 13, Alabama 01) and their counties, so no network or real topology is needed.
const square = (x: number, y: number) => [[[x, y], [x + 10, y], [x + 10, y + 10], [x, y + 10], [x, y]]]
vi.mock('../../lib/dotMatrix', async (orig) => {
  const real = await orig<typeof import('../../lib/dotMatrix')>()
  return {
    ...real,
    toFeats: (_t: unknown, kind: string) =>
      kind === 'states'
        ? [
            { id: '13', name: 'Georgia', polys: [square(0, 0)], bbox: [0, 0, 10, 10] },
            { id: '01', name: 'Alabama', polys: [square(20, 0)], bbox: [20, 0, 30, 10] },
          ]
        : [
            { id: '13001', name: 'A', polys: [square(0, 0)], bbox: [0, 0, 5, 10] },
            { id: '13003', name: 'B', polys: [square(5, 0)], bbox: [5, 0, 10, 10] },
            { id: '01001', name: 'C', polys: [square(20, 0)], bbox: [20, 0, 30, 10] },
          ],
  }
})

/** The shapes are in the query cache (as after the static geometry loads); the readings are not. */
function html(ui: React.ReactNode, withShapes = true): string {
  const qc = new QueryClient()
  if (withShapes) {
    qc.setQueryData(['us-atlas-states-albers'], {})
    qc.setQueryData(['us-atlas-counties-albers'], {})
  }
  return renderToString(<QueryClientProvider client={qc}>{ui}</QueryClientProvider>)
}
/** The grey shapes only; the wave draws the same lines again as one path. */
const pathCount = (h: string) => (h.match(/<svg class="map-skeleton-shapes".*?<\/svg>/s)?.[0].match(/<path /g) ?? []).length

describe('MapSkeleton first paint (#3406)', () => {
  it('draws every state outline before any readings, holding no number', () => {
    const h = html(<MapSkeleton aspect={1.6} />)
    expect(pathCount(h)).toBe(2)
    expect(h).toContain('map-skeleton-shapes')
    expect(h.replace(/<[^>]+>/g, '')).not.toMatch(/\d/)
  })

  it("draws a drilled state's county lines only", () => {
    expect(pathCount(html(<MapSkeleton aspect={1.6} stateCode="GA" />))).toBe(2)
    expect(pathCount(html(<MapSkeleton aspect={1.6} stateCode="AL" />))).toBe(1)
  })

  it('is the plain box, not a crash, while the shapes are still on their way', () => {
    const h = html(<MapSkeleton aspect={1.6} stateCode="GA" />, false)
    expect(pathCount(h)).toBe(0)
    expect(h).toContain('Loading the map')
  })

  it('says one plain line after a slow load, naming the place', () => {
    expect(html(<MapSkeleton aspect={1.6} stateCode="GA" slowAfterMs={0} />)).toContain('Loading Georgia’s meetings…')
    expect(html(<MapSkeleton aspect={1.6} slowAfterMs={0} />)).toContain('Loading the meetings…')
  })

  it('says a plain retry line on an error, over the outline', () => {
    const h = html(<MapSkeleton aspect={1.6} stateCode="GA" error />)
    expect(h).toContain('The map could not be loaded right now.')
    expect(h).toContain('Try again')
    expect(pathCount(h)).toBe(2)
  })

  it('says what the caller names when the load is slow (#3687)', () => {
    const h = html(<MapSkeleton aspect={1.6} stateCode="GA" label="Loading shelter locations in Georgia" slowAfterMs={0} />)
    expect(h).toContain('Loading shelter locations in Georgia…')
    expect(h).not.toContain('meetings')
  })

  it('a slow load has the spinner in its card, and the wave runs along the outline without filling it (#3687)', () => {
    const h = html(<MapSkeleton aspect={1.6} stateCode="GA" slowAfterMs={0} />)
    expect(h).toContain('data-loading-spinner')
    expect(h).toContain('map-skeleton-wave')
    expect(html(<MapSkeleton aspect={1.6} stateCode="GA" />, false)).not.toContain('map-skeleton-wave')
    const css = readFileSync(new URL('./MapSkeleton.css', import.meta.url), 'utf8')
    expect(css).toMatch(/\.map-skeleton-wave path \{\s*fill: none;/)
    expect(css.slice(css.indexOf('@media (prefers-reduced-motion: reduce)'))).toMatch(/\.map-skeleton-wave \{\s*display: none;/)
  })

  it('stands still once it has failed (#3687)', () => {
    const h = html(<MapSkeleton aspect={1.6} error />)
    expect(h).toContain('is-stuck')
    expect(h).not.toContain('map-skeleton-wave')
    expect(h).not.toContain('data-loading-spinner')
    expect(h).toContain('role="alert"')
    expect(h).not.toContain('data-loading')
    expect(h).not.toContain('aria-busy')
    const css = readFileSync(new URL('./MapSkeleton.css', import.meta.url), 'utf8')
    expect(css).toMatch(/\.map-skeleton\.is-stuck::after,\s*\.map-skeleton\.has-outline::after \{\s*content: none;/)
  })

  it("holds the room above and below the home map only when asked, with no words in it until the load is slow (#3687)", () => {
    const h = html(<MapSkeleton aspect={1.6} stateCode="GA" reserve="home-state" />)
    expect(h).toContain('data-reserve="home-state"')
    expect(h).not.toContain('Georgia')
    expect(html(<MapSkeleton aspect={1.6} stateCode="GA" reserve="home-state" slowAfterMs={0} />)).toContain('Loading Georgia’s meetings…')
    expect(html(<MapSkeleton aspect={1.6} />)).not.toContain('data-reserve')
  })
})
