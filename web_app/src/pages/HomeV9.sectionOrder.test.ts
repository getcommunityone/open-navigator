import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { movedHomeSection } from '../utils/homeSections'

// Which Home a reader gets is `homeShape` (utils/feed.test.ts, #5566). Here: what each one is made of, in what order.
const read = (path: string) => readFileSync(new URL(path, import.meta.url), 'utf8')
const src = read('./HomeV9.tsx')
const feed = read('../components/feed/HomeFeed.tsx')
const page = src.slice(src.indexOf('  return (\n    <div className="v9 font-body"'))
const inOrder = (text: string, marks: string[]) => {
  const places = marks.map((m) => text.indexOf(m))
  expect(places, marks.join(' | ')).not.toContain(-1)
  expect([...places].sort((a, b) => a - b)).toEqual(places)
}
const short = page.slice(page.indexOf("{shape === 'short' ? ("), page.indexOf("{shape === 'wait' ||"))

describe('Home with no town known', () => {
  it('is the picture card, Top-10 viral moments, what people are talking about, the Reels and Maps tiles, and a link to the whole country', () => {
    inOrder(page, ['<HomeHero\n', "{shape === 'short' ? (", '<HomeViral />', '<HomeTalking topics={talkingTopics(live)}', '<HomeTiles town={null}', 'data-testid="home-quiet-links"', '<NeutralLineNote', '<SiteFooter'])
    // The whole country's decisions have no other link this reader sees, so they keep one under the tiles.
    expect(short).toContain('<Link to={NATIONAL_HREF}')
  })

  it('has no feed and no quotes, and asks for the weekly email once, in the picture card', () => {
    for (const part of ['<HomeFeed', '<HomeQuotes', 'WeeklyBox', 'NewsletterSignup', 'MoneyMovesTeaser']) expect(short, part).not.toContain(part)
    expect(short).toContain('photo={null} short />')
  })

  it('sends an old link to its quotes to the page that has them all', () => {
    expect(src).toContain("if (shape === 'short' && routerLocation.hash === '#quotes') return <Navigate to={SAY_PATH} replace />")
  })
})

describe('Home with a town, or National', () => {
  it('has the feed first, then the quotes and the tiles', () => {
    const rest = page.slice(page.indexOf("{shape === 'wait' ||"))
    inOrder(rest, ['<HomeFeed\n', '<HomeQuotes state={homeState(', '<HomeTiles '])
    for (const part of ['<HomeQuotes ', '<HomeTiles ']) expect(rest.split(part).length - 1, part).toBe(1)
  })

  it('takes a reader who asked for the weekly email first to their town’s box, and only once they have a town', () => {
    expect(src).toContain("useSettleAt(wantsWeekly && town && shape === 'feed' ? WEEKLY_ANCHOR")
    expect(src).toContain('weeklyAsked={wantsWeekly}')
    expect(feed).toContain('asked={weeklyAsked} onAsk={onWeekly}')
  })

  it('has beside it the next meetings, the weekly email (#5861), how officials voted (#5633), one card for the towns and topics followed (#5628), and the shortcuts', () => {
    inOrder(feed, ['<aside className="v9-rail"', '{!narrow && first}', '{!narrow && weekly}', '{!narrow && last}', '<FollowCard>', '<MyTownsCard', '<FollowedTopics', '<SuggestedTopics', '</FollowCard>', '<Shortcuts', '<MoneyMovesTeaser'])
  })

  it('has the next meetings first, and the votes first when there is no meeting on record (#5798)', () => {
    expect(feed).toContain('const [first, last] = coming.none ? [votes, next] : [next, votes]')
  })

  it('draws the weekly email and the next meetings once: on a phone, under the first decision, and the votes under the second', () => {
    expect(feed).toContain('afterFirst: narrow ? <>{weekly}{coming.none ? null : next}</> : null, afterSecond: narrow ? <>{votes}{coming.none ? next : null}</> : null')
    for (const part of ['<WeeklyBox ', '<NextMeetings ', '<VotesCard ']) expect(feed.split(part).length - 1, part).toBe(1)
    // The two columns become one at the same width as the page's own CSS.
    expect(feed).toContain("const NARROW = '(max-width: 899px)'")
    expect(src).toContain('@media (min-width: 900px) {\n  .v9 .v9-feed { grid-template-columns')
  })

  it('has no picture card for a signed-in reader with a town: their search is in the header', () => {
    inOrder(page, ['{feedFirst ? (', '<h1 className="sr-only">', ') : (', '<HomeHero\n'])
    expect(src).toContain('const feedFirst = useHomeOpensOnFeed()')
  })
})

describe('home page order', () => {
  it('has one heading of the first level in either case', () => {
    expect(page.split('<h1').length - 1).toBe(1)
  })

  it('repeats nothing that has a page of its own: How it works, our mission, Search', () => {
    for (const gone of ['HomeAbout', 'SearchSection', 'TaxBillCard']) expect(src).not.toContain(gone)
  })

  it('draws the Reels strip in the feed, not on the page', () => {
    expect(src).not.toContain('<ReelsStrip')
    expect(read('../components/feed/Feed.tsx').split('<ReelsStrip />').length - 1).toBe(1)
  })

  it('has no map and no Data Stories tiles: they are on /maps', () => {
    expect(src).not.toContain('HomeDataStories')
    expect(src).not.toContain('NationalDataStories')
  })

  it('keeps the anchors whose sections are still on home', () => {
    for (const kept of ['', '#town', '#quotes']) expect(movedHomeSection(kept)).toBeNull()
  })
})

describe('old links to sections that are pages now open those pages', () => {
  it.each([
    ['#national', '', '/maps'],
    ['#national', '?story=guns&state=AL', '/maps?story=guns&state=AL'],
    ['#data-stories', '?map_state=GA', '/maps?map_state=GA'],
    ['', '?map_state=GA&county=13121', '/maps?map_state=GA&county=13121'],
    // Home no longer repeats Search, How it works and our mission (#5566).
    ['#search', '?state=AL&city=Testville&q=zoning', '/search?state=AL&city=Testville&q=zoning'],
    ['', '?q=zoning&map_state=GA', '/search?q=zoning&map_state=GA'],
    ['#how-it-works', '?state=AL', '/about'],
    ['#impact', '', '/about#impact'],
  ])('%s %s -> %s', (hash, search, to) => {
    expect(movedHomeSection(hash, search)).toBe(to)
  })

  it('leaves a place, and the feed’s own filters, on home', () => {
    for (const q of ['?state=AL&city=Testville', '?scope=national&feed=split', '?topic=housing-and-zoning', '?town=t_1']) expect(movedHomeSection('', q), q).toBeNull()
  })
})
