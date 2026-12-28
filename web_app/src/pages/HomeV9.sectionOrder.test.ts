import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { movedHomeSection } from '../utils/homeSections'

// Home is the feed: the reader's place, headline and search, followed topics, meeting cards, suggestions, then How it
// works and Search.
const src = readFileSync(new URL('./HomeV9.tsx', import.meta.url), 'utf8')

describe('home page order', () => {
  it('runs place, headline, followed topics, feed, suggestions, How it works, then Search', () => {
    // Source order is the phone's order.
    const marks = ['<YourPlace', '<HomeHero compact', '<FollowedTopics', '<Feed ', '<SuggestedTopics', '<TaxBillCard', '<MapsCard', '<HomeAbout ', '<SearchSection']
    const at = marks.map((m) => src.indexOf(m))
    expect(at).not.toContain(-1)
    expect([...at].sort((a, b) => a - b)).toEqual(at)
  })

  it('draws the place card once: first on a phone, at the head of the left column on a computer (#5474)', () => {
    const cards = [...src.matchAll(/\{(!?)phone && (?:\(\s*<div className="mb-5">\s*)?<YourPlace /g)]
    expect(cards.map((m) => m[1])).toEqual(['', '!'])
    expect(src.split('<YourPlace ').length - 1).toBe(2)
    // The phone's copy is above the headline; the computer's is inside the left column.
    expect(src.indexOf('{phone && (')).toBeLessThan(src.indexOf('<HomeHero compact'))
    expect(src.indexOf('<aside className="v9-left"')).toBeLessThan(src.indexOf('{!phone && <YourPlace'))
    // The breakpoint is the one the styles use.
    expect(src).toContain("!useMediaQuery('(min-width: 900px)')")
    expect(src).toContain('@media (min-width: 900px)')
  })

  it('has no map and no Data Stories tiles: they are on /maps', () => {
    expect(src).not.toContain('HomeDataStories')
    expect(src).not.toContain('NationalDataStories')
  })

  it('keeps the anchors whose sections are still on home', () => {
    for (const kept of ['', '#search', '#how-it-works', '#impact', '#town']) expect(movedHomeSection(kept)).toBeNull()
  })
})

describe('old links to the map and Data Stories open /maps with the same parameters', () => {
  it.each([
    ['#national', '', '/maps'],
    ['#national', '?story=guns&state=AL', '/maps?story=guns&state=AL'],
    ['#data-stories', '?map_state=GA', '/maps?map_state=GA'],
    ['', '?map_state=GA&county=13121', '/maps?map_state=GA&county=13121'],
  ])('%s %s -> %s', (hash, search, to) => {
    expect(movedHomeSection(hash, search)).toBe(to)
  })

  it('leaves a search, and a place alone, on home', () => {
    expect(movedHomeSection('#search', '?map_state=GA')).toBeNull()
    expect(movedHomeSection('', '?q=zoning&map_state=GA')).toBeNull()
    expect(movedHomeSection('', '?state=AL&city=Testville')).toBeNull()
  })
})
