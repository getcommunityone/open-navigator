// @vitest-environment node
// The row of tabs over the map explorer (#5505): the Maps tab opens this page, so the story cards are linked from it.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { activeNavKey } from '../utils/navActive'
import { DATA_EXPLORER_ENTRY } from '../utils/dataExplorerPaths'
import DataExplorerLayout from './DataExplorerLayout'

const draw = (path: string) => renderToStaticMarkup(<MemoryRouter initialEntries={[path]}><DataExplorerLayout /></MemoryRouter>)

describe('the map explorer\'s row of tabs', () => {
  it('has a Data stories link to the page of story cards, in the same tab', () => {
    for (const path of [DATA_EXPLORER_ENTRY, '/data-explorer/scorecard', '/data-explorer/matrix']) {
      const html = draw(path)
      const link = /<a [^>]*data-testid="explorer-stories-link"[^>]*>([^<]*)<\/a>/.exec(html)!
      expect(link[0]).toContain('href="/maps"')
      expect(link[0]).not.toContain('target=')
      expect(link[1]).toBe('Data stories')
      // It is never drawn as the tab the reader is on: it leaves the explorer.
      expect(link[0]).not.toContain('aria-current')
    }
  })

  it('keeps the three views, in order, before it', () => {
    const nav = /<nav[^>]*aria-label="Community data views"[\s\S]*?<\/nav>/.exec(draw(DATA_EXPLORER_ENTRY))![0]
    const hrefs = [...nav.matchAll(/href="([^"]+)"/g)].map((m) => m[1])
    expect(hrefs).toEqual(['/data-explorer/map', '/data-explorer/matrix', '/data-explorer/scorecard', '/maps'])
    // The view the reader is on is marked; here it is the map.
    expect(nav).toMatch(/<a aria-current="page"[^>]*href="\/data-explorer\/map"/)
  })

  it('the Maps tab is the current tab on the map and on the page of story cards', () => {
    expect(activeNavKey(DATA_EXPLORER_ENTRY)).toBe('maps')
    expect(activeNavKey('/maps')).toBe('maps')
  })
})
