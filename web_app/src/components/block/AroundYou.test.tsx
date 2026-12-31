// @vitest-environment jsdom
// "What is around you" (#5864), pressed as a reader would. Every record here is a test stand-in.
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

const post = vi.hoisted(() => vi.fn())
vi.mock('../../lib/api', () => ({ default: { post } }))
vi.mock('./AroundMap', () => ({ default: ({ rows }: { rows: unknown[] }) => <div data-testid="map">{rows.length}</div> }))

import AroundYou from './AroundYou'

const GROUP = '011250101001'
const levels = (crashes: number) => [
  { level: 'block_group', counts: { camera: 2, crash: 0, food: 0, parking: 3 }, known_by_town_only: {}, parking_spaces: 40, parking_areas_with_spaces: 1, bike_miles: null },
  { level: 'place', counts: { camera: 5, crash: crashes, food: 1, parking: 30, nonprofit: 12 }, known_by_town_only: {}, parking_spaces: 400, parking_areas_with_spaces: 9, bike_miles: null },
]
const answer = (body: Record<string, unknown>, over = {}) => {
  const kinds = (body.kinds as string[] | undefined) ?? ['camera']
  return { data: { level: body.level ?? 'block_group', levels: levels(body.since ? 1 : 4), items: [{ kind: kinds[0], id: `${kinds[0]}-1`, name: kinds[0] === 'nonprofit' ? 'Test Helpers' : null, organization_id: kinds[0] === 'nonprofit' ? 'org-1' : null, latitude: kinds[0] === 'nonprofit' ? null : 33.2, longitude: kinds[0] === 'nonprofit' ? null : -87.5, attribution: 'Test source' }], undated: [], wider_only: ['nonprofit'], unavailable: [], newest: { crash: '2024-12-01' }, ...over } }
}

const lastAsk = () => post.mock.calls[post.mock.calls.length - 1]![1]

let root: Root
let box: HTMLDivElement
const settle = async () => {
  for (let i = 0; i < 6; i++) await act(async () => { await new Promise((r) => setTimeout(r, 0)) })
}
const draw = async (area: object = { block_group: GROUP, place: 'testville_1' }) => {
  const qc = new QueryClient({ defaultOptions: { queries: { retryDelay: 0 } } })
  await act(async () => root.render(<QueryClientProvider client={qc}><MemoryRouter><AroundYou area={area} town="Testville" /></MemoryRouter></QueryClientProvider>))
  await settle()
}
const press = async (words: string) => {
  const b = [...box.querySelectorAll('button')].find((x) => x.textContent?.includes(words))
  if (!b) throw new Error(`no button "${words}"`)
  await act(async () => b.click())
  await settle()
}

beforeEach(() => {
  ;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
  post.mockReset()
  post.mockImplementation(async (_url: string, body: Record<string, unknown>) => answer(body))
  box = document.body.appendChild(document.createElement('div'))
  root = createRoot(box)
})
afterEach(() => {
  act(() => root.unmount())
  box.remove()
})

describe('What is around you', () => {
  it('counts each kind in the narrowest area and shows the first on the map', async () => {
    await draw()
    expect(box.textContent).toContain('2 license plate cameras in your neighborhood')
    expect(box.querySelector('[data-testid=map]')?.textContent).toBe('1')
    expect(box.querySelector('[data-testid=around-missing]')?.textContent).toBe('None on record in your neighborhood: food help and fatal crashes.')
    expect(box.textContent).toContain('Nonprofits are known by ZIP code and town only.')
  })

  it('sends the area in the body alone, and never prints it', async () => {
    await draw()
    expect(post.mock.calls.every(([url]) => url === '/my-block')).toBe(true)
    expect(post.mock.calls[0]![1]).toMatchObject({ block_group: GROUP, place: 'testville_1' })
    expect(box.innerHTML).not.toContain(GROUP)
    expect(window.location.href).not.toContain(GROUP)
    expect(JSON.stringify({ ...localStorage, ...sessionStorage })).not.toContain(GROUP)
  })

  it('zooms out to the town, and the words follow', async () => {
    await draw()
    await press('Testville')
    expect(box.textContent).toContain('5 license plate cameras in Testville')
    expect(box.querySelector('[aria-pressed=true]')?.textContent).toBe('Testville')
    expect(lastAsk()).toMatchObject({ level: 'place', kinds: ['camera'] })
  })

  it('says how many parking spaces the map records', async () => {
    await draw()
    await press('Parking')
    expect(box.textContent).toContain('3 parking areas in your neighborhood')
    expect(box.textContent).toContain('40 spaces in the 1 area where the map has the number.')
  })

  it('lists a nonprofit by name, with our page and no spot on the map', async () => {
    await draw()
    await press('Testville')
    await press('Nonprofits')
    expect(box.querySelector('a[href="/organizations/org-1"]')?.textContent).toBe('Test Helpers')
    expect(box.querySelector('[data-testid=map]')).toBeNull()
    expect(box.textContent).toContain('so they are not on the map')
  })

  it('filters fatal crashes by time, and says how recent the newest is', async () => {
    await draw()
    await press('Testville')
    await press('Fatal crashes')
    expect(box.textContent).toContain('4 fatal crashes in Testville')
    expect(box.textContent).toContain('The newest crash we have on record is from December 2024')
    const when = box.querySelector<HTMLSelectElement>('[data-testid=around-when]')!
    await act(async () => {
      Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value')!.set!.call(when, '2024-01-01')
      when.dispatchEvent(new Event('change', { bubbles: true }))
    })
    await settle()
    expect(box.textContent).toContain('1 fatal crash in Testville')
    expect(lastAsk()).toMatchObject({ since: '2024-01-01', kinds: ['crash'] })
  })

  it('says a kind could not be read, not that there is none', async () => {
    post.mockImplementation(async (_u: string, body: Record<string, unknown>) => answer(body, { unavailable: ['parking'] }))
    await draw()
    expect(box.textContent).toContain('Could not be loaded right now: parking.')
    expect(box.querySelector('[data-testid=around-kinds]')?.textContent).not.toContain('Parking')
  })

  it('says so when nothing could be loaded', async () => {
    post.mockRejectedValue(new Error('down'))
    await draw()
    expect(box.querySelector('[role=alert]')?.textContent).toContain('can’t be loaded right now')
  })

  it('shows nothing of the last area while another loads', async () => {
    await draw()
    post.mockReturnValue(new Promise(() => {}))
    const qc = new QueryClient()
    await act(async () => root.render(<QueryClientProvider client={qc}><MemoryRouter><AroundYou area={{ zip: '00000' }} /></MemoryRouter></QueryClientProvider>))
    await settle()
    expect(box.textContent).not.toContain('license plate cameras')
  })
})
