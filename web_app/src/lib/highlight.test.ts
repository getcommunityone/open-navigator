import { describe, expect, it } from 'vitest'
import { createElement, Fragment } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { collapseDoublePeriods, excerptAroundMark, highlightSnippet } from './highlight'

describe('excerptAroundMark (#995)', () => {
  it('keeps a short passage whole', () => {
    expect(excerptAroundMark('We do not need another <mark>data center</mark> here.')).toBe('We do not need another <mark>data center</mark> here.')
  })
  it('cuts a long passage around the first match, at word edges, keeping the mark whole', () => {
    const long = `${'word '.repeat(80)}we discussed the <mark>data center</mark> rezoning ${'more '.repeat(80)}`
    const out = excerptAroundMark(long, 120)
    expect(out.startsWith('… ')).toBe(true)
    expect(out.endsWith(' …')).toBe(true)
    expect(out).toContain('<mark>data center</mark>')
    expect((out.match(/<mark>/g) ?? []).length).toBe((out.match(/<\/mark>/g) ?? []).length)
    expect(out.replace(/<\/?mark>/g, '').length).toBeLessThan(200)
  })
})

describe('collapseDoublePeriods (#4790)', () => {
  it('collapses accidental doubled periods to a single period', () => {
    expect(collapseDoublePeriods('Lake Tuscaloosa.. The City Council')).toBe('Lake Tuscaloosa. The City Council')
    expect(collapseDoublePeriods('First.. Second.. Done..')).toBe('First. Second. Done.')
  })

  it('preserves ellipses and single periods', () => {
    expect(collapseDoublePeriods('Wait... what happened?')).toBe('Wait... what happened?')
    expect(collapseDoublePeriods('Trailing.... dots stay.')).toBe('Trailing.... dots stay.')
    expect(collapseDoublePeriods('Normal sentence. Next one.')).toBe('Normal sentence. Next one.')
  })

  it('is applied when rendering highlightSnippet', () => {
    const html = renderToStaticMarkup(createElement(Fragment, null, highlightSnippet('Lake <mark>Tuscaloosa</mark>.. The City Council...')))
    expect(html).toContain('</mark><span>. The City Council...</span>')
    expect(html).not.toContain('.. The')
  })
})
