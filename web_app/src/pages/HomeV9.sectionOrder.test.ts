import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { movedHomeSection } from '../utils/homeSections'

// #4138 (owner's usability brief, 2026-12-16): home says what the site is for, finds the reader's town, then teases.
const src = readFileSync(new URL('./HomeV9.tsx', import.meta.url), 'utf8')

describe('home page section order (#4138)', () => {
  it('runs the town box, the story map, the meetings, taxes, spending, then how we know', () => {
    const marks = ['<HomeHero ', '<HomeDataStories ', '<section id="places"', '<MoneyHookBanner />', '<MoneyMovesTeaser', 'home-trust-h']
    const at = marks.map((m) => src.indexOf(m))
    expect(at).not.toContain(-1)
    expect([...at].sort((a, b) => a - b)).toEqual(at)
  })

  it('sends the old anchors of moved sections to their pages, and keeps the place for a search', () => {
    expect(movedHomeSection('#search', '?state=AL&city=Tuscaloosa')).toBe('/search?state=AL&city=Tuscaloosa')
    expect(movedHomeSection('#how-it-works', '?state=AL')).toBe('/how-it-works')
    expect(movedHomeSection('#impact')).toBe('/about#impact')
    for (const kept of ['', '#data-stories', '#places']) expect(movedHomeSection(kept)).toBeNull()
    expect(src).toContain('id="places"')
  })

  it('stops the story section at the header, not under it (#4307)', () => {
    const story = readFileSync(new URL('../components/home/HomeDataStories.tsx', import.meta.url), 'utf8')
    const section = story.match(/<section id="data-stories"[^>]*>/)?.[0] ?? ''
    expect(section).toContain("scrollMarginTop: 'var(--site-header-h, 104px)'")
  })
})
