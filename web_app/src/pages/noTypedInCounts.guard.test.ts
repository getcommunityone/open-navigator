// Release review v1.0.0-rc.1 (2026-12-18): pages showed stale typed-in catalogue sizes ("925 jurisdictions", "43,726
// nonprofits", "6,913 meeting pages"). Counts come from the API or aren't shown (CLAUDE.md, "No Fabricated Data").
import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { expect, it } from 'vitest'

const PAGES = __dirname
const STALE = /\b925 |43,726|6,913/

function sources(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
    e.isDirectory() ? sources(join(dir, e.name)) : /\.tsx?$/.test(e.name) && !/\.test\.tsx?$/.test(e.name) ? [join(dir, e.name)] : [],
  )
}

it('no page shows a typed-in catalogue count', () => {
  const left = sources(PAGES).filter((f) => STALE.test(readFileSync(f, 'utf8')))
  expect(left.map((f) => f.slice(PAGES.length + 1))).toEqual([])
})
