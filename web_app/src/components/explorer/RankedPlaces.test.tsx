import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import RankedPlaces, { SHOWN_AT_FIRST } from './RankedPlaces'

// Test fixtures only: small made-up figures, never served.
const place = (i: number, value = 100 - i) => ({ id: `p${i}`, name: `Place ${i}`, value })
const draw = (over: Partial<Parameters<typeof RankedPlaces>[0]> = {}) =>
  renderToStaticMarkup(
    <RankedPlaces title="States, highest first" barLabel="Longer is higher" places={[place(1), place(2), place(3)]} format={(v) => `${v} units`} onPick={() => {}} noun="states" {...over} />,
  )

describe('RankedPlaces (#5538)', () => {
  it('keeps the order it is given, with each figure', () => {
    const html = draw()
    expect([...html.matchAll(/Place \d/g)].map((m) => m[0])).toEqual(['Place 1', 'Place 2', 'Place 3'])
    expect(html).toContain('99 units')
    expect(html).toContain('States, highest first')
    expect(html).toContain('Longer is higher')
  })

  it('shows eight at first and offers the rest by its real count', () => {
    const html = draw({ places: Array.from({ length: 52 }, (_, i) => place(i)) })
    expect(html.match(/Place \d+/g)).toHaveLength(SHOWN_AT_FIRST)
    expect(html).toContain('Show all 52 states')
    expect(draw()).not.toContain('Show all')
  })

  it('draws nothing when there is nothing to list', () => {
    expect(draw({ places: [] })).toBe('')
  })

  it('marks the open place, and only that one', () => {
    const html = draw({ current: 'p2' })
    expect(html.match(/aria-current="true"/g)).toHaveLength(1)
    expect(html).toMatch(/aria-current="true"[^>]*>(?:(?!<\/button>).)*Place 2/)
  })

  it('lists a place that has no map of its own as plain words, not a button', () => {
    const html = draw({ canOpen: (id) => id !== 'p3' })
    expect(html.match(/<button/g)).toHaveLength(2)
    expect(html).toContain('Place 3')
  })

  it('draws bars for sizes, and none when a figure is below zero', () => {
    expect(draw()).toContain('width:100%')
    const html = draw({ places: [place(1, 5), place(2, -5)], barLabel: 'Change' })
    expect(html).not.toContain('width:')
    expect(html).toContain('-5 units')
  })

  it('makes every row and the last button tall enough for a thumb', () => {
    const html = draw({ places: Array.from({ length: 9 }, (_, i) => place(i)) })
    const buttons = [...html.matchAll(/<button[^>]*class="([^"]*)"/g)].map((m) => m[1]!)
    expect(buttons).toHaveLength(SHOWN_AT_FIRST + 1)
    for (const c of buttons) expect(c).toMatch(/(?<![\w:-])min-h-11(?![\w-])/)
  })
})
