import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import * as newsletter from '../../utils/newsletter'

vi.mock('../../hooks/usePlacePick', () => ({ usePlacePick: () => () => {} }))

import HomeHero from './HomeHero'

describe('first-screen follow action (#5342)', () => {
  it('exports FOLLOW_UPDATES_LABEL from newsletter.ts', () => {
    expect((newsletter as Record<string, unknown>).FOLLOW_UPDATES_LABEL).toBe('Get weekly updates')
  })

  it('HomeHero (national / no saved town) renders the first-screen follow button', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <HomeHero town={null} query="" />
      </MemoryRouter>,
    )
    expect(html).toContain('data-testid="first-screen-follow"')
    expect(html).toContain('Get weekly updates')
  })

  it('HomeYourTown uses the same label on its jump button', () => {
    const src = readFileSync(resolve(__dirname, './HomeYourTown.tsx'), 'utf8')
    expect(src).toContain('data-testid="home-email-jump"')
    expect(src).toContain('FOLLOW_UPDATES_LABEL')
  })

  it('TownMasthead links to #get-weekly on every town route and TownFrontPage anchors #town-follow', () => {
    const layout = readFileSync(resolve(__dirname, '../../pages/town/TownLayout.tsx'), 'utf8')
    const front = readFileSync(resolve(__dirname, '../../pages/town/TownFrontPage.tsx'), 'utf8')
    expect(layout).toContain('data-testid="town-masthead-follow"')
    expect(layout).toContain('FOLLOW_UPDATES_LABEL')
    expect(layout).toContain('GET_WEEKLY_HASH')
    expect(layout).not.toContain("/this-week/${encodeURIComponent(id)}")
    expect(front).toContain('id="town-follow"')
  })
})
