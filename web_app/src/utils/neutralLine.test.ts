import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { NEUTRAL_LINE } from './neutralLine'

// AGENTS.md "Say it on the page" sets the wording; the served constant must match it word for word (#4570).
describe('NEUTRAL_LINE', () => {
  it('matches the line AGENTS.md requires', () => {
    const agents = readFileSync(resolve(__dirname, '../../../AGENTS.md'), 'utf8').replace(/\s+/g, ' ')
    const m = agents.match(/Say it on the page\.\*\*.*?: "(For information and research only\..*?)"/)
    expect(m).not.toBeNull()
    expect(NEUTRAL_LINE).toBe(m![1])
  })

  it('names ballot measures and parties', () => {
    expect(NEUTRAL_LINE).toContain('ballot measures')
    expect(NEUTRAL_LINE).toContain('parties')
  })
})
