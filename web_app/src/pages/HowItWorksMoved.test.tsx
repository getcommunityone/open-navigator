// #5845: How it works is off the site. Its old addresses still open something useful.
import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import routes from '../data/seo/routes.json'
import { HOW_WE_USE_AI_URL } from '../utils/docsLinks'
import { howItWorksMovedTo } from '../utils/howItWorksMoved'
import HowItWorksMoved from './HowItWorksMoved'

const read = (p: string) => readFileSync(new URL(p, import.meta.url), 'utf8')

describe('the old How it works addresses (#5845)', () => {
  it.each([
    ['/how-it-works', '/about'],
    ['/how-it-works/questions', '/about'],
    ['/how-it-works/nope', '/about'],
    ['/how-it-works/data-stories', '/stories'],
    ['/how-it-works/your-town', '/your-town'],
    ['/how-it-works/search', '/search'],
  ])('%s opens %s', (from, to) => {
    expect(howItWorksMovedTo(from.split('/')[2] ?? '')).toEqual({ page: to })
  })

  it.each(['ai', 'sources', 'counting', 'coverage', 'editorial-standards'])('%s links the technical page', (guide) => {
    const html = renderToStaticMarkup(
      <MemoryRouter initialEntries={[`/how-it-works/${guide}`]}>
        <Routes><Route path="/how-it-works/:guide" element={<HowItWorksMoved />} /></Routes>
      </MemoryRouter>,
    )
    expect(html).toContain(`href="${HOW_WE_USE_AI_URL}"`)
    expect(html).not.toContain('href="/how-it-works')
  })

  it('leaves none of them in the sitemap', () => {
    expect(routes.routes.filter((r) => r.path.startsWith('/how-it-works'))).toEqual([])
  })

  it('the technical page exists and gives the counting rules with the numbers the code uses', () => {
    const page = read('../../../web_docs/docs/legal/how-we-use-ai-and-records.md').replace(/\s+/g, ' ')
    const key = read('../components/home/readingKey.ts')
    expect(key).toMatch(/DIVIDED_FLOOR = 0\.3/)
    expect(key).toMatch(/DIVIDED_MIN_RESIDENTS = 5/)
    expect(read('../../../api/routes/topic_timeline.py')).toMatch(/MIN_RECORDED_MEETINGS = 20/)
    expect(page).toContain('at least 5 residents')
    expect(page).toContain('at least 30%')
    expect(page).toContain('at least 20 recorded meetings')
  })
})
