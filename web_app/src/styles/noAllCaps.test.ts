import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join, relative, sep } from 'node:path'
import { describe, expect, it } from 'vitest'

// #2456: no served page shows text forced into all capitals. Source strings stay in sentence case.
const SRC = join(__dirname, '..')

const EXCLUDED = [
  // Temporary allowlist: QuoteCard is being reworked and will drop its caps (#2450).
  'components/stance/QuoteCard.tsx',
  'components/stance/QuoteCard.css',
  // The owner's brief sets the one small "Our Town" label over the town's name in capitals (#4326).
  'components/PlacePhotoHeader.css',
  // The owner's mock-up sets the event date block and kind badges in capitals (#4387).
  'components/place/LocalEventList.css',
  // The owner's card design sets the small subject label over a story's headline in capitals (#4369).
  'components/place/StoryCard.css',
]

function walk(dir: string, out: string[] = []): string[] {
  for (const name of readdirSync(dir)) {
    const p = join(dir, name)
    if (statSync(p).isDirectory()) walk(p, out)
    else out.push(p)
  }
  return out
}

function offenders(): string[] {
  const hits: string[] = []
  for (const file of walk(SRC)) {
    const rel = relative(SRC, file).split(sep).join('/')
    if (EXCLUDED.some((e) => rel === e || rel.startsWith(e))) continue
    if (/\.test\.tsx?$/.test(rel)) continue
    const isCss = rel.endsWith('.css')
    const isTs = /\.tsx?$/.test(rel)
    if (!isCss && !isTs) continue
    readFileSync(file, 'utf8').split('\n').forEach((line, i) => {
      if (isCss && /text-transform:\s*uppercase/.test(line)) hits.push(`${rel}:${i + 1}`)
      if (isTs && !/^\s*(\/\/|\*|\/\*)/.test(line) && /(?<![\w-])uppercase(?![\w-])/.test(line)) {
        const inString = /(["'`])[^"'`]*(?<![\w-])uppercase(?![\w-])[^"'`]*\1/.test(line)
        if (inString) hits.push(`${rel}:${i + 1}`)
      }
    })
  }
  return hits
}

describe('no all-caps rendering (#2456)', () => {
  it('has no text-transform: uppercase or uppercase class in served code', () => {
    expect(offenders(), 'Remove all-caps styling; use sentence case in the source string').toEqual([])
  })
})
