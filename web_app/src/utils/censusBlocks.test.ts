// #5965: finding a Census block from a ZIP code. Test-only answers: nothing here is served.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { askCensus, blockAt, blockLabel, blockPoint, blocksUrl, readZipCentre, widened, zipCentreUrl, type BlockShapes } from './censusBlocks'

afterEach(() => vi.unstubAllGlobals())

describe('what the browser asks the Census Bureau', () => {
  it('asks where a ZIP code is, and takes nothing but 5 digits', () => {
    const url = new URL(zipCentreUrl('35401'))
    expect(url.hostname).toBe('tigerweb.geo.census.gov')
    expect(url.searchParams.get('where')).toBe("ZCTA5='35401'")
    expect(url.searchParams.get('returnGeometry')).toBe('false')
    for (const bad of ['3540', '354011', "1' OR '1'='1", '1 Main St']) expect(() => zipCentreUrl(bad)).toThrow()
  })
  it('asks for the 2020 blocks in the area shown, rounded outward so a small drag asks nothing new', () => {
    const box = widened({ west: -87.56942, south: 33.20981, east: -87.56101, north: 33.21502 })
    expect(box).toEqual({ west: -87.57, south: 33.209, east: -87.561, north: 33.216 })
    expect(widened({ west: -87.56991, south: 33.20905, east: -87.56108, north: 33.21596 })).toEqual(box)
    const url = new URL(blocksUrl(box))
    expect(url.pathname).toContain('tigerWMS_Census2020/MapServer/10')
    expect(url.searchParams.get('geometry')).toBe('-87.57,33.209,-87.561,33.216')
    expect(url.searchParams.get('outFields')).toBe('GEOID,HU100,INTPTLAT,INTPTLON')
  })
})

describe('what comes back', () => {
  it('reads a ZIP code’s middle point, and says when there is no such ZIP code', () => {
    expect(readZipCentre({ features: [{ attributes: { INTPTLAT: '+33.2100999', INTPTLON: '-087.5600000' } }] })).toEqual([33.2100999, -87.56])
    expect(readZipCentre({ features: [] })).toBeNull()
    expect(readZipCentre({})).toBeNull()
  })
  it('counts the service’s error as a failure, though it comes back as an answer', async () => {
    const answers = (status: number, body: unknown) => vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(body), { status })))
    answers(200, { features: [] })
    await expect(askCensus('https://example.org')).resolves.toEqual({ features: [] })
    answers(200, { error: { code: 400 } })
    await expect(askCensus('https://example.org')).rejects.toThrow('did not answer')
    answers(503, {})
    await expect(askCensus('https://example.org')).rejects.toThrow('did not answer')
  })
})

describe('the block tapped', () => {
  it('is named by its tract, block and homes counted', () => {
    expect(blockLabel('011250116003030', 4)).toBe('Census tract 116, block 3030 · 4 homes')
    expect(blockLabel('011250125011035', 1)).toBe('Census tract 125.01, block 1035 · 1 home')
    expect(blockLabel('990010070021053', 1200)).toBe('Census tract 70.02, block 1053 · 1,200 homes')
  })
  it('is found under the middle of the map, for a reader who cannot tap it', () => {
    const square = (w: number, e: number) => [[w, 0], [e, 0], [e, 10], [w, 10], [w, 0]]
    const block = (GEOID: string, type: string, coordinates: unknown) => ({ type: 'Feature' as const, properties: { GEOID, HU100: 1, INTPTLAT: '', INTPTLON: '' }, geometry: { type, coordinates } })
    const shapes: BlockShapes = {
      type: 'FeatureCollection',
      // A block with a hole, the block in that hole, and a block in two pieces.
      features: [
        block('around', 'Polygon', [square(0, 10), [[4, 4], [6, 4], [6, 6], [4, 6], [4, 4]]]),
        block('inside', 'Polygon', [[[4, 4], [6, 4], [6, 6], [4, 6], [4, 4]]]),
        block('pieces', 'MultiPolygon', [[square(20, 22)], [square(30, 32)]]),
      ],
    }
    expect(blockAt(shapes, 2, 2)?.GEOID).toBe('around')
    expect(blockAt(shapes, 5, 5)?.GEOID).toBe('inside')
    expect(blockAt(shapes, 31, 5)?.GEOID).toBe('pieces')
    expect(blockAt(shapes, 15, 5)).toBeUndefined()
  })
  it('is asked about by its own point inside it, never where the reader tapped', () => {
    expect(blockPoint({ INTPTLAT: '+33.2100999', INTPTLON: '-087.5600000' })).toEqual({ latitude: 33.2100999, longitude: -87.56 })
  })
})
