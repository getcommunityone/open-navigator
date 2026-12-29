import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { movedHomeSection } from '../utils/homeSections'

// Home is the feed: the band (headline, the one search box, the weekly email), what people say at meetings, the meeting clips, the reader's place and followed topics,
// meeting cards, suggestions, then How it works and Search.
const src = readFileSync(new URL('./HomeV9.tsx', import.meta.url), 'utf8')

describe('home page order', () => {
  it('runs the band, place, followed topics, feed, suggestions, How it works, then Search', () => {
    // Source order is the phone's order.
    const marks = ['<HomeHero\n', '<HomeQuotes', '<ReelsStrip layout="row"', '<YourPlace', '<FollowedTopics', '<Feed ', '<ReelsStrip layout="column"', '<SuggestedTopics', '<TaxBillCard', '<MapsCard', '<HomeAbout ', '<SearchSection']
    const at = marks.map((m) => src.indexOf(m))
    expect(at).not.toContain(-1)
    expect([...at].sort((a, b) => a - b)).toEqual(at)
  })

  it('draws the band first and full width, outside the columns, the same on every screen (#5484)', () => {
    const band = src.indexOf('<HomeHero\n')
    expect(band).toBeGreaterThan(-1)
    expect(band).toBeLessThan(src.indexOf('<div className="v9-feed">'))
    expect(src.indexOf('<main id="main-content"')).toBeLessThan(band)
    expect(src.split('<HomeHero').length - 1).toBe(1)
    // One layout for every width: nothing is drawn for a phone only, so nothing can be missing on one.
    expect(src).not.toContain('useMediaQuery')
    expect(src).not.toContain('v9-head')
  })

  it('draws the quotes row once, right under the band and before the clips, outside the columns (#5492)', () => {
    const quotes = src.indexOf('<HomeQuotes />')
    expect(quotes).toBeGreaterThan(src.indexOf('<HomeHero\n'))
    expect(quotes).toBeLessThan(src.indexOf('<ReelsStrip layout="row"'))
    expect(quotes).toBeLessThan(src.indexOf('<div className="v9-feed">'))
    expect(src.split('<HomeQuotes').length - 1).toBe(1)
  })

  it('draws the meeting clips twice from one component: a row under the band, a card in the right column (#5487)', () => {
    const row = src.indexOf('<ReelsStrip layout="row"')
    expect(row).toBeGreaterThan(src.indexOf('<HomeHero\n'))
    expect(row).toBeLessThan(src.indexOf('<div className="v9-feed">'))
    expect(src.indexOf('<aside className="v9-right"')).toBeLessThan(src.indexOf('<ReelsStrip layout="column"'))
    expect(src.split('<ReelsStrip ').length - 1).toBe(2)
  })

  it('draws the place card once, at the head of the left column', () => {
    expect(src.split('<YourPlace ').length - 1).toBe(1)
    expect(src.indexOf('<aside className="v9-left"')).toBeLessThan(src.indexOf('<YourPlace '))
    expect(src.indexOf('<YourPlace ')).toBeLessThan(src.indexOf('<FollowedTopics'))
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
