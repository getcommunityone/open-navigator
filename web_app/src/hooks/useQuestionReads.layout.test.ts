import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

// #3521: on a phone the Question picker takes its own row; from md up it shares the row with Compare.
// Since #3351 the row lives in components/home/ReadsMenus.tsx.
describe('reads menus layout (#3521)', () => {
  const src = readFileSync(new URL('../components/home/ReadsMenus.tsx', import.meta.url), 'utf8')
  const line = src.split('\n').find((l) => l.includes('data-reads-question')) ?? ''
  it('gives the question a full row below md', () => {
    expect(line).toMatch(/\bbasis-full\b/)
  })
  it('puts it back on one row from md up', () => {
    expect(line).toMatch(/\bmd:basis-auto\b/)
  })
})
