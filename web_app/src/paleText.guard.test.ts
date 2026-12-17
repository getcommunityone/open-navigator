// #4275: text in these colours fails WCAG AA (4.5 to 1) on the site's light pages. Use gray-500 on white, gray-600 on a
// grey chip, #4f6f6f for the soft teal. USMap's tooltip is dark, where the pale grey is the readable one.
import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join, relative } from 'node:path'
import { describe, expect, it } from 'vitest'

const ROOT = __dirname
const DARK = new Set(['components/USMap.tsx'])
const files = (dir: string): string[] =>
  readdirSync(dir).flatMap((n) => {
    const p = join(dir, n)
    return statSync(p).isDirectory() ? files(p) : /\.tsx?$/.test(n) && !/\.test\.|api\.types\.ts$/.test(n) ? [p] : []
  })
const PALE = /(?<![:\w-])text-gray-400\b|bg-gray-100[^"'`\n]*text-gray-500|#9bb8b8|#6b8a8a|#5d7d7d/

describe('readable text (#4275)', () => {
  it('no page uses a text colour too pale to read', () => {
    const bad = files(ROOT)
      .filter((f) => !DARK.has(relative(ROOT, f)))
      .flatMap((f) => readFileSync(f, 'utf8').split('\n').flatMap((l, i) => (PALE.test(l) ? [`${relative(ROOT, f)}:${i + 1}`] : [])))
    expect(bad).toEqual([])
  })
})
