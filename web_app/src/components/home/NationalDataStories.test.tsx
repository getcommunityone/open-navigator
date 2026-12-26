// @vitest-environment node
// #5426: Home lists only stories that open. There is no DOM in these tests, so this reads the source.
import { readFileSync } from 'node:fs'
import { expect, it } from 'vitest'

it('draws no Coming soon cards on Home', () => {
  const source = readFileSync(new URL('./NationalDataStories.tsx', import.meta.url), 'utf8')
  expect(source).not.toMatch(/coming soon|data-status="soon"/i)
  expect(source).toContain("cards.filter((c) => c.status === 'live' && c.story)")
})
