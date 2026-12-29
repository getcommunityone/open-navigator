import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { movedHomeSection } from '../utils/homeSections'

// Home is two first screens over one feed (#5532). Anyone without an account, or without a town: the picture card (the
// question, the one search box, the weekly email), what people say at meetings, the three tiles, then the feed. A signed-in
// reader with a town: the feed first, then the quotes and the tiles.
const src = readFileSync(new URL('./HomeV9.tsx', import.meta.url), 'utf8')
const page = src.slice(src.indexOf('  const quotesAndTiles = ('))
const at = (mark: string) => page.indexOf(mark)
const inOrder = (marks: string[]) => {
  const places = marks.map(at)
  expect(places).not.toContain(-1)
  expect([...places].sort((a, b) => a - b)).toEqual(places)
}

describe('home page order', () => {
  it('runs the picture card, quotes and tiles, the feed, the cards beside it, How it works, then Search', () => {
    // Source order is the phone's order: the side column comes after the feed.
    inOrder(['<HomeHero\n', '{quotesAndTiles}\n        </>', '<Feed ', '<MyTownsCard', '<WeeklyEmailCard', '<FollowedTopics', '<SuggestedTopics', '<TaxBillCard', '<MoneyMovesTeaser', '<HomeAbout ', '<SearchSection'])
  })

  it('opens on the feed for a signed-in reader with a town, with the quotes and tiles after it', () => {
    inOrder(['{feedFirst ? (', '<h1 className="sr-only">', ') : (', '<HomeHero\n', '<Feed ', '{feedFirst && <div className="pb-8">{quotesAndTiles}</div>}', '<HomeAbout '])
    expect(page.split('{quotesAndTiles}').length - 1).toBe(2)
    expect(src).toContain('const feedFirst = useHomeOpensOnFeed()')
  })

  it('has one heading of the first level in either case, and one #town anchor', () => {
    expect(page.split('<h1').length - 1).toBe(1)
    // The picture card has its own h1 and the anchor; the weekly email card has the anchor when there is no picture card.
    expect(page).toContain('{feedFirst && town && <WeeklyEmailCard ')
  })

  it('draws the picture card, the quotes and the tiles full width, outside the columns, the same on every screen', () => {
    expect(at('<HomeHero\n')).toBeLessThan(at('<div className="v9-feed">'))
    expect(at('<main id="main-content"')).toBeLessThan(at('<HomeHero\n'))
    for (const part of ['<HomeHero', '<HomeQuotes', '<HomeTiles', '<Feed ']) expect(src.split(part).length - 1, part).toBe(1)
    // One layout for every width: nothing is drawn for a phone only, so nothing can be missing on one.
    expect(src).not.toContain('useMediaQuery')
  })

  it('has one column of cards beside the feed', () => {
    expect(src.split('<aside').length - 1).toBe(1)
    inOrder(['<div className="v9-center">', '<Feed ', '<aside className="v9-rail"', '<MyTownsCard'])
  })

  it('draws the Reels strip in the feed, not on the page', () => {
    expect(src).not.toContain('<ReelsStrip')
    expect(readFileSync(new URL('../components/feed/Feed.tsx', import.meta.url), 'utf8').split('<ReelsStrip />').length - 1).toBe(1)
  })

  it('has no map and no Data Stories tiles: they are on /maps', () => {
    expect(src).not.toContain('HomeDataStories')
    expect(src).not.toContain('NationalDataStories')
  })

  it('keeps the anchors whose sections are still on home', () => {
    for (const kept of ['', '#search', '#how-it-works', '#impact', '#town', '#quotes']) expect(movedHomeSection(kept)).toBeNull()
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
