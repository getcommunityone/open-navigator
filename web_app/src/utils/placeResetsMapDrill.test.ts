import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { searchAfterPick, searchForNational, searchForScope } from './headerPlace'

// #2337: the map's own drill (`map_state`, #2304) belongs to the place it was opened on. Any place or level change clears it,
// so the map follows the place chosen instead of staying on the state the reader had zoomed into.
const sp = (s: string) => new URLSearchParams(s)
const saved = { state: 'AL', city: 'Tuscaloosa' } as Parameters<typeof searchForScope>[3]

describe('a place change resets the map drill (#2337)', () => {
  it('a header or home pick drops map_state', () => {
    expect(searchAfterPick('/', sp('map_state=GA'), { state: 'AL', city: '' }).has('map_state')).toBe(false)
    expect(searchAfterPick('/stories/guns', sp('state=TX&map_state=GA&screen=overview'), { state: 'AL' }).toString()).toBe('screen=overview&state=AL')
  })

  // #5597: this map reads its state from `map_state` alone. With it dropped and `state` written, the header named the new town
  // over a map of the whole country.
  it('a header pick on the Local government map opens that town’s state on it', () => {
    const map = '/data-explorer/map/us/2024/median_household_income'
    expect(searchAfterPick(map, sp('meeting=data-centers&map_state=GA&county=13121'), { state: 'AL', city: 'Tuscaloosa' }).toString()).toBe('meeting=data-centers&map_state=AL')
    expect(searchAfterPick(map, sp('cameras=1'), { state: 'AL', city: 'Tuscaloosa' }).toString()).toBe('cameras=1&map_state=AL')
    // The community map keeps `state`.
    expect(searchAfterPick(map, sp('state=GA'), { state: 'AL', city: '' }).toString()).toBe('state=AL')
  })

  it('National, on home and on a story, drops map_state', () => {
    expect(searchForNational('/', sp('map_state=GA'), true)?.has('map_state')).toBe(false)
    expect(searchForNational('/stories/guns', sp('state=AL&map_state=GA'), true)?.toString()).toBe('')
  })

  it('the phone scope toggle drops map_state', () => {
    expect(searchForScope('/', sp('map_state=GA'), 'national', saved).has('map_state')).toBe(false)
    expect(searchForScope('/stories/guns', sp('map_state=GA'), 'place', saved).has('map_state')).toBe(false)
  })

  // #5385: home has no map and no level switch of its own, so it has no place setter left to check.
  it('the /stories place setter drops map_state', () => {
    const stories = readFileSync(new URL('../pages/DataStories.tsx', import.meta.url), 'utf8')
    const apply = stories.match(/const applyPlace = useCallback\([\s\S]*?\n {2}\)\n/)
    expect(apply?.[0]).toMatch(/\.delete\(MAP_STATE_PARAM\)/)
  })
})
