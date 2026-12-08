import { Children, isValidElement, type ReactElement, type ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'
import SiteMarks from './SiteMarks'
import SiteCard from './SiteCard'
import type { MapSite } from './siteMarkers'

// No DOM in this suite: SiteMarks is called as a function (useMemo run inline) and its element tree is walked.
vi.mock('react', async (orig) => ({ ...(await orig<typeof import('react')>()), useMemo: <T,>(f: () => T) => f() }))

type P = Record<string, unknown> & { children?: ReactNode }
function find(node: ReactNode, attr: string, out: ReactElement<P>[] = []): ReactElement<P>[] {
  if (!isValidElement<P>(node)) return out
  if (node.props[attr] !== undefined) out.push(node)
  Children.forEach(node.props.children, (c) => find(c, attr, out))
  return out
}
const ev = () => ({ stopPropagation: vi.fn(), preventDefault: vi.fn() })
const site = (o: Partial<MapSite>): MapSite => ({ id: 'x', name: 'Site', status: 'operating', latitude: 1, longitude: 1, operator: null, sourceName: null, license: null, ...o })

const marks = [
  { site: site({ id: 'a', name: 'Alpha' }) as MapSite & { status: 'operating' }, x: 10, y: 10 },
  { site: site({ id: 'b', name: 'Beta' }) as MapSite & { status: 'operating' }, x: 11, y: 10 },
  { site: site({ id: 'c', name: 'Gamma' }) as MapSite & { status: 'operating' }, x: 500, y: 500 },
]

describe('site marks click (#2483)', () => {
  it('a click on a cluster or diamond opens its sites and stops at the mark', () => {
    const onPick = vi.fn()
    const tree = SiteMarks({ marks, unit: 1, near: 3, onPick }) as ReactElement<P>
    const cluster = find(tree, 'data-site-cluster')[0]!
    const e1 = ev()
    ;(cluster.props.onClick as (e: unknown) => void)(e1)
    expect(onPick.mock.calls[0]![0].map((s: MapSite) => s.name)).toEqual(['Alpha', 'Beta'])
    expect(e1.stopPropagation).toHaveBeenCalled() // so the county's handler above it never runs
    const diamond = find(tree, 'data-site')[0]!
    const e2 = ev()
    ;(diamond.props.onClick as (e: unknown) => void)(e2)
    expect(onPick.mock.calls[1]![0].map((s: MapSite) => s.name)).toEqual(['Gamma'])
    expect(e2.stopPropagation).toHaveBeenCalled()
  })

  it('marks take focus, Enter opens the card, hover reports and clears', () => {
    const onPick = vi.fn()
    const onHover = vi.fn()
    const mark = find(SiteMarks({ marks, unit: 1, near: 3, onPick, onHover }) as ReactElement<P>, 'data-site')[0]!
    expect(mark.props.tabIndex).toBe(0)
    ;(mark.props.onKeyDown as (e: unknown) => void)({ ...ev(), key: 'Enter' })
    expect(onPick).toHaveBeenCalledTimes(1)
    ;(mark.props.onMouseEnter as () => void)()
    expect(onHover).toHaveBeenLastCalledWith([expect.objectContaining({ name: 'Gamma' })])
    ;(mark.props.onMouseLeave as () => void)()
    expect(onHover).toHaveBeenLastCalledWith(null)
  })

  it('the card shows the fields that exist and leaves out the rest', () => {
    const html = renderToStaticMarkup(<SiteCard sites={[site({ id: '1', name: 'Alpha', operator: 'Acme', city: 'Tuscaloosa', sourceUrl: 'https://example.org/a', sourceName: 'Epoch AI' }), site({ id: '2', name: 'Beta', status: null })]} />)
    expect(html).toContain('Alpha')
    expect(html).toContain('Acme · operating · Tuscaloosa')
    expect(html).toContain('href="https://example.org/a"')
    expect(html).toContain('Source: Epoch AI')
    expect(html.match(/<a /g)).toHaveLength(1)
    expect(html).not.toMatch(/null|undefined/)
  })
})
