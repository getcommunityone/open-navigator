import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

// `sc-track` names two things: the dumbbell rows' thin <line>, and the milestone track's whole <svg> (TimelineChart, for its
// entrance). A stroke set on the bare class is inherited by every text in that <svg>: its row labels ("Approved · 17") drew
// with a pale 2px outline (#1777).
describe('storyCharts.css: the track line’s stroke stays on the line (#1777)', () => {
  const css = readFileSync(new URL('./storyCharts.css', import.meta.url), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')
  const rules = [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((m) => ({ selectors: m[1]!.split(',').map((s) => s.trim()), body: m[2]! }))

  it('has a rule that gives the line its stroke', () => {
    const line = rules.filter((r) => r.selectors.includes('line.sc-track'))
    expect(line.length).toBe(1)
    expect(line[0]!.body).toMatch(/stroke:\s*var\(--rule\)/)
  })

  it('sets no stroke on the bare class, which the milestone track’s <svg> also carries', () => {
    const bare = rules.filter((r) => r.selectors.some((s) => /(^|\s)\.sc-track$/.test(s)) && /(^|[;\s])stroke(-width)?\s*:/.test(r.body))
    expect(bare.map((r) => r.selectors.join(', '))).toEqual([])
  })
})
