// Release review v1.0.0-rc.1 (2026-12-18): /explore names its paths in plain words, makes no unbacked claim ("Most
// reported"), uses neutral verbs (#4493), and dates its live counts.
import type { ReactElement } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it } from 'vitest'
import Explore from './Explore'
import { HOME_QUICK_NAV_FLYOUTS } from '../data/homeQuickNavFlyouts'
import { PLAN_DEFINE_SUCCESS_BY_BRANCH, PLAN_IDENTIFY_ALLIES_BY_BRANCH, PLAN_PATH_BRANCH_OPTIONS } from '../data/exploreActionPhases'

function render(ui: ReactElement, stats?: object | null): string {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false, staleTime: Infinity } } })
  if (stats !== undefined) qc.setQueryData(['national-stats'], stats)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter>{ui}</MemoryRouter>
    </QueryClientProvider>,
  )
}

const OLD = ['Macro Path', 'Personal Path', 'Professional Path', 'Identify Allies', 'Define Success', 'Most reported', 'Churches', 'fighting', '🔥']

describe('Explore (release review)', () => {
  it('shows none of the old jargon, unbacked claims or loaded words', () => {
    const html = render(<Explore />, null)
    for (const word of OLD) expect(html, word).not.toContain(word)
    expect(html).toContain('Get help for me')
    expect(html).toContain('Change something in my community')
    expect(html).toContain('Tools for my work')
  })

  it('keeps the same plain words in the plan data every branch draws from', () => {
    const text = JSON.stringify([PLAN_PATH_BRANCH_OPTIONS, PLAN_IDENTIFY_ALLIES_BY_BRANCH, HOME_QUICK_NAV_FLYOUTS])
    for (const word of OLD) expect(text, word).not.toContain(word)
  })

  it('dates the live counts when the rollup says when it was built', () => {
    const html = render(<Explore />, { events: 356679, last_updated: '2026-12-16T03:13:14Z' })
    expect(html).toContain('Counts as of December 16, 2026')
  })

  it('shows no date without one, or without any live count', () => {
    expect(render(<Explore />, { events: 356679 })).not.toContain('Counts as of')
    expect(render(<Explore />, { last_updated: '2026-12-16T03:13:14Z' })).not.toContain('Counts as of')
    expect(render(<Explore />, null)).not.toContain('Counts as of')
  })
})

describe('every plan branch (#5243)', () => {
  // "Get help for me" pointed at cards that no longer exist, and drawing them stopped the page.
  it.each(PLAN_PATH_BRANCH_OPTIONS.map((o) => o.branch))('%s has only real cards, each with a page to open', (id) => {
    const cards = [...PLAN_IDENTIFY_ALLIES_BY_BRANCH[id].cards, ...PLAN_DEFINE_SUCCESS_BY_BRANCH[id].cards]
    expect(cards.length).toBeGreaterThan(0)
    for (const card of cards) expect(card?.path, id).toMatch(/^(\/|https:)/)
  })
})
