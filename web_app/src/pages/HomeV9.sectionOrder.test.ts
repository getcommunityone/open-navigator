import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { movedHomeSection } from '../utils/homeSections'

// #5385 (owner, 2026-12-25): home is one page with no map: town, National, How it works, Search.
const src = readFileSync(new URL('./HomeV9.tsx', import.meta.url), 'utf8')

describe('home page section order (#5385)', () => {
  it('runs the town, National, How it works, then Search', () => {
    const marks = ['id="town"', 'id="national"', '<NationalDataStories />', '<HomeAbout />', '<SearchSection']
    const at = marks.map((m) => src.indexOf(m))
    expect(at).not.toContain(-1)
    expect([...at].sort((a, b) => a - b)).toEqual(at)
  })

  it('has no map', () => {
    expect(src).not.toContain('HomeDataStories')
  })

  it('keeps the old anchors on home, where their sections are again', () => {
    for (const kept of ['', '#search', '#how-it-works', '#impact', '#places']) expect(movedHomeSection(kept)).toBeNull()
  })
})
