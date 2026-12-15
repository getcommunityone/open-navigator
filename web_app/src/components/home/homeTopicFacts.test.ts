import { readFileSync } from 'node:fs'
import { expect, it } from 'vitest'

// #2857: on a wide screen every home topic gets the compact KPI rows above the hover slot, as data centers does (#2712).
// The tall card grid (HomeOutcomesScroller column) pushed the hover card and its video below the first screen.
it('home topic cards get the compact KPI rows, not the tall card grid', () => {
  const src = readFileSync(new URL('./HomeDataStories.tsx', import.meta.url), 'utf8')
  // #3089: three to a line, so the video under them is in the first screen.
  expect(src).toMatch(/const factsColumn = \(\s*<HomeKpiRows\s+\{\.\.\.factsProps\}[\s\S]*?layout="grid"\s*\/>/)
  expect(src).not.toMatch(/<HomeOutcomesScroller \{\.\.\.factsProps\} column \/>/)
})

// #3687, #2630: the rows are on the page from the first frame on a drilled state too, not only once its map has loaded.
it('the KPI rows do not wait for the drilled map', () => {
  const home = readFileSync(new URL('./HomeDataStories.tsx', import.meta.url), 'utf8')
  const card = readFileSync(new URL('./HomeTopicStoryCard.tsx', import.meta.url), 'utf8')
  expect(home).toContain('{!phone && factsColumn}')
  expect(card).toContain('{!phone && whatNext}')
  expect(readFileSync(new URL('./HomeOutcomesScroller.css', import.meta.url), 'utf8')).toContain('.home-kpi-rows:has(~ .map-card-slot [data-home-kpis]) { display: none; }')
})
