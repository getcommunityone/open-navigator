import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'
import DumbbellRows, { type DumbbellRow } from './DumbbellRows'

// Render at desktop width: the hook otherwise falls back to a phone-width chart under server rendering.
vi.mock('./useChartWidth', () => ({ useChartWidth: () => ({ ref: () => {}, width: 900 }) }))

// Test-only rows: nothing here is served by the app.
const row = (key: string, label: string): DumbbellRow => ({ key, label, a: 10, b: 20, right: '+100%', ariaLabel: label, tip: { cat: label, val: '' } })

const labels = (html: string) =>
  [...html.matchAll(/<text class="sc-label"[^>]*>([^<]*)<\/text>/g)].map((m) => m[1]!.trim())

describe('DumbbellRows wide labels (#1596)', () => {
  it('wraps a long name inside the label column when values sit over the dots', () => {
    const name = 'Duplexes and missing middle housing near transit'
    const html = renderToStaticMarkup(
      <DumbbellRows title="t" rows={[row('long', name), row('short', 'Short')]} aName="2025" bName="2026" ariaLabel="x" unitPlural="topics" valuesOverDots />,
    )
    const ls = labels(html)
    // The label column is 190px: about 26 characters a line at 12px, two lines at most.
    expect(ls).toHaveLength(3)
    expect(ls.slice(0, 2).every((l) => l!.length <= 26)).toBe(true)
    expect(ls[0]!.startsWith('Duplexes and missing')).toBe(true)
    expect(ls[2]).toBe('Short')
  })

  it('leaves the default (story) dumbbell label on one line', () => {
    const html = renderToStaticMarkup(
      <DumbbellRows title="t" rows={[row('long', 'Duplexes and missing middle housing near transit')]} aName="2025" bName="2026" ariaLabel="x" unitPlural="topics" />,
    )
    expect(labels(html)).toEqual(['Duplexes and missing middle housing near transit'])
  })
})
