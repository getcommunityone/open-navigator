// #854: the page that lists each decision's public comment as a diverging bar. Test-only rows: nothing here is served.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import DecisionStancePage, { scopeLabel, stanceTitle, stanceTitleSupport, type DecisionStanceResponse } from './DecisionStancePage'
import type { DecisionStanceItem } from '../utils/decisionStanceBars'
import { NEUTRAL_LINE } from '../utils/neutralLine'

const d = (id: string, f: number, a: number, q = 0, n = 0): DecisionStanceItem => ({
  event_decision_id: id,
  headline: `Decision ${id}`,
  jurisdiction_name: 'Testville',
  state_code: 'AL',
  speakers_for: f,
  speakers_against: a,
  speakers_question: q,
  speakers_neutral: n,
  speakers_total: f + a + q + n,
  net_support: f - a,
})

function render(url: string, key: unknown[], data?: DecisionStanceResponse) {
  const client = new QueryClient()
  if (data) client.setQueryData(key, data)
  return renderToStaticMarkup(
    <MemoryRouter initialEntries={[url]}>
      <QueryClientProvider client={client}>
        <DecisionStancePage />
      </QueryClientProvider>
    </MemoryRouter>,
  )
}

describe('stanceTitle', () => {
  it('says what the shown decisions have in common, from their own counts', () => {
    expect(stanceTitle([d('a', 1, 5), d('b', 0, 3), d('c', 4, 1)], 'Alabama')).toBe(
      'More speakers spoke against than for on 2 of these 3 decisions · Alabama',
    )
    expect(stanceTitle([d('a', 5, 1)], 'National')).toBe('More speakers spoke for than against on this decision · National')
    expect(stanceTitle([d('a', 2, 2)], 'National')).toBe('As many speakers spoke for as against this decision · National')
    expect(stanceTitle([d('a', 2, 2), d('b', 1, 1)], 'National')).toBe(
      'As many speakers spoke for as against on each of these 2 decisions · National',
    )
    expect(stanceTitle([d('a', 2, 1), d('b', 1, 2)], 'National')).toBe(
      'Speakers for and against were each ahead on 1 of these 2 decisions · National',
    )
  })

  it('falls back to a plain description with no data', () => {
    expect(stanceTitle([], 'National')).toBe('Public comment by decision · National')
  })

  it('backs the title with the real sums', () => {
    const s = stanceTitleSupport([d('a', 1, 5, 2), d('b', 3, 0, 0, 1)], 40)
    expect(s).toContain('2 of 40 decisions')
    expect(s).toContain('5 against, 4 for, 2 asked a question, 1 no side')
    expect(stanceTitleSupport([], 0)).toBeNull()
  })

  it('names the scope', () => {
    expect(scopeLabel('')).toBe('National')
    expect(scopeLabel('AL')).toBe('Alabama')
  })
})

describe('DecisionStancePage', () => {
  it('draws one bar per decision inside the chart frame with the legend, net support first', () => {
    const html = render('/decision-stance?state=AL', ['decision-stance', 'AL', 'net_support', 0], {
      available: true,
      order: 'net_support',
      total: 3,
      items: [d('a', 1, 5, 2), d('b', 6, 1), d('c', 0, 3)],
    })
    expect(html).toContain('data-chart-frame')
    expect(html).toContain('More speakers spoke against than for on 2 of these 3 decisions · Alabama')
    const legend = html.split('data-chart-legend')[1] ?? ''
    for (const word of ['Against', 'For']) expect(legend).toMatch(new RegExp(word, 'i'))
    expect(html).toContain('data-scope-label')
    expect(html.indexOf('Decision b')).toBeLessThan(html.indexOf('Decision a'))
    expect(html).toContain('aria-pressed="true"')
    expect(html).toContain(NEUTRAL_LINE)
  })

  it('keeps the order from the URL', () => {
    const html = render('/decision-stance?order=total', ['decision-stance', '', 'total', 0], {
      available: true,
      order: 'total',
      total: 2,
      items: [d('a', 1, 9), d('b', 3, 0)],
    })
    expect(html.indexOf('Decision a')).toBeLessThan(html.indexOf('Decision b'))
    expect(html).toMatch(/aria-pressed="true"[^>]*>Most speakers/)
  })

  it('says plainly when nothing is recorded or published', () => {
    const empty = render('/decision-stance?state=AL', ['decision-stance', 'AL', 'net_support', 0], {
      available: true,
      order: 'net_support',
      total: 0,
      items: [],
    })
    expect(empty).toContain('No public comment recorded for Alabama')
    expect(empty).toContain('Public comment by decision · Alabama')
    const unpublished = render('/decision-stance', ['decision-stance', '', 'net_support', 0], {
      available: false,
      order: 'net_support',
      total: 0,
      items: [],
    })
    expect(unpublished).toContain('published yet')
    expect(unpublished).not.toContain('data-chart-frame')
  })

  it('says a page past the end is empty, not that nothing is recorded', () => {
    const html = render('/decision-stance?page=99', ['decision-stance', '', 'net_support', 99], {
      available: true,
      order: 'net_support',
      total: 300,
      items: [],
    })
    expect(html).toContain('No decisions on this page')
    expect(html).not.toContain('No public comment recorded')
    expect(html).not.toContain('of 300')
  })

  it('shows loading, not zero, while the request is pending', () => {
    const html = render('/decision-stance', ['unused'])
    expect(html).toContain('Loading public comment')
    expect(html).not.toContain('No public comment recorded')
  })
})
