import { beforeEach, describe, expect, it, vi } from 'vitest'

// The geocoder and our own ZIP table, faked: no test here reaches the network.
const get = vi.hoisted(() => vi.fn())
vi.mock('../lib/api', () => ({ default: { get } }))
vi.mock('../api/places', () => ({ fetchPlace: async () => ({}) }))
vi.mock('./zipLookup', async (original) => ({
  ...(await original<typeof import('./zipLookup')>()),
  // Our table answers, and holds no place for the ZIP.
  fetchZipLookup: async (zip: string) => ({ zip, available: true, resolved: [], questions: [], special_districts: [] }),
}))

import { findTown } from './findMyTown'
import { resolveZipToChoices } from './resolvePlace'

const hit = (address: Record<string, string>) => ({
  lat: '1', lon: '2', display_name: 'x', address: { country_code: 'us', 'ISO3166-2-lvl4': 'US-AL', state: 'Alabama', ...address },
})
const geocoder = (search: unknown[], reverse: unknown = {}) =>
  get.mockImplementation(async (path: string) => ({ data: path === '/geocode/reverse' ? reverse : search }))

beforeEach(() => get.mockReset())

describe('a ZIP code we do not know (#5486)', () => {
  it('00000 offers no places when the geocoder matched the digits to something else', async () => {
    geocoder(
      [hit({ city: 'Belleville', county: 'Saint Clair County', postcode: '62220' }), hit({ county: 'Saint Clair County' })],
      hit({ city: "O'Fallon", county: 'Saint Clair County', postcode: '62269' }),
    )
    expect(await resolveZipToChoices('00000')).toEqual([])
    expect(await findTown('00000')).toEqual({ kind: 'none' })
  })

  it('a real ZIP the geocoder knows and our table does not is still found', async () => {
    geocoder(
      [hit({ county: 'Tuscaloosa County', postcode: '35486' })],
      hit({ city: 'Tuscaloosa', county: 'Tuscaloosa County', postcode: '35486-0001' }), // a ZIP+4 is the same ZIP
    )
    const answer = await findTown('35486')
    expect(answer.kind).toBe('choose')
    expect(answer.kind === 'choose' && answer.choices.map((c) => c.label)).toEqual(['Tuscaloosa, AL', 'Outside a city, in Tuscaloosa County'])
  })

  it('leaves out an answer with another postcode, or none, beside a good one', async () => {
    geocoder([
      hit({ city: 'Tuscaloosa', county: 'Tuscaloosa County', postcode: '35486' }),
      hit({ city: 'Northport', county: 'Tuscaloosa County', postcode: '35473' }),
      hit({ city: 'Mobile', county: 'Mobile County' }),
    ])
    expect((await resolveZipToChoices('35486')).map((c) => c.loc.city)).toEqual(['Tuscaloosa', ''])
  })
})
