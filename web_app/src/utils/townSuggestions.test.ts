// The towns a search box offers (#5568).
import { afterEach, describe, expect, it, vi } from 'vitest'

const get = vi.fn()
vi.mock('../lib/api', () => ({ default: { get: (...a: unknown[]) => get(...a) } }))

import { fetchTowns, mayNameTown, placeLine, namedTown, townsFromZip, townsNamed, TOWNS_OFFERED, townToOpen, typedTownAndState } from './townSuggestions'

afterEach(() => get.mockReset())

const place = (jurisdiction_id: string, name: string) => ({ layer: 'place', jurisdiction_id, name, state_code: 'AL' })

describe('towns by name', () => {
  it('asks for places whose name starts with the words, and opens each one’s own page', async () => {
    get.mockResolvedValue({
      data: {
        results: {
          jurisdictions: [
            { title: 'Testville', metadata: { jurisdiction_id: 'testville_01', type: 'city', county: 'Sample County', state: 'Alabama', state_code: 'AL' } },
            { title: 'Testing (Metro Testing and Sample County)', metadata: { jurisdiction_id: 'testing_02', type: 'city', state_code: 'TN' } },
            { title: 'No page', metadata: {} },
          ],
        },
      },
    })
    expect(await fetchTowns(' testv ')).toEqual([
      { label: 'Testville, AL', detail: 'City in Sample County, Alabama', icon: 'town', url: '/jurisdiction/testville_01', kind: 'Town' },
      { label: 'Testing, TN', detail: 'City in Tennessee', icon: 'town', url: '/jurisdiction/testing_02', kind: 'Town' },
    ])
    const [path, { params }] = get.mock.calls[0]
    expect(path).toBe('/search/')
    expect(params).toMatchObject({ q: 'testv', types: 'jurisdictions', name_starts: 'true', limit: TOWNS_OFFERED })
  })

  const answers = (towns: string[], communities: unknown[] | Error) =>
    get.mockImplementation(async (path: string) => {
      if (path === '/lookup/community') {
        if (communities instanceof Error) throw communities
        return { data: { items: communities } }
      }
      return { data: { results: { jurisdictions: towns.map((t) => ({ title: t.split(', ')[0], metadata: { jurisdiction_id: t, type: 'city', state_code: t.split(', ')[1] } })) } } }
    })
  const buhl = { name: 'Buhl', state_code: 'AL', state: 'Alabama', jurisdiction_id: 'sample_county', government: 'Sample County' }

  it('offers a community with no government, which opens the page of the one its people live under (#5825)', async () => {
    answers(['Buhl, ID', 'Buhler, KS'], [buhl])
    const got = await fetchTowns('buhl')
    expect(got.map((t) => t.label)).toEqual(['Buhl, ID', 'Buhl, AL', 'Buhler, KS'])
    expect(got[1]).toMatchObject({ url: '/jurisdiction/sample_county', kind: 'Community', detail: 'Community in Sample County, Alabama' })
    expect(await townToOpen('buhl alabama', fetchTowns)).toMatchObject({ label: 'Buhl, AL' })
  })

  it('still offers the towns when the community lookup fails, and keeps to the limit', async () => {
    answers(['Buhl, ID'], new Error('x'))
    expect((await fetchTowns('buhl')).map((t) => t.label)).toEqual(['Buhl, ID'])
    answers(['Oak A, AL', 'Oak B, AL', 'Oak C, AL', 'Oak D, AL', 'Oak E, AL'], [{ ...buhl, name: 'Oakville' }])
    expect(await fetchTowns('oak')).toHaveLength(TOWNS_OFFERED)
  })

  it('names the kind of place the way its state does', () => {
    expect(placeLine({ title: 'A', metadata: { type: 'town', state_code: 'NY', state: 'New York' } })).toBe('Town in New York')
    expect(placeLine({ title: 'A', metadata: { type: 'town', state_code: 'MI', state: 'Michigan' } })).toBe('Township in Michigan')
    // An area the Census drew, with no government, is not called a township.
    expect(placeLine({ title: 'A CCD', metadata: { type: 'town', state_code: 'AL', is_government: false } })).toBe('Census area in Alabama')
    // A village and a borough are not cities, and neither is a community with no government (Kendall, FL).
    expect(placeLine({ title: 'A', metadata: { type: 'city', lsad: '47', state: 'Ohio' } })).toBe('Village in Ohio')
    expect(placeLine({ title: 'A', metadata: { type: 'city', lsad: '43', state: 'Iowa', is_government: true } })).toBe('Town in Iowa')
    expect(placeLine({ title: 'A', metadata: { type: 'city', lsad: '57', state: 'Florida', is_government: false } })).toBe('Community in Florida')
    // Nothing is "in" itself.
    expect(placeLine({ title: 'A', metadata: { type: 'city', county: 'Same Name', state: 'Same Name' } })).toBe('City in Same Name')
    expect(placeLine({ title: 'A County', metadata: { type: 'county', county: 'A County', state_code: 'AL' } })).toBe('County in Alabama')
  })

  it('looks nothing up for a year or a lone letter', () => {
    for (const words of ['Auburn', 'Auburn, A', 'O’F', '35401']) expect(mayNameTown(words)).toBe(true)
    for (const words of ['2026 budget', 'a', '354', '']) expect(mayNameTown(words)).toBe(false)
  })
})

