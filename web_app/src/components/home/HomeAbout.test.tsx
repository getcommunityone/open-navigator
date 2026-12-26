// @vitest-environment node
// #5418: Start Exploring opens the Data Maps Explorer. There is no DOM in these tests, so this reads the source.
import { readFileSync } from 'node:fs'
import { expect, it } from 'vitest'

it('opens the Data Maps Explorer from Start Exploring', () => {
  const source = readFileSync(new URL('./HomeAbout.tsx', import.meta.url), 'utf8')
  expect(source).toMatch(/navigate\(DATA_EXPLORER_ENTRY\)\}[\s\S]*?Start Exploring/)
})
