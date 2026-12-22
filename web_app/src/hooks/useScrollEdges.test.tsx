import { describe, expect, it } from 'vitest'
import { markScrollEdges, scrollEdges } from './useScrollEdges'

/** A strip's scroll numbers and the attributes set on it. */
function strip(scrollLeft: number, scrollWidth: number, clientWidth: number) {
  const attrs = new Set<string>()
  return {
    scrollLeft,
    scrollWidth,
    clientWidth,
    attrs,
    toggleAttribute(name: string, force?: boolean) {
      if (force) attrs.add(name)
      else attrs.delete(name)
      return !!force
    },
  }
}

describe('sideways strips show that more is there (#4568)', () => {
  it('at the start of a strip wider than the screen: more to the right only', () => {
    const s = strip(0, 900, 360)
    markScrollEdges(s)
    expect(s.attrs.has('data-more-right')).toBe(true)
    expect(s.attrs.has('data-more-left')).toBe(false)
  })
  it('in the middle: more on both sides', () => {
    expect(scrollEdges({ scrollLeft: 200, scrollWidth: 900, clientWidth: 360 })).toEqual({ left: true, right: true })
  })
  it('scrolled to the end: the right mark clears, the left one is set', () => {
    const s = strip(0, 900, 360)
    markScrollEdges(s)
    s.scrollLeft = 540
    markScrollEdges(s)
    expect(s.attrs.has('data-more-right')).toBe(false)
    expect(s.attrs.has('data-more-left')).toBe(true)
  })
  it('a strip that fits has no marks', () => {
    const s = strip(0, 360, 360)
    markScrollEdges(s)
    expect(s.attrs.size).toBe(0)
  })
  it('allows 4px of slack at each end, as the story carousel does', () => {
    expect(scrollEdges({ scrollLeft: 3, scrollWidth: 900, clientWidth: 360 }).left).toBe(false)
    expect(scrollEdges({ scrollLeft: 537, scrollWidth: 900, clientWidth: 360 }).right).toBe(false)
  })
})

describe('the edge fade rule (#4568)', () => {
  it('index.css fades the marked edges', async () => {
    const { readFileSync } = await import('node:fs')
    const css = readFileSync(new URL('../index.css', import.meta.url), 'utf8')
    expect(css).toMatch(/\[data-more-right\] \{[^}]*mask-image: linear-gradient\(to right, #000 calc\(100% - 28px\), transparent\)/s)
    expect(css).toMatch(/\[data-more-left\] \{[^}]*mask-image: linear-gradient\(to left/s)
    expect(css).toMatch(/\[data-more-left\]\[data-more-right\] \{[^}]*mask-image/s)
    expect(css).toMatch(/\[data-testid='town-tabs'\]:has\(ul\[data-more-right\]\)::after/)
  })
})
