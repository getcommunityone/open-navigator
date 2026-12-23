import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import routes from '../../data/seo/routes.json'
import { GUIDES, GUIDE_GROUPS } from './guides'
import HowItWorks from './HowItWorks'
import HowItWorksGuide from './HowItWorksGuide'

const render = (path: string) =>
  renderToStaticMarkup(
    <MemoryRouter initialEntries={[path]}>
      <Routes>
        <Route path="/how-it-works" element={<HowItWorks />} />
        <Route path="/how-it-works/:guide" element={<HowItWorksGuide />} />
      </Routes>
    </MemoryRouter>,
  )

describe('How it works pages (#4239)', () => {
  it('lists every guide once, linked to its own address, with a Home breadcrumb and nav-aligned titles (#5166, #5177)', () => {
    const html = render('/how-it-works?state=AL&city=Tuscaloosa')
    expect(GUIDE_GROUPS.flatMap((g) => g.slugs).sort()).toEqual(GUIDES.map((g) => g.slug).sort())
    expect(html).toContain('data-testid="how-it-works-crumbs"')
    expect(html).toMatch(/<a[^>]*href="\/\?state=AL&amp;city=Tuscaloosa"[^>]*>Home<\/a>/)
    expect(html).toContain('aria-current="page"')
    expect(html).toContain('How to use Topics / Stories')
    expect(html).toContain('How to use Your Town')
    for (const g of GUIDES) expect(html).toContain(`href="/how-it-works/${g.slug}?state=AL&amp;city=Tuscaloosa"`)
    for (const to of ['/about', '/corrections', '/explore', '/developers', '/chat']) {
      expect(html).toContain(`href="${to}?state=AL&amp;city=Tuscaloosa"`)
    }
  })

  it('opens each guide with its title and one action', () => {
    for (const g of GUIDES) {
      const html = render(`/how-it-works/${g.slug}`)
      expect(html.match(/<h1/g)).toHaveLength(1)
      expect(html).toContain(`href="${g.action.to}"`)
      expect(html.match(/rounded-full/g)).toHaveLength(1)
    }
  })

  it('says so, and links back, for a guide that does not exist', () => {
    const html = render('/how-it-works/nope')
    expect(html).toContain('have that guide')
    expect(html).toContain('href="/how-it-works"')
  })

  it('gives every page a title and description for search engines', () => {
    const listed = new Map(routes.routes.map((r) => [r.path, r]))
    expect(listed.get('/how-it-works')?.title).toBe('How it works')
    for (const g of GUIDES) expect(listed.get(`/how-it-works/${g.slug}`)).toMatchObject({ title: g.title, description: g.summary })
  })

  it('explains the counting rules with the numbers the code uses', () => {
    const read = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8')
    const key = read('../../components/home/readingKey.ts')
    expect(key).toMatch(/DIVIDED_FLOOR = 0\.3/)
    expect(key).toMatch(/DIVIDED_MIN_RESIDENTS = 5/)
    expect(read('../../../../api/routes/topic_timeline.py')).toMatch(/MIN_RECORDED_MEETINGS = 20/)
    const html = render('/how-it-works/counting')
    expect(html).toContain('at least 5 residents')
    expect(html).toContain('at least 30%')
    expect(html).toContain('at least 20 recorded meetings')
  })
})
