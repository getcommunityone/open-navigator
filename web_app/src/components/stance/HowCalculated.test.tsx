import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import HowCalculated, { howCalculatedText } from './HowCalculated'

describe('HowCalculated', () => {
  it('prefers the method, else the whole basis, else nothing', () => {
    expect(howCalculatedText({ method: 'M.', basis: 'B1. B2.' })).toBe('M.')
    expect(howCalculatedText({ basis: 'B1. B2.' })).toBe('B1. B2.')
    expect(howCalculatedText({ basis: null })).toBeNull()
    expect(renderToStaticMarkup(<HowCalculated caption={{ basis: null }} />)).toBe('')
  })
  it('draws a closed "i" button with its aria wiring', () => {
    const html = renderToStaticMarkup(<HowCalculated caption={{ basis: 'B1. B2.' }} />)
    expect(html).toContain('aria-label="How this was calculated"')
    expect(html).toContain('aria-expanded="false"')
    expect(html).not.toContain('how-calculated-panel')
  })
})
