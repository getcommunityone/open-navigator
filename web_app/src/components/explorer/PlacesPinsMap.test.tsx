// @vitest-environment node
// #5638: no street map before the last step, a way back at every step, and county names once a reader is closer.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { albersPoint, type Feat } from '../../lib/dotMatrix'
import type { SiteMark } from '../stance/SiteMarks'
import PlacesPinsMap from './PlacesPinsMap'
import { PLACES_MAPS } from './placesMaps'
import { stateFrame, stepToCounty, stepToSite, type Step } from './placesZoom'
import type { PlacesData } from './usePlacesData'

const box = (id: string, name: string, x0: number, y0: number, x1: number, y1: number): Feat => ({ id, name, polys: [[[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]], bbox: [x0, y0, x1, y1] })
const [cx, cy] = albersPoint(-86.8, 32.8)!
const AL = box('01', 'Alabama', cx - 25, cy - 45, cx + 25, cy + 45)
const GA = box('13', 'Georgia', cx + 25, cy - 45, cx + 75, cy + 45)
const BIBB = box('01007', 'Bibb', cx - 6, cy - 5, cx + 6, cy + 5)
const WHOLE: Step = { frame: stateFrame(AL), county: null }
const mark = (id: string, precision: string | null, y = cy + 12): SiteMark => ({ site: { id, name: `Site ${id}`, status: 'operating', operator: null, latitude: 32.8, longitude: -86.8, stateCode: 'AL', coordinatePrecision: precision } as unknown as SiteMark['site'], x: cx, y })
const none = () => {}
const DATA: PlacesData = { isPending: false, isError: false, available: true, retry: none, states: [{ code: 'AL', n: 1, title: '' }], sites: [], total: () => 1, detail: () => null, basis: () => null }

const draw = (steps: Step[], code: string | null = 'AL', marks = [mark('a', 'exact')]) =>
  renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <PlacesPinsMap m={PLACES_MAPS[0]!} data={DATA} states={[AL, GA]} code={code} outline={code ? AL : null} counties={code ? [BIBB] : []} steps={steps} marks={marks} hover={null} onHover={none} onOpen={none} onStep={none} onBack={none} onWhole={none} title="1 data center site mapped in Alabama" support={null} caption="" bar={null} />
    </QueryClientProvider>,
  )

describe('PlacesPinsMap (#5638)', () => {
  it('draws the state on plain counties with no streets and no way back to offer', () => {
    const html = draw([WHOLE])
    expect(html).toContain('data-county="01007"')
    expect(html).not.toContain('data-street-drill')
    expect(html).not.toContain('Loading the streets')
    expect(html).not.toContain('data-map-back')
    expect(html).not.toContain('data-county-name')
  })

  it('names the counties and offers the way back once a reader is closer, still with no streets', () => {
    const html = draw([WHOLE, stepToCounty(BIBB, WHOLE)!])
    expect(html).toMatch(/data-county-name=""[^>]*>Bibb</)
    expect(html).toContain('data-map-back')
    expect(html).not.toContain('Loading the streets')
  })

  it('opens the streets on the last step, and says when a place’s location is approximate', () => {
    const last = (precision: string) => {
      const k = mark('a', precision)
      return draw([WHOLE, stepToSite(k.site, [k.x, k.y], WHOLE)], 'AL', [k])
    }
    expect(last('exact')).toContain('Loading the streets')
    expect(last('exact')).not.toContain('Location is approximate')
    expect(last('approximate')).toContain('Location is approximate')
    expect(last('exact')).toContain('Show all of Alabama')
  })

  it('draws the country with no state’s counties or streets', () => {
    const html = draw([], null)
    expect(html).toContain('data-places-map="nation"')
    expect(html).toContain('data-site-state="AL"')
    expect(html).not.toContain('data-county=')
  })
})
