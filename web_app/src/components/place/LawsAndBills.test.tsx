import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import type { LegislationItem, LegislationResponse } from '../../api/legislation'
import { LawsAndBillsView } from './LawsAndBills'

const place = { jurisdiction_id: 'testville_0100001', name: 'Testville', state: 'Alabama', state_code: 'AL' }
const item = (over: Partial<LegislationItem>): LegislationItem =>
  ({ legislative_item_id: over.identifier, title: 'A title', status: null, introduced_date: null, final_action_date: null, url: null, ...over }) as LegislationItem
const answer = (items: LegislationItem[], total = items.length): LegislationResponse => ({ items, total })
const draw = (local?: LegislationResponse, state?: LegislationResponse) =>
  renderToStaticMarkup(<MemoryRouter><LawsAndBillsView place={place} local={local} state={state} /></MemoryRouter>)

describe('Laws and bills on a town page (#5628)', () => {
  it('shows the place’s laws and its state’s bills, each with where it stands and its date', () => {
    const html = draw(
      answer([item({ identifier: 'Ordinance 1', title: 'Parking rules', status: 'passed', final_action_date: '2026-02-03', url: '/ordinances/a' })], 56),
      answer([item({ identifier: 'SB 1', title: 'Jury service', status: 'enacted', final_action_date: '2026-04-22', url: '/bill/b' })]),
    )
    expect(html).toContain('href="/ordinances/a"')
    expect(html).toContain('Ordinance 1 · Passed · Feb 3, 2026')
    expect(html).toContain('All 56 local laws on file')
    expect(html).toContain('href="/bill/b"')
    expect(html).toContain('Alabama bills')
    expect(html).toContain('href="/search?tab=legislation&amp;type=bill&amp;state=AL"')
  })

  it('has no link on an item we hold no page for', () => {
    const html = draw(answer([item({ identifier: 'Resolution 2', title: 'A contract' })]))
    expect(html).toContain('A contract')
    expect(html).not.toMatch(/<a [^>]*>A contract/)
    expect(html).not.toContain('front-state-bills')
  })

  it('draws nothing when we hold neither', () => {
    expect(draw(answer([]), answer([]))).toBe('')
    expect(draw()).toBe('')
  })
})
