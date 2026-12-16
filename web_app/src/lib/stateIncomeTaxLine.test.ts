import { describe, expect, it } from 'vitest'
import type { StateIncomeTax } from '../api/localFinance'
import { stateIncomeTaxLine } from './stateIncomeTaxLine'

// Test fixture only: shaped like the API response, never served.
const base: StateIncomeTax = {
  state_code: 'AL',
  state: 'Alabama',
  tax_year: '2026',
  filing_status: 'single',
  household_income: 65000,
  standard_deduction: 2500,
  personal_exemption: 1500,
  taxable_income: 61000,
  estimated_tax: 2900,
  effective_rate_pct: 4.46,
  no_income_tax: false,
  brackets: [{ bracket_floor: 0, rate_pct: 2 }],
  source: 'Fixture source',
  note: '',
}

describe('stateIncomeTaxLine (#353)', () => {
  it('shows the API estimate with its year, filing status and source', () => {
    const line = stateIncomeTaxLine(base, 65000)
    expect(line?.value).toBe(2900)
    expect(line?.noIncomeTax).toBe(false)
    expect(line?.footnote).toContain("Alabama's 2026 brackets, filing single")
    expect(line?.footnote).toContain('about 4.5% of income')
    expect(line?.footnote).toContain('Fixture source')
  })

  it('shows $0, labelled, for a state with no income tax', () => {
    const line = stateIncomeTaxLine(
      { ...base, state_code: 'TX', state: 'Texas', estimated_tax: 0, effective_rate_pct: 0, no_income_tax: true },
      65000,
    )
    expect(line?.value).toBe(0)
    expect(line?.noIncomeTax).toBe(true)
    expect(line?.footnote).toContain('Texas has no state income tax on wages')
  })

  it('hides the line with no estimate (404) or no income', () => {
    expect(stateIncomeTaxLine(null, 65000)).toBeNull()
    expect(stateIncomeTaxLine(undefined, 65000)).toBeNull()
    expect(stateIncomeTaxLine(base, 0)).toBeNull()
  })

})
