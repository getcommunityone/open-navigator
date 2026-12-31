// @vitest-environment node
// The one row over the map (#5858): the other views of Maps are behind More, and none is lost.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import MapTopRow from './MapTopRow'

const draw = (search?: string) => renderToStaticMarkup(<MemoryRouter initialEntries={['/data-explorer/map/us/2024/x']}><MapTopRow kind={<i>kind</i>} search={search} /></MemoryRouter>)

describe('the row over the map', () => {
  it('keeps the analysis, the scorecard and the data stories behind a closed More', () => {
    const html = draw()
    expect([...html.matchAll(/href="([^"]+)"[^>]*>([^<]+)</g)].map((m) => [m[1], m[2]])).toEqual([
      ['/data-explorer/matrix', 'Analysis'],
      ['/data-explorer/scorecard', 'Scorecard'],
      ['/maps', 'Data stories'],
    ])
    expect(html).toMatch(/<button[^>]*aria-expanded="false"[^>]*aria-controls="maps-more-list"/)
    expect(html).toMatch(/<ul id="maps-more-list" hidden=""/)
  })

  it('has the kind of map first, then the search when it is given one', () => {
    expect(draw('find').indexOf('kind')).toBeLessThan(draw('find').indexOf('find'))
    expect(draw()).not.toContain('find')
  })
})
