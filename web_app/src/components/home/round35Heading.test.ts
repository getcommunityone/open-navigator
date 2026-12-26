import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

describe('the numbers card heading (#2697)', () => {
  // #5385 (owner, 2026-12-25): home has no map or numbers card, so only the card's own style is checked.
  it('is 14px in near-black', () => {
    const css = readFileSync(resolve(__dirname, 'HomeOutcomesScroller.css'), 'utf8')
    const rule = css.slice(css.indexOf('.home-kpi-whose {'), css.indexOf('.home-kpi-row {'))
    expect(rule).toContain('font-size: 14px')
    expect(rule).toContain('color: #1c1917')
  })
})
