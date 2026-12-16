/**
 * The money modal's "State income tax" line (#353).
 *
 * Built only from the API's sourced estimate (`GET /api/local-finance/state-income-tax`). No estimate (404, error,
 * still loading, no income) → no line at all, never a placeholder. A state with no wage income tax shows $0,
 * labelled as such, and adds nothing to the bill's total.
 */
import type { StateIncomeTax } from '../api/localFinance'

export const STATE_INCOME_TAX_COLOR = '#4a5f8a'

export type StateIncomeTaxLine = {
  label: string
  /** Whole dollars a year; 0 for a no-income-tax state. */
  value: number
  color: string
  noIncomeTax: boolean
  /** The source sentence for the footnote: rate, year, filing status and source. */
  footnote: string
}

export function stateIncomeTaxLine(
  data: StateIncomeTax | null | undefined,
  income: number,
): StateIncomeTaxLine | null {
  if (!data || !(income > 0)) return null
  const filed = data.filing_status === 'married_joint' ? 'married filing jointly' : 'filing single'
  const year = (data.tax_year ?? '').trim()
  const source = (data.source ?? '').trim()
  const where = data.state || data.state_code
  if (data.no_income_tax) {
    return {
      label: 'State income tax',
      value: 0,
      color: STATE_INCOME_TAX_COLOR,
      noIncomeTax: true,
      footnote: `State income tax: ${where} has no state income tax on wages${year ? ` (${year})` : ''}${source ? `, ${source}` : ''}.`,
    }
  }
  const value = Number(data.estimated_tax)
  if (!Number.isFinite(value) || value < 0) return null
  return {
    label: 'State income tax',
    value,
    color: STATE_INCOME_TAX_COLOR,
    noIncomeTax: false,
    footnote:
      `State income tax: ${where}'s ${year ? `${year} ` : ''}brackets, ${filed}, on wages after the standard deduction` +
      ` (about ${Number(data.effective_rate_pct).toFixed(1)}% of income)${source ? `, ${source}` : ''}.`,
  }
}
