import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { movedHomeSection } from '../utils/homeSections'

// #4138 (owner's usability brief, 2026-12-16): home says what the site is for, finds the reader's town, then teases.
const src = readFileSync(new URL('./HomeV9.tsx', import.meta.url), 'utf8')

describe('home page section order (#4138)', () => {
  it('runs the reader’s town, the country, how it works and search, in the menu’s order', () => {
    const marks = ['<div id="town"', '<div id="national"', '<section id="places"', '<HomeAbout ', '<SearchSection']
    const at = marks.map((m) => src.indexOf(m))
    expect(at).not.toContain(-1)
    expect([...at].sort((a, b) => a - b)).toEqual(at)
  })

  it('keeps every section anchor on home (#5277)', () => {
    for (const kept of ['', '#data-stories', '#places', '#how-it-works', '#impact', '#search']) expect(movedHomeSection(kept)).toBeNull()
  })

  it('stops the story section at the header, not under it (#4307)', () => {
    const story = readFileSync(new URL('../components/home/HomeDataStories.tsx', import.meta.url), 'utf8')
    const section = story.match(/<section id="data-stories"[^>]*>/)?.[0] ?? ''
    expect(section).toContain("scrollMarginTop: 'var(--site-header-h, 104px)'")
  })
})
