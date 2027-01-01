// #6019: why requests get approved or denied. Every place, request and count here is made up.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import type { RequestArgumentsResponse } from '../../api/requestArguments'
import { NEUTRAL_LINE } from '../../utils/neutralLine'
import { RequestArgumentsView } from './RequestArguments'

const DATA: RequestArgumentsResponse = {
  jurisdiction_id: 'testville_0100001',
  available: true,
  approved: 20,
  denied: 6,
  approved_with_objection: 8,
  first_date: '2025-01-06',
  last_date: '2026-02-03',
  arguments: [
    {
      argument_slug: 'neighborhood_fit', label: 'Doesn’t fit the neighborhood', denied: 4, approved: 3,
      examples: [{ headline: 'Test rezoning denied', outcome: 'denied', meeting_date: '2026-02-03', url: '/decisions/d1' }],
    },
    { argument_slug: 'density', label: 'Too many homes or people', denied: 0, approved: 2, examples: [] },
  ],
  request_types: [{ request_type: 'rezoning', approved: 12, denied: 5 }],
}
const draw = (data: RequestArgumentsResponse | undefined) =>
  renderToStaticMarkup(<MemoryRouter><RequestArgumentsView placeName="Testville" data={data} /></MemoryRouter>)

describe('why requests get approved or denied', () => {
  it('says what each count is out of, and how many approvals had no objection', () => {
    const html = draw(DATA)
    expect(html).toContain('In 4 of 6 denials · in 3 of 8 approvals with an objection')
    expect(html).toContain('20 approved and 6 denied. 12 of the approvals have no objection on record.')
    expect(html).toContain('Rezonings and annexations: 12 approved, 5 denied')
    expect(html).toContain(NEUTRAL_LINE)
  })
  it('opens examples on our own pages', () => {
    expect(draw(DATA)).toContain('href="/decisions/d1"')
  })
  it('shows five arguments and keeps the rest one tap away', () => {
    const many = ['a', 'b', 'c', 'd', 'e', 'f'].map((s) => ({ argument_slug: s, label: `Reason ${s}`, denied: 1, approved: 2, examples: [] }))
    const html = draw({ ...DATA, arguments: many })
    const [first, rest] = html.split('data-testid="more-arguments"')
    expect(first).toContain('Reason e')
    expect(first).not.toContain('Reason f')
    expect(rest).toContain('Show 1 more argument')
    expect(rest).toContain('Reason f')
    expect(draw(DATA)).not.toContain('more-arguments')
  })
  it('shows nothing for a place without enough decisions', () => {
    expect(draw(undefined)).toBe('')
    expect(draw({ ...DATA, available: false })).toBe('')
  })
})
