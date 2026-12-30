// @vitest-environment node
// Find your town (#5601): what each finished question does, and that looking keeps nothing. Test places only.
import { afterEach, describe, expect, it, vi } from 'vitest'

const calls = vi.hoisted(() => ({ get: vi.fn(), post: vi.fn(), put: vi.fn(), patch: vi.fn() }))
vi.mock('../lib/api', () => ({ default: calls }))

import { askDevicePoint, LOCATION_FAILED, LOCATION_LATE, LOCATION_REFUSED, LOCATION_ROUGH } from './devicePoint'
import {
  LOCATION_LOOKUP_FAILED, LOOK_FURTHER, LOOKUP_FAILED, lineWhileTyping, lookForTown, lookHere, noPageHere, NO_SUCH_PLACE, NO_SUCH_ZIP,
  NO_TOWN_HERE, onlyTown, rowsWhileTyping, statePlaces, townsTitle, TYPE_A_PLACE, WHOLE_ZIP,
} from './findYourTown'
import { NO_STREET_ADDRESS } from './resolvePlace'
import type { PanelOption } from './searchPanel'

const town = (label: string, id: string, kind = 'Town'): PanelOption => ({ label, icon: 'town', url: `/jurisdiction/${id}`, kind })
const city = town('Testville, AL', 'testville_01')
const county = town('Testville County, AL', 'testville_county', 'County')
const other = town('Testville, OH', 'testville_39')
const none = vi.fn(async () => ({ kind: 'none' as const }))
const at = { latitude: 33.1234, longitude: -87.5678 }
const always = () => true

afterEach(() => {
  vi.clearAllMocks()
  vi.unstubAllGlobals()
})

describe('the words in the box, when Enter is pressed', () => {
  it('opens the one town they can mean', async () => {
    expect(await lookForTown('testv', async () => [city])).toEqual({ kind: 'open', url: '/jurisdiction/testville_01' })
    expect(await lookForTown('Testville', async () => [city, county])).toEqual({ kind: 'open', url: '/jurisdiction/testville_01' })
    expect(await lookForTown('testville, oh', async () => [city, other])).toEqual({ kind: 'open', url: '/jurisdiction/testville_39' })
    expect(await lookForTown('00001', async () => [city])).toEqual({ kind: 'open', url: '/jurisdiction/testville_01' })
  })
  it('knows a town by its state’s name too, with its county beside it', async () => {
    for (const typed of ['Testville, AL', 'testville al', 'Testville, Alabama', ' Testville  alabama ']) {
      expect(await lookForTown(typed, async () => [city, county, other])).toEqual({ kind: 'open', url: '/jurisdiction/testville_01' })
    }
    expect(onlyTown([city, county, other], 'Testville, Georgia')).toBeNull()
  })
  it('offers the towns when a name fits several, and never picks one of two with the same name', async () => {
    expect(await lookForTown('Testville', async () => [city, other])).toEqual({ kind: 'choose', title: 'Towns', options: [city, other] })
    expect(onlyTown([city, town('Testville, AL', 'testville_township')], 'Testville, AL')).toBeNull()
  })
  it('asks which one is home only when a ZIP is split between places', async () => {
    const outside = town('Outside a city, in Testville County, AL', 'testville_county', 'County')
    expect(await lookForTown('00001', async () => [city, outside])).toEqual({
      kind: 'choose', title: 'ZIP code 00001 can cover more than one place. Which one is home?', options: [city, outside],
    })
    expect(townsTitle([city], '00001')).toBe('Towns')
  })
  it('looks further for a ZIP or a name the search doesn’t hold, and says so when there is nothing', async () => {
    const loc = { state: 'AL', county: 'Testville County', city: 'Testville' }
    const choose = async () => ({ kind: 'choose' as const, zip: '00002', choices: [{ label: 'Testville, AL', loc }] })
    expect(await lookForTown('00002', async () => [], choose)).toMatchObject({
      kind: 'choose', options: [{ label: 'Testville, AL', url: '/your-town?state=AL&city=Testville' }],
    })
    expect(await lookForTown('00003', async () => [], none)).toEqual({ kind: 'say', line: NO_SUCH_ZIP })
    expect(await lookForTown('zzzz', async () => [], none)).toEqual({ kind: 'say', line: NO_SUCH_PLACE })
  })
  it('opens the list of a state’s places for a state alone', async () => {
    const towns = vi.fn(async () => [town('Alabama, NY', 'alabama_36')])
    expect(await lookForTown('Alabama', towns)).toEqual({ kind: 'open', url: '/jurisdictions?state=AL' })
    expect(towns).not.toHaveBeenCalled()
  })
  it('never looks up a street address or an empty box', async () => {
    const towns = vi.fn(async () => [city])
    expect(await lookForTown('12 Test Road', towns, none)).toEqual({ kind: 'say', line: NO_STREET_ADDRESS })
    expect(await lookForTown('  ', towns, none)).toEqual({ kind: 'say', line: TYPE_A_PLACE })
    expect(towns).not.toHaveBeenCalled()
    expect(none).not.toHaveBeenCalled()
  })
})

