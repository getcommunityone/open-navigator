import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import ReadsWindowSwitch, { parseReadWindow, writeReadWindow } from './ReadsWindowSwitch'

describe('ReadsWindowSwitch (#3036)', () => {
  it('defaults to quarter and round-trips year and all in URL params', () => {
    expect(parseReadWindow(new URLSearchParams(''))).toBe('quarter')
    expect(parseReadWindow(new URLSearchParams('window=bogus'))).toBe('quarter')
    expect(parseReadWindow(new URLSearchParams('window=year'))).toBe('year')
    expect(parseReadWindow(new URLSearchParams('window=all'))).toBe('all')

    expect(writeReadWindow(new URLSearchParams('window=year'), 'quarter').has('window')).toBe(false)
    expect(writeReadWindow(new URLSearchParams(''), 'year').get('window')).toBe('year')
    expect(writeReadWindow(new URLSearchParams(''), 'all').get('window')).toBe('all')
  })

  it('renders plain-words options with aria-pressed on the active window', () => {
    const html = renderToStaticMarkup(<ReadsWindowSwitch value="quarter" onChange={() => {}} />)
    expect(html).toContain('aria-label="When"')
    expect(html).toContain('Past 3 months')
    expect(html).toContain('Past year')
    expect(html).toContain('All time')
    expect(html).toContain('aria-pressed="true"')
  })
})
