import { readFileSync } from 'node:fs'
import { expect, it } from 'vitest'

// #2857: on a wide screen every home topic gets the compact KPI rows above the hover slot, as data centers does (#2712).
// The tall card grid (HomeOutcomesScroller column) pushed the hover card and its video below the first screen.
it('home topic cards get the compact KPI rows, not the tall card grid', () => {
  const src = readFileSync(new URL('./HomeDataStories.tsx', import.meta.url), 'utf8')
  // #3089: three to a line, so the video under them is in the first screen.
  expect(src).toMatch(/const factsColumn = <HomeKpiRows \{\.\.\.factsProps\} layout="grid" \/>/)
  expect(src).not.toMatch(/<HomeOutcomesScroller \{\.\.\.factsProps\} column \/>/)
})
