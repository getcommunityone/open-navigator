import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

describe('the numbers card heading (#2697)', () => {
  it('is 14px in near-black, and the home page keeps that colour', () => {
    const css = readFileSync(resolve(__dirname, 'HomeOutcomesScroller.css'), 'utf8')
    const rule = css.slice(css.indexOf('.home-kpi-whose {'), css.indexOf('.home-kpi-row {'))
    expect(rule).toContain('font-size: 14px')
    expect(rule).toContain('color: #1c1917')

    const home = readFileSync(resolve(__dirname, '../../pages/HomeV9.tsx'), 'utf8')
    const homeRule = home.slice(home.indexOf('.v9 .home-kpi-whose {'), home.indexOf('.v9 .home-kpi-whose {') + 120)
    expect(homeRule).toContain('font-size: 14px')
    expect(homeRule).toContain('color: #1c1917')
  })
})