describe('what the page says before anything is pressed, and after', () => {
  it('shows what Enter opens for a state, first, and never says a state was not found', async () => {
    const row = statePlaces('tx')!
    expect(row).toMatchObject({ label: 'All places in Texas', url: '/jurisdictions?state=TX' })
    expect(await lookForTown('tx', async () => [])).toEqual({ kind: 'open', url: row.url })
    expect(rowsWhileTyping('Alabama', [other]).flatMap((g) => g.options.map((o) => o.label))).toEqual(['All places in Alabama', 'Testville, OH'])
    expect(lineWhileTyping('TX', { failed: false, none: true })).toBe('')
    expect(rowsWhileTyping('testv', [city])).toEqual([{ title: 'Towns', options: [city] }])
    expect(rowsWhileTyping('zzzz', [])).toEqual([])
  })
  it('says a name isn’t in our list, and that Enter looks further', () => {
    expect(lineWhileTyping('Testwood', { failed: false, none: true })).toBe(LOOK_FURTHER)
    expect(lineWhileTyping('Testwood', { failed: false, none: false })).toBe('')
    expect(lineWhileTyping('Testwood', { failed: true, none: false })).toBe(LOOKUP_FAILED)
    expect(lineWhileTyping('12 Test Road', { failed: false, none: false })).toBe(NO_STREET_ADDRESS)
    // A whole ZIP our table doesn't hold is being looked up already.
    expect(lineWhileTyping('00002', { failed: false, none: true })).toBe('')
  })
  it('never guesses a city from part of a ZIP, a letter or two', async () => {
    const guess = vi.fn(async () => ({ kind: 'choose' as const, choices: [] }))
    for (const [typed, line] of [['3540', WHOLE_ZIP], ['354011', WHOLE_ZIP], ['a', TYPE_A_PLACE], ['qq', NO_SUCH_PLACE]] as const) {
      expect(await lookForTown(typed, async () => [], guess)).toEqual({ kind: 'say', line })
    }
    expect(await lookForTown('qq', async () => Promise.reject(new Error('down')), guess)).toEqual({ kind: 'say', line: LOOKUP_FAILED })
    expect(guess).not.toHaveBeenCalled()
  })
})

describe('Use my location', () => {
  const answers = (governing: unknown) => calls.post.mockResolvedValue({ data: { governing } })
  it('opens the town the device is in, with the point in a request body and nowhere else', async () => {
    answers({ jurisdiction_id: 'testville_01', name: 'Testville', geoid: '01' })
    const look = await lookHere(always, async () => at)
    expect(look).toEqual({ kind: 'open', url: '/jurisdiction/testville_01' })
    expect(calls.post.mock.calls).toEqual([['/governing-body', at]])
    expect(JSON.stringify(look)).not.toMatch(/33\.1|87\.5/)
  })
  it('follows nothing, saves nothing and turns on no email', async () => {
    answers({ jurisdiction_id: 'testville_01', name: 'Testville', geoid: '01' })
    await lookHere(always, async () => at)
    await lookForTown('Testville', async () => [city])
    // The one write in all of it is the question about the point.
    expect(calls.post.mock.calls.map(([path]) => path)).toEqual(['/governing-body'])
    expect(calls.put).not.toHaveBeenCalled()
    expect(calls.patch).not.toHaveBeenCalled()
  })
  it('says why in one line when there is no town to open', async () => {
    for (const [why, line] of [['refused', LOCATION_REFUSED], ['late', LOCATION_LATE], ['rough', LOCATION_ROUGH], ['failed', LOCATION_FAILED]] as const) {
      expect(await lookHere(always, async () => why)).toEqual({ kind: 'say', line })
    }
    expect(calls.post).not.toHaveBeenCalled()
    answers(null)
    expect(await lookHere(always, async () => at)).toEqual({ kind: 'say', line: NO_TOWN_HERE })
    answers({ jurisdiction_id: null, name: 'Testville', geoid: '01' })
    expect(await lookHere(always, async () => at)).toEqual({ kind: 'say', line: noPageHere('Testville') })
    calls.post.mockRejectedValue(new Error('down'))
    expect(await lookHere(always, async () => at)).toEqual({ kind: 'say', line: LOCATION_LOOKUP_FAILED })
  })
  it('sends nothing once the reader has typed on or left', async () => {
    expect(await lookHere(() => false, async () => at)).toBeNull()
    expect(calls.post).not.toHaveBeenCalled()
  })
  it('tells a refusal from a timeout by the browser’s own codes', async () => {
    const device = (code: number) =>
      vi.stubGlobal('navigator', { geolocation: { getCurrentPosition: (_ok: unknown, no: (e: { code: number }) => void) => no({ code }) } })
    device(1)
    expect(await askDevicePoint()).toBe('refused')
    device(3)
    expect(await askDevicePoint()).toBe('late')
    device(2)
    expect(await askDevicePoint()).toBe('failed')
    vi.stubGlobal('navigator', {})
    expect(await askDevicePoint()).toBe('failed')
  })
})