describe('towns by ZIP', () => {
  it('offers every town a ZIP covers, and the part outside a city as its county', () => {
    const offered = townsFromZip({
      zip: '00001',
      available: true,
      resolved: [{ ...place('sample_county', 'Sample County'), layer: 'county' }],
      questions: [{
        layer: 'place',
        choices: [
          { ...place('testville_01', 'Testville'), population_share: 0.7 },
          { ...place('sample_county', 'Sample County (unincorporated)'), population_share: 0.3 },
        ],
      }],
      special_districts: [],
    })
    expect(offered.map((o) => o.label)).toEqual(['Testville, AL', 'Outside a city, in Sample County, AL'])
    expect(offered[0]).toMatchObject({ url: '/jurisdiction/testville_01', detail: 'ZIP code 00001' })
  })

  it('offers none for a ZIP we don’t know (#5522)', async () => {
    get.mockResolvedValue({ data: { zip: '00000', available: true, resolved: [], questions: [] } })
    expect(await fetchTowns('00000')).toEqual([])
    expect(get.mock.calls[0][0]).toBe('/lookup/zip/00000')
  })
})

describe('words that name a town (#5806)', () => {
  const town = (label: string) => ({ label, icon: 'town' as const, url: `/jurisdiction/${label}` })
  const offered = [town('Testville, AL'), town('Testville, GA'), town('Testville Park, GA'), town("O'Test, GA")]
  const labels = (typed: string) => townsNamed(typed, offered).map((t) => t.label)

  it('reads the state off the end, by code or by name, with or without a comma', () => {
    for (const typed of ['Testville, GA', 'testville ga', 'Testville, Georgia', ' testville  georgia ']) {
      expect(typedTownAndState(typed)).toEqual({ name: 'testville', state: 'GA' })
    }
    expect(typedTownAndState('testville west virginia')).toEqual({ name: 'testville', state: 'WV' })
    expect(typedTownAndState('Testville')).toBeNull()
    expect(typedTownAndState('Georgia')).toBeNull()
  })
  it('names a town by its whole name only, and every town when no state is typed', () => {
    expect(labels('Testville')).toEqual(['Testville, AL', 'Testville, GA'])
    expect(labels('testville, ga')).toEqual(['Testville, GA'])
    expect(labels('o’test ga')).toEqual(["O'Test, GA"])
    expect(labels('test')).toEqual([])
  })
  it('opens one town, and only when the state was typed too', () => {
    expect(namedTown('testville, ga', offered)?.label).toBe('Testville, GA')
    expect(namedTown('testville', offered)).toBeNull()
  })
  it('searches the words when they name no town, and when the lookup fails or is slow', async () => {
    const look = vi.fn(async () => offered)
    expect((await townToOpen('Testville, GA', look))?.label).toBe('Testville, GA')
    expect(await townToOpen('sign in', look)).toBeNull()
    look.mockClear()
    expect(await townToOpen('parks', look)).toBeNull()
    expect(look).not.toHaveBeenCalled() // nothing to wait for
    expect(await townToOpen('Testville, GA', async () => { throw new Error('down') })).toBeNull()
    vi.useFakeTimers()
    const slow = townToOpen('Testville, GA', () => new Promise(() => {}))
    await vi.advanceTimersByTimeAsync(4000)
    expect(await slow).toBeNull()
    vi.useRealTimers()
  })
})
