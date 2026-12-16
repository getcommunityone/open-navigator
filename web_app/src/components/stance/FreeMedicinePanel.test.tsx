import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import type { FreeMedicine } from '../../api/freeMedicine'
import { FreeMedicineView } from './FreeMedicinePanel'
import { FIRST_PROGRAMS, amountLabel, freeMedicineBasis, freeMedicineScopeLabel, freeMedicineState, latestPerProgram } from '../../utils/freeMedicine'

// Test fixture only: the panel's shape, never served.
const item = (ein: string, name: string | null, amount: number | null, year = '2023') => ({
  grantor_ein: ein,
  grantor_name: name,
  company_name: null,
  tax_year: year,
  amount,
  grant_lines: 1,
  source_url: `https://example.org/return/${ein}`,
})

const data = (over: Partial<FreeMedicine> = {}): FreeMedicine => ({
  available: true,
  as_of: '2026-12-01T00:00:00',
  state_code: null,
  tax_year: null,
  attribution: 'IRS Form 990 and 990-PF grant lines',
  how_valued: 'Amounts are as each program filed them.',
  state_note: null,
  items: [item('111111111', 'Program A Foundation', 2_400_000_000), item('222222222', null, null)],
  ...over,
})

const ready = { isPending: false, isError: false }

describe('FreeMedicinePanel (#2945)', () => {
  it('formats amounts as filed and gives none for a missing or zero amount', () => {
    expect(amountLabel(2_400_000_000)).toBe('$2.4 billion')
    expect(amountLabel(48_000_000)).toBe('$48 million')
    expect(amountLabel(950_000)).toBe('$950,000')
    expect(amountLabel(null)).toBeNull()
    expect(amountLabel(0)).toBeNull()
  })

  it('labels the scope the API filters on: the state, else National (never a town)', () => {
    expect(freeMedicineScopeLabel(null)).toBe('National')
    expect(freeMedicineScopeLabel('al')).toBe('Alabama')
  })

  it('reads loading, error, unavailable, none and list from the query', () => {
    expect(freeMedicineState({ isPending: true, isError: false }, undefined)).toBe('loading')
    expect(freeMedicineState({ isPending: false, isError: true }, undefined)).toBe('error')
    expect(freeMedicineState(ready, data({ available: false, items: [] }))).toBe('unavailable')
    expect(freeMedicineState(ready, data({ items: [] }))).toBe('none')
    expect(freeMedicineState(ready, data())).toBe('list')
  })

  it('lists the programs with amount, tax year and the return, and no made-up company', () => {
    const html = renderToStaticMarkup(<FreeMedicineView scopeLabel="National" state="list" data={data()} />)
    expect(html).toContain('Free medicine · National')
    expect(html).toContain('Program A Foundation')
    expect(html).toContain('$2.4 billion in medicine, as filed · tax year 2023')
    expect(html).toContain('href="https://example.org/return/111111111"')
    // A program without a name is shown by its EIN, and a missing amount says so rather than showing a number.
    expect(html).toContain('EIN 222222222')
    expect(html).toContain('No amount filed')
    expect(html).not.toContain('By ')
  })

  it('shows at most the first programs', () => {
    const many = Array.from({ length: FIRST_PROGRAMS + 3 }, (_, i) => item(String(100000000 + i), `P${i}`, 1000 * (i + 1)))
    const html = renderToStaticMarkup(<FreeMedicineView scopeLabel="National" state="list" data={data({ items: many })} />)
    expect(html.match(/data-free-medicine-item=/g)).toHaveLength(FIRST_PROGRAMS)
  })

  it('says plainly when there is nothing to show', () => {
    expect(renderToStaticMarkup(<FreeMedicineView scopeLabel="Alabama" state="none" data={data({ items: [] })} />)).toContain(
      'No free medicine programs on record for Alabama.',
    )
    expect(renderToStaticMarkup(<FreeMedicineView scopeLabel="National" state="unavailable" data={undefined} />)).toContain('not available yet')
    expect(renderToStaticMarkup(<FreeMedicineView scopeLabel="National" state="error" data={undefined} />)).toContain('could not be loaded')
    expect(renderToStaticMarkup(<FreeMedicineView scopeLabel="National" state="loading" data={undefined} />)).toContain('role="status"')
  })

  it('puts how amounts are valued, the state note and the source behind the ⓘ', () => {
    const basis = freeMedicineBasis(data({ state_note: 'A state view is partial.' }))
    expect(basis).toContain('Amounts are as each program filed them.')
    expect(basis).toContain('A state view is partial.')
    expect(basis).toContain('Source: IRS Form 990 and 990-PF grant lines. As of 2026-12-01.')
  })

  it('lists each program once, at its latest tax year, in the route order', () => {
    const rows = [item('A', 'A', 900, '2021'), item('A', 'A', 800, '2023'), item('B', 'B', 700, '2022'), item('A', 'A', 600, '2022')]
    expect(latestPerProgram(rows).map((r) => `${r.grantor_ein}-${r.tax_year}`)).toEqual(['A-2023', 'B-2022'])
    const html = renderToStaticMarkup(<FreeMedicineView scopeLabel="National" state="list" data={data({ items: rows })} />)
    expect(html.match(/data-free-medicine-item=/g)).toHaveLength(2)
  })

  it('carries the state note into the empty state', () => {
    const html = renderToStaticMarkup(<FreeMedicineView scopeLabel="Alabama" state="none" data={data({ items: [], state_note: 'Most lines name patients.' })} />)
    expect(html).toContain('No free medicine programs on record for Alabama. Most lines name patients.')
  })
})
