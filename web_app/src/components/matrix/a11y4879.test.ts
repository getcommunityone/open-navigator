import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'

const root = resolve(__dirname, '../..')

describe('matrix axe findings (#4879)', () => {
  it('does not fade off-screen section text below contrast', () => {
    const css = readFileSync(resolve(root, 'styles/folio.css'), 'utf8')
    expect(css).toContain('.folio-section:not(.is-live) > .folio-spread')
    expect(css).not.toMatch(/\.folio-section:not\(\.is-live\) > \.folio-spread \{\s*opacity: 0\.25;/)
  })

  it('gives KPI numerals a permitted role for aria-label', () => {
    const src = readFileSync(resolve(__dirname, 'Kpi.tsx'), 'utf8')
    expect(src).toContain('role="img"')
    expect(src).toContain('aria-label={value == null ? \'No data available\' : format(value)}')
  })

  it('names the band select with its visible words', () => {
    const src = readFileSync(resolve(__dirname, 'SectionBand.tsx'), 'utf8')
    expect(src).toContain('aria-label={`${selection.measure} · ${selection.place} change`}')
  })

  it('makes each chart figure keyboard-focusable', () => {
    const src = readFileSync(resolve(__dirname, 'SectionShell.tsx'), 'utf8')
    expect(src).toContain('tabIndex={0}')
    expect(src).toContain('role="region"')
  })
})
