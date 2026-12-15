import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { GROUP_COLORS, HOUSE_STYLE, SERIES_COLOR } from './houseTheme'

// #1687 (owner: take the recommended rule, 2026-12-08): rule (a). A chart with one series draws its marks in navy
// (`--series`, GROUP_COLORS[0]), never in the teal that means "Spoke for" on the map above it. Stance charts keep the
// stance colours; focus rings and links keep the accent ink.
const read = (rel: string) => readFileSync(new URL(rel, import.meta.url), 'utf8')
const css = read('../components/stance/storyCharts.css')
const stanceCss = read('../styles/stance.css')
const rule = (src: string, selector: string) => {
  const m = src.match(new RegExp(`(^|\\n)${selector.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')} \\{([^}]*)\\}`))
  return m?.[2] ?? null
}

describe('single-series chart marks are navy, not the stance teal (#1687)', () => {
  it('--series is the first group colour and is set on the house theme', () => {
    expect(SERIES_COLOR).toBe(GROUP_COLORS[0])
    expect((HOUSE_STYLE as Record<string, string>)['--series']).toBe(SERIES_COLOR)
  })

  it('the one-series marks in the story stylesheet read --series', () => {
    for (const sel of ['.sc-line', '.sc-pt', '.sc-pt.is-hollow', '.sc-up', '.sc-dot-late']) {
      const body = rule(css, sel)
      expect(body, sel).not.toBeNull()
      expect(body!, sel).toMatch(/var\(--series/)
      expect(body!, sel).not.toMatch(/var\(--violet\)|var\(--teal/)
    }
    expect(rule(stanceCss, '.stance-fit-bar')!).toMatch(/var\(--series/)
  })

  it('stance marks keep the stance colours', () => {
    expect(rule(css, '.sc-tone-for')!).toMatch(/var\(--for/) // the stance green (#3566)
    expect(rule(css, '.sc-down')!).toMatch(/var\(--vermilion\)/)
  })

  it("the one-series charts' legends and the bill stages use --series", () => {
    for (const f of ['DumbbellRows', 'TimelineChart', 'HeatYearBoxes', 'FitDisplay']) {
      const src = read(`../components/stance/${f}.tsx`)
      expect(src, f).not.toMatch(/color: 'var\(--violet\)'|var\(--teal/)
    }
    const matrix = read('../components/stance/UnitMatrixChart.tsx')
    expect(matrix).not.toMatch(/'var\(--violet\)'/)
    // The asked city's pin and the hover cue sit on the stance map: navy, never the "Spoke for" teal.
    const states = read('../components/home/StoryStatesMap.tsx')
    expect(states).not.toMatch(/fill="#0f766e"/)
    const policy = read('./topicPolicy.ts')
    const stages = policy.match(/enacted: 'color-mix[\s\S]*?pending: [^\n]*/)?.[0] ?? ''
    expect(stages).toMatch(/var\(--series/)
    expect(stages).not.toMatch(/var\(--violet\)/)
  })
})
