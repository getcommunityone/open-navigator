import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import * as newsletter from '../../utils/newsletter'

vi.mock('../../hooks/usePlacePick', () => ({ usePlacePick: () => () => {} }))
vi.mock('../../hooks/useTopicStories', () => ({ useTopicStories: () => ({ live: [] }) }))
vi.mock('../../hooks/useSearchSuggestions', () => ({ useSearchSuggestions: () => ({ panel: [], loading: false }) }))

import HomeHero from './HomeHero'

describe('first-screen follow action (#5342)', () => {
  it('exports FOLLOW_UPDATES_LABEL from newsletter.ts', () => {
    expect((newsletter as Record<string, unknown>).FOLLOW_UPDATES_LABEL).toBe('Get weekly updates')
  })

  it('the top of home offers the weekly email as one button, with no email field before it is pressed (#5484)', () => {
    // #5385 kept the weekly email out of the top. The owner asked on 2026-12-28 for the prototypes' top, which has it.
    const html = renderToStaticMarkup(
      <QueryClientProvider client={new QueryClient()}>
        <MemoryRouter>
          <HomeHero photo={null} town={null} />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    expect(html).toContain('What is your local government deciding?')
    expect(html).toContain('Get your town’s weekly email')
    expect(html).not.toContain(newsletter.FOLLOW_UPDATES_LABEL)
    expect(html).not.toContain('type="email"')
  })

  it('Your Town has one subscribe block, with no second jump button', () => {
    const src = readFileSync(resolve(__dirname, './HomeYourTown.tsx'), 'utf8')
    expect(src).not.toContain('home-email-jump')
    expect(src.match(/<HomeWeekly /g)).toHaveLength(1)
  })

  it('TownMasthead links to #get-weekly on every town route and TownFrontPage anchors #town-follow', () => {
    const layout = readFileSync(resolve(__dirname, '../../pages/town/TownLayout.tsx'), 'utf8')
    const strip = readFileSync(resolve(__dirname, '../place/WeeklyStrip.tsx'), 'utf8')
    const front = readFileSync(resolve(__dirname, '../../pages/town/TownFrontPage.tsx'), 'utf8')
    expect(layout).toContain('<WeeklyStrip place={place}>')
    expect(strip).toContain('data-testid="town-masthead-follow"')
    expect(strip).toContain('FOLLOW_UPDATES_LABEL')
    expect(strip).toContain('GET_WEEKLY_HASH')
    expect(layout).not.toContain("/this-week/${encodeURIComponent(id)}")
    expect(front).toContain('id="town-follow"')
  })
})
