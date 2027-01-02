// #5965, #6098: the shapes and words of the block map. Test-only answers: nothing here is served.
import { afterEach, describe, expect, it, vi } from 'vitest'
import { askCensus, blocksUrl, holds, insidePoint, mapName, streetsOf, tapped, tractsUrl, zipUrl, type NamedArea, type Shapes } from './censusBlocks'

afterEach(() => vi.unstubAllGlobals())

describe('what the browser asks the Census Bureau', () => {
  it('asks for a ZIP code’s outline, and takes nothing but 5 digits', () => {
    const url = new URL(zipUrl('35401'))
    expect(url.hostname).toBe('tigerweb.geo.census.gov')
    expect(url.searchParams.get('where')).toBe("ZCTA5='35401'")
    expect(url.searchParams.get('returnGeometry')).toBe('true')
    for (const bad of ['3540', '354011', "1' OR '1'='1", '1 Main St']) expect(() => zipUrl(bad)).toThrow()
  })
  it('asks for the 2020 tracts of the ZIP code, then for the blocks of one of them', () => {
    expect(new URL(tractsUrl(['99001000100', '99001000200'])).searchParams.get('where')).toBe("GEOID IN ('99001000100','99001000200')")
    const url = new URL(blocksUrl('99001000100'))
    expect(url.pathname).toContain('tigerWMS_Census2020/MapServer/10')
    expect(url.searchParams.get('where')).toBe("STATE='99' AND COUNTY='001' AND TRACT='000100'")
    expect(url.searchParams.get('outFields')).toBe('GEOID,HU100,INTPTLAT,INTPTLON')
    for (const bad of [[], ["1' OR '1'='1"], ['990010001']]) expect(() => tractsUrl(bad)).toThrow()
    expect(() => blocksUrl('990010001001053')).toThrow()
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

describe('a service that hangs (#6114)', () => {
  const hang = (_: string, { signal }: RequestInit) =>
    new Promise<Response>((_ok, fail) => (signal!.aborted ? fail(new Error('dropped')) : signal!.addEventListener('abort', () => fail(new Error('dropped')))))
  const good = async () => new Response(JSON.stringify({ features: [] }))
  const use = (...answers: unknown[]) => {
    vi.useFakeTimers()
    const fetch = vi.fn()
    answers.forEach((a) => fetch.mockImplementationOnce(a as never))
    vi.stubGlobal('fetch', fetch)
    return fetch
  }
  afterEach(() => {
    vi.useRealTimers()
    vi.unstubAllGlobals()
  })

  it('asks again after 5 seconds, and the next answer counts', async () => {
    const fetch = use(hang, good)
    const answer = askCensus('https://example.org')
    await vi.advanceTimersByTimeAsync(4900)
    expect(fetch).toHaveBeenCalledTimes(1)
    await vi.advanceTimersByTimeAsync(200)
    await expect(answer).resolves.toEqual({ features: [] })
    expect(fetch).toHaveBeenCalledTimes(2)
  })

  it('gives up after the third time', async () => {
    const fetch = use(hang, hang, hang, good)
    const answer = expect(askCensus('https://example.org')).rejects.toThrow('dropped')
    await vi.advanceTimersByTimeAsync(15100)
    await answer
    expect(fetch).toHaveBeenCalledTimes(3)
  })

  it('sends nothing more once the reader has left', async () => {
    const fetch = use(hang, good)
    const page = new AbortController()
    const answer = expect(askCensus('https://example.org', page.signal)).rejects.toThrow('dropped')
    page.abort()
    await answer
    await vi.advanceTimersByTimeAsync(6000)
    expect(fetch).toHaveBeenCalledTimes(1)
  })

  it('does not ask again after a refusal', async () => {
    const fetch = use(async () => new Response('{}', { status: 429 }), good)
    await expect(askCensus('https://example.org')).rejects.toThrow('did not answer')
    expect(fetch).toHaveBeenCalledTimes(1)
  })
})

describe('what an area is called', () => {
  const area: NamedArea = {
    geoid: '99001000100', name: 'north Testville near Main St (ZIP 99999)', latitude: null, longitude: null,
    blocks: [{ geoid: '990010001001053', name: 'the Census block bounded by Oak St and Elm St (ZIP 99999)' }],
  }
  const block = (GEOID: string, HU100: number) => ({ GEOID, HU100, INTPTLAT: '+33.2100999', INTPTLON: '-087.5600000' })

  it('leaves out the ZIP code on a map that is of that ZIP code', () => {
    expect(mapName(area.name)).toBe('North Testville near Main St')
    expect(mapName(area.blocks![0]!.name)).toBe('Census block bounded by Oak St and Elm St')
    expect(mapName('the Springfield area (ZIP 99999)')).toBe('The Springfield area')
    expect(streetsOf(area.blocks![0]!.name)).toBe('Oak St and Elm St')
    expect(streetsOf('the Census block along 6th St (ZIP 99999)')).toBe('6th St')
  })
  it('names a block by its streets, and any other by its wider area, with the reason', () => {
    expect(tapped(block('990010001001053', 12), area)).toMatchObject({ name: 'the Census block bounded by Oak St and Elm St (ZIP 99999)', why: null })
    const few = tapped(block('990010001001054', 9), area)
    expect(few.name).toBe('north Testville near Main St')
    expect(few.why).toContain('Fewer than 10 homes')
    expect(tapped(block('990010001001055', 10), area).why).toContain('no street names')
  })
  it('is asked about by its own point inside it, never where the reader tapped', () => {
    expect(tapped(block('990010001001053', 12), area).point).toEqual({ latitude: 33.2100999, longitude: -87.56 })
  })
})

it('tells whether a point is inside a shape, its holes left out', () => {
  const square = (w: number, e: number) => [[w, 0], [e, 0], [e, 10], [w, 10], [w, 0]]
  const shape = (type: string, coordinates: unknown): Shapes => ({ type: 'FeatureCollection', features: [{ type: 'Feature', properties: { GEOID: '', INTPTLAT: '', INTPTLON: '' }, geometry: { type, coordinates } }] })
  const ring = shape('Polygon', [square(0, 10), [[4, 4], [6, 4], [6, 6], [4, 6], [4, 4]]])
  expect(holds(ring, { latitude: 2, longitude: 2 })).toBe(true)
  expect(holds(ring, { latitude: 5, longitude: 5 })).toBe(false)
  expect(holds(shape('MultiPolygon', [[square(20, 22)], [square(30, 32)]]), insidePoint({ INTPTLAT: '+5', INTPTLON: '+031' }))).toBe(true)
  expect(holds(ring, { latitude: 5, longitude: 15 })).toBe(false)
})
