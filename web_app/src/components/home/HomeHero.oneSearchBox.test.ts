// #5484: Home has one search box. It is the header's own box, drawn in the band at the top of the page, and the header
// draws none there. (Until then the top of home had a second box of its own, which opened home's #search section, #5385.)
import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

const read = (path: string) => readFileSync(new URL(path, import.meta.url), 'utf8')
const hero = read('./HomeHero.tsx')
const header = read('../SiteHeader.tsx')
const home = read('../../pages/HomeV9.tsx')

describe('one search box on home', () => {
  it('the band draws the header’s box, and no form of its own', () => {
    expect(hero.split('<HeaderSearch').length - 1).toBe(1)
    expect(hero).toContain('variant="hero"')
    expect(hero).not.toContain('<form')
    expect(hero).not.toContain('<input')
  })

  it('the header leaves its box out only where home draws it: both read one answer (#5532)', () => {
    expect(header).toContain("const onHome = location.pathname === '/'")
    expect(header).toContain('const searchOnPage = !useHomeOpensOnFeed() && onHome')
    expect(header).toContain('{searchOnPage ? <div className="sh-search-gap" data-testid="header-no-search" aria-hidden="true" /> : <HeaderSearch place={searchPlace} topicId={pageTopicId} />}')
    expect(header.split('<HeaderSearch ').length - 1).toBe(1)
    expect(home).toContain('const feedFirst = useHomeOpensOnFeed()')
    expect(home).toMatch(/\{feedFirst \? \(\s*<h1 className="sr-only">[^<]+<\/h1>\s*\) : \(\s*<>[\s\S]*?<HomeHero\n/)
    // The section that had a box of its own at the end of the page is /search now (#5566).
    expect(home).not.toContain('SearchSection')
  })

  it('home draws no ZIP box of its own: the band’s box takes a ZIP', () => {
    expect(home).not.toContain('FindMyTown')
    expect(read('../feed/FeedRails.tsx')).not.toContain('FindMyTown')
    expect(hero).toContain('onZip=')
  })
})
