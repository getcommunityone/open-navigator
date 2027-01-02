// #5965, #6098: the map a reader finds their block on. Leaflet needs a browser, so the map is a stand-in.
import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import type { NamedArea, ZipAreas } from '../../utils/censusBlocks'
import BlockPicker, { PickedBlock } from './BlockPicker'

vi.mock('react-leaflet', () => ({ MapContainer: () => <i data-map="blocks" />, TileLayer: () => null, GeoJSON: () => null, useMap: () => null }))
vi.mock('leaflet', () => ({ default: { geoJSON: () => ({ getBounds: () => ({ isValid: () => true }) }) } }))
vi.mock('../stance/SpotLayer', () => ({ StreetTiles: () => null }))

const area = (geoid: string, name: string, blocks: NamedArea['blocks'] = []): NamedArea => ({ geoid, name, latitude: 33.2, longitude: -87.5, blocks })
const NORTH = area('99001000100', 'north Testville near Main St (ZIP 99999)', [
  { geoid: '990010001001002', name: 'the Census block bounded by 10th St and Elm St (ZIP 99999)' },
  { geoid: '990010001001001', name: 'the Census block along 2nd St (ZIP 99999)' },
])
const SOUTH = area('99001000200', 'Census tract 2')
const shape = { type: 'FeatureCollection', features: [] }

const draw = (areas?: NamedArea[]) => {
  const qc = new QueryClient()
  if (areas) {
    qc.setQueryData(['zip-areas', '99999'], { matched: areas.length > 0, zip: '99999', areas } satisfies ZipAreas)
    for (const key of [['census-zip', '99999'], ['census-tracts', '99999'], ['census-blocks', NORTH.geoid]]) qc.setQueryData(key, shape)
  }
  return renderToStaticMarkup(<QueryClientProvider client={qc}><BlockPicker zip="99999" onPick={() => {}} /></QueryClientProvider>)
}

describe('BlockPicker', () => {
  it('opens on the whole ZIP code, its parts named on a map and in a list', () => {
    const out = draw([NORTH, SOUTH])
    expect(out).toContain('Which part of ZIP code 99999 is home?')
    expect(out).toContain('data-map="blocks"')
    expect(out).toContain('North Testville near Main St</button>')
    expect(out).toMatch(/>2<\/span>Census tract 2<\/button>/) // its number on the map
    expect(out).toContain('Part of the ZIP code where people live')
    expect(out).toContain('We don’t store your pick.')
    expect(out).not.toMatch(/This is my block|2nd St/)
  })
  it('opens a ZIP code of one part on its blocks, listed by their streets in street order', () => {
    const out = draw([NORTH])
    expect(out).toContain('Tap your block in North Testville near Main St')
    expect(out.indexOf('2nd St</button>')).toBeGreaterThan(0)
    expect(out.indexOf('2nd St</button>')).toBeLessThan(out.indexOf('10th St and Elm St</button>'))
    expect(out).toContain('A block that goes by the area’s name')
    expect(out).not.toContain('All of ZIP code')
  })
  it('says it is opening, and says so when nobody lives in the ZIP code', () => {
    expect(draw()).toContain('Opening the map…')
    expect(draw([])).toContain('We can’t draw a map for ZIP code 99999')
    expect(draw([])).not.toContain('data-map')
  })
  it('says what the picked block is called, and why a block goes by its wider area', () => {
    const point = { latitude: 1, longitude: 2 }
    const own = renderToStaticMarkup(<PickedBlock pick={{ geoid: '1', point, name: NORTH.blocks![0]!.name, why: null }} busy={false} onPick={() => {}} />)
    expect(own).toContain('You picked the Census block bounded by 10th St and Elm St (ZIP 99999).')
    expect(own).toContain('This is my block')
    const wider = renderToStaticMarkup(<PickedBlock pick={{ geoid: '2', point, name: NORTH.name, why: 'Fewer than 10 homes.' }} busy onPick={() => {}} />)
    expect(wider).toContain('You picked a block in north Testville near Main St (ZIP 99999).')
    expect(wider).toContain('Fewer than 10 homes.')
    expect(wider).toContain('Looking…')
  })
  it('sends the ZIP code in the body, never in a URL of ours', () => {
    const src = readFileSync(new URL('./BlockPicker.tsx', import.meta.url), 'utf8')
    expect(src).toContain("api.post<ZipAreas>('/near-home/areas', { zip }")
    expect(src).not.toMatch(/localStorage|sessionStorage|useSearchParams|track\(/)
  })
})
