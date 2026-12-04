import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

// `sc-track` names two things: the dumbbell rows' thin <line>, and the milestone track's whole <svg> (TimelineChart, for its
// entrance). A stroke set on the bare class is inherited by every text in that <svg>: its row labels ("Approved · 17") drew
// with a pale 2px outline (#1777).
describe('storyCharts.css: the track line’s stroke stays on the line (#1777)', () => {
  const css = readFileSync(new URL('./storyCharts.css', import.meta.url), 'utf8').replace(/\/\*[\s\S]*?\*\//g, '')
  const rules = [...css.matchAll(/([^{}]+)\{([^{}]*)\}/g)].map((m) => ({ selectors: m[1]!.split(',').map((s) => s.trim()), body: m[2]! }))

  /** The last part of a selector: what the rule's declarations land on ("svg.sc-track", ".sc-ms-pop"). */
  const target = (selector: string) => selector.split(/[\s>+~]+/).pop() ?? ''
  const setsStroke = (body: string) => /(^|[;\s])stroke(-width)?\s*:/.test(body)

  it('has a rule that gives the line its stroke', () => {
    const line = rules.filter((r) => r.selectors.some((s) => /^line\.sc-track$/.test(target(s))))
    expect(line.length).toBeGreaterThan(0)
    expect(line.some((r) => /stroke:\s*var\(--rule\)/.test(r.body))).toBe(true)
  })

  it('sets no stroke on the class unless the rule is for a <line>: the milestone track’s <svg> carries the class too', () => {
    // Catches the bare class and any other form that lands on the <svg> ("svg.sc-track", ".sc-svg.sc-track").
    const onTheSvg = rules.filter((r) => setsStroke(r.body) && r.selectors.some((s) => target(s).includes('.sc-track') && !/^line[.:[]/.test(target(s))))
    expect(onTheSvg.map((r) => r.selectors.join(', '))).toEqual([])
  })
})
