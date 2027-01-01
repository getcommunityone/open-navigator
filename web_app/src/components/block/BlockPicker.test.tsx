// #5965: the map a reader taps their block on. Leaflet needs a browser, so the map is a stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import BlockPicker from './BlockPicker'

vi.mock('react-leaflet', () => ({ MapContainer: () => <i data-map="blocks" />, TileLayer: () => null, GeoJSON: () => null, useMap: () => null, useMapEvents: () => null }))

const draw = (centre?: [number, number] | null) => {
  const qc = new QueryClient()
  if (centre !== undefined) qc.setQueryData(['census-zip', '35401'], centre)
  return renderToStaticMarkup(<QueryClientProvider client={qc}><BlockPicker zip="35401" onPick={() => {}} /></QueryClientProvider>)
}

describe('BlockPicker', () => {
  it('opens a titled map with a legend and says what to do, before any block is chosen', () => {
    const out = draw([33.21, -87.56])
    expect(out).toContain('Tap your block in or near ZIP code 35401')
    expect(out).toContain('A Census block')
    expect(out).toContain('The one you tapped')
    expect(out).toContain('data-map="blocks"')
    expect(out).toContain('then tap the block your home is in.')
    expect(out).toContain('U.S. Census Bureau, 2020')
    expect(out).toContain('We don’t store your pick.')
    expect(out).not.toContain('This is my block')
  })
  it('says it is opening, and says so when the Census has no area for the ZIP code', () => {
    expect(draw()).toContain('Opening the map…')
    expect(draw(null)).toContain('We can’t draw a map for ZIP code 35401')
    expect(draw(null)).not.toContain('data-map')
  })
})
