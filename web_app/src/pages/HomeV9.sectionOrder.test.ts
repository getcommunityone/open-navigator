import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

// #4137 (owner, 2026-12-16): scrolling down the home page goes in the header's order, with search at the bottom.
const src = readFileSync(new URL('./HomeV9.tsx', import.meta.url), 'utf8')

describe('home page section order (#4137)', () => {
  it('runs Data stories, Your town, How it works, then search last', () => {
    const marks = ['<HomeDataStories ', '<section id="places"', '<section id="how-it-works"', '<section id="impact"', '<section id="search"']
    const at = marks.map((m) => src.indexOf(m))
    expect(at).not.toContain(-1)
    expect([...at].sort((a, b) => a - b)).toEqual(at)
    expect(src.indexOf('<section', at[at.length - 1]! + 1)).toBe(-1)
  })

  it('gives each of the three sections one door to its own page (#4138)', () => {
    const doors = [...src.matchAll(/<HomeDoor to=(?:"([^"]+)"|\{`([^`]+)`\})/g)].map((m) => m[1] ?? m[2])
    expect(doors).toEqual(['/stories${doorQuery}', '/your-town${doorQuery}', '/how-it-works'])
  })
})
