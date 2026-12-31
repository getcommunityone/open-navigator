// @vitest-environment node
// "What is around you" (#5864). Every record here is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

const post = vi.hoisted(() => vi.fn())
vi.mock('../../lib/api', () => ({ default: { post } }))

import type { MyBlock, MyBlockItem } from '../../utils/aroundYou'
import { AroundView, ask, settle, type Picks } from './AroundYou'

const GROUP = '011250101001'
const NONE: Picks = { level: null, group: null, since: null }
const data = (over = {}) => ({
  level: 'block_group',
  levels: [
    { level: 'block_group', counts: { camera: 2, crash: 0, food: 0, parking: 3 }, known_by_town_only: {}, parking_spaces: 40, parking_areas_with_spaces: 1, bike_miles: null },
    { level: 'place', counts: { camera: 5, crash: 4, food: 1, parking: 30, nonprofit: 12 }, known_by_town_only: {}, parking_spaces: 400, parking_areas_with_spaces: 9, bike_miles: null },
  ],
  items: [], undated: [], wider_only: ['nonprofit'], unavailable: [], newest: { crash: '2024-12-01' }, ...over,
}) as unknown as MyBlock
const item = (over = {}) => ({ kind: 'camera', id: 'a', name: null, latitude: 33.2, longitude: -87.5, attribution: 'Test source', ...over }) as unknown as MyBlockItem
const draw = (picks: Partial<Picks> = {}, over = {}) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <AroundView heading="What is around you" town="Testville" picks={{ ...NONE, ...picks }} onPick={() => {}} data={data()} pending={false} failed={false} onRetry={() => {}} items={[item()]} listPending={false} listFailed={false} {...over} />
    </MemoryRouter>,
  )
const text = (html: string) => html.replace(/<[^>]+>/g, ' ').replace(/\s+/g, ' ')
const pressed = (html: string) => [...html.matchAll(/aria-pressed="true"[^>]*>(.*?)<\/button>/g)].map((m) => text(m[1]!).trim())

describe('What is around you', () => {
  it('counts each kind in the narrowest area and shows the first', () => {
    const html = draw()
    expect(text(html)).toContain('2 license plate cameras in your neighborhood')
    expect(pressed(html)).toEqual(['Neighborhood', '2 License plate cameras'])
    expect(text(html)).toContain('None on record in your neighborhood: food help and fatal crashes.')
    expect(text(html)).toContain('Nonprofits are known by ZIP code and town only.')
  })

  it('zoomed out to the town, the counts and the words are the town’s', () => {
    const html = draw({ level: 'place' })
    expect(text(html)).toContain('5 license plate cameras in Testville')
    expect(pressed(html)).toEqual(['Testville', '5 License plate cameras'])
    expect(text(html)).not.toContain('in your neighborhood')
  })

  it('says how many parking spaces the map records', () => {
    const html = text(draw({ group: 'parking' }, { items: [item({ kind: 'parking', parking_spaces: 40 })] }))
    expect(html).toContain('3 parking areas in your neighborhood')
    expect(html).toContain('40 spaces in the 1 area where the map has the number.')
  })

  it('lists a nonprofit by name, with our page and no map', () => {
    const html = draw({ level: 'place', group: 'nonprofits' }, { items: [item({ kind: 'nonprofit', name: 'TEST HELPERS', organization_id: 'org-1', latitude: null, longitude: null })] })
    expect(html).toMatch(/<a [^>]*href="\/organizations\/org-1"[^>]*>Test Helpers<\/a>/)
    expect(html).not.toContain('Loading the map')
    expect(text(html)).toContain('so they are not on the map')
  })

  it('offers a time for fatal crashes alone, and says how recent the newest is', () => {
    expect(draw()).not.toContain('around-when')
    const html = draw({ level: 'place', group: 'crashes' }, { items: [item({ kind: 'crash', name: 'TEST ROAD', day: '2024-12-01' })] })
    expect(html).toContain('around-when')
    expect(text(html)).toContain('The newest crash we have on record is from December 2024')
    // With none in the time picked, it says so and the time can be changed; it doesn't jump to another kind.
    const none = draw({ level: 'block_group', group: 'crashes', since: '2024-01-01' })
    expect(text(none)).toContain('No fatal crashes on record in your neighborhood for that time.')
    expect(none).toContain('around-when')
  })

  it('says a kind could not be read, never that there is none', () => {
    const html = text(draw({}, { data: data({ unavailable: ['parking'] }) }))
    expect(html).toContain('Could not be loaded right now: parking areas.')
    expect(html).not.toMatch(/None on record[^.]*parking/)
    const nothing = data({ unavailable: ['camera', 'parking', 'crash', 'food'] })
    expect(text(draw({}, { data: nothing }))).not.toContain('nothing on record')
    expect(draw({}, { data: undefined, failed: true })).toContain('role="alert"')
    expect(text(draw({}, { items: [], listFailed: true }))).toContain('The list could not be loaded right now.')
  })

  it('with nothing on record in the area, says so and offers a wider one', () => {
    const empty = data({ levels: [{ level: 'block_group', counts: { camera: 0, parking: 0 }, known_by_town_only: {} }] })
    expect(text(draw({}, { data: empty }))).toContain('Our maps have nothing on record in your neighborhood yet. Try a wider area.')
  })

  it('sends the area in the body alone, and never prints it', async () => {
    post.mockResolvedValue({ data: data() })
    await ask({ block_group: GROUP, place: 'testville_1' }, { level: 'place', kinds: ['crash'], since: '2024-01-01', limit: 5 }).queryFn()
    expect(post).toHaveBeenCalledWith('/my-block', { block_group: GROUP, place: 'testville_1', level: 'place', kinds: ['crash'], since: '2024-01-01', limit: 5 })
    expect(draw()).not.toContain(GROUP)
  })

  it('keeps the kind picked at another level while it has any there, and a time only for crashes', () => {
    expect(settle(data(), { level: 'place', group: 'parking', since: null }).group?.id).toBe('parking')
    expect(settle(data(), { level: 'block_group', group: 'nonprofits', since: null }).group?.id).toBe('cameras')
    expect(settle(data(), { level: 'place', group: 'crashes', since: '2024-01-01' }).since).toBe('2024-01-01')
    expect(settle(data(), { level: 'place', group: 'parking', since: '2024-01-01' }).since).toBeNull()
  })
})
