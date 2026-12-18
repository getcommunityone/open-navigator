import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { PLAIN_NAMES } from './plainNames'

const SRC = join(__dirname, '..')
const OLD = /Money Moves|Show me my money|Raised Eyebrows|Where towns stand|Get help here|make you go hmm/

function sources(dir: string): string[] {
  return readdirSync(dir, { withFileTypes: true }).flatMap((e) =>
    e.isDirectory() ? sources(join(dir, e.name)) : /\.(tsx?|json)$/.test(e.name) && !/\.test\.tsx?$/.test(e.name) ? [join(dir, e.name)] : [],
  )
}

/** Comments may still say what a thing used to be called; only text a reader could see counts. */
const withoutComments = (s: string) => s.replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|\s)\/\/.*$/gm, '')

describe('plain names (#4257)', () => {
  it('no page, link or title shows an old section name', () => {
    const left = sources(SRC).filter((f) => !f.endsWith('plainNames.ts') && OLD.test(withoutComments(readFileSync(f, 'utf8'))))
    expect(left.map((f) => f.slice(SRC.length + 1))).toEqual([])
  })

  it('never names a list of decisions as wrongdoing', () => {
    for (const name of Object.values(PLAIN_NAMES)) expect(name).not.toMatch(/corrupt|scandal|suspicious|misconduct|eyebrow/i)
  })

  it('names the minutes lens for what it compares: the minutes and our AI summary (#4567)', () => {
    expect(PLAIN_NAMES.closerLook).toBe('Minutes compared with our video summary')
  })
})
