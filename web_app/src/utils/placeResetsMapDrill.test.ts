import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { searchAfterPick, searchForNational } from './headerPlace'

// #2337: the map's own drill (`map_state`, #2304) belongs to the place it was opened on. Any place or level change clears it,
// so the map follows the place chosen instead of staying on the state the reader had zoomed into.
const sp = (s: string) => new URLSearchParams(s)

describe('a place change resets the map drill (#2337)', () => {
  it('a header or home pick drops map_state', () => {
    expect(searchAfterPick('/', sp('map_state=GA'), { state: 'AL', city: '' }).has('map_state')).toBe(false)
    expect(searchAfterPick('/stories/guns', sp('state=TX&map_state=GA&screen=overview'), { state: 'AL' }).toString()).toBe('screen=overview&state=AL')
  })

  it('National, on home and on a story, drops map_state', () => {
    expect(searchForNational('/', sp('map_state=GA'), true)?.has('map_state')).toBe(false)
    expect(searchForNational('/stories/guns', sp('state=AL&map_state=GA'), true)?.toString()).toBe('')
  })

  // /stories widens its place through breadcrumb links built from the place alone (#5177), so they carry no map_state;
  // DataStories.test.tsx checks that on a page opened with map_state.
  // Home has no map or level setter now (#5340): its National section is nationwide whatever the address says.
  it('the home National section ignores map_state', () => {
    const home = readFileSync(new URL('../pages/HomeV9.tsx', import.meta.url), 'utf8')
    expect(home).toContain('const nationwide = useMeetingHighlights({ national: true, stateCode: undefined, city: undefined })')
    const national = home.match(/<div id="national"[\s\S]*?<HomeAbout \/>/)
    expect(national?.[0]).toContain('data={nationwide}')
  })
})
