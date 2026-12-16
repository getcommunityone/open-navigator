import type { FreeMedicine, FreeMedicineItem } from '../api/freeMedicine'
import { STATE_CODE_TO_NAME } from './stateMapping'

// Free medicine (#2945): the panel's pure helpers, kept apart from the component for fast refresh.

/** How many programs the panel lists before the reader follows the sources. */
export const FIRST_PROGRAMS = 5

/** A dollar amount as filed ("$1.2 billion", "$48 million", "$950,000"); null when the filing gives none. */
export function amountLabel(amount: number | null): string | null {
  if (amount == null || !Number.isFinite(amount) || amount <= 0) return null
  const fmt = (n: number) => n.toLocaleString('en-US', { maximumFractionDigits: 1 })
  if (amount >= 1e9) return `$${fmt(amount / 1e9)} billion`
  if (amount >= 1e6) return `$${fmt(amount / 1e6)} million`
  return `$${Math.round(amount).toLocaleString('en-US')}`
}

/** The ⓘ lines: how the amounts are valued, the source, and (on a state) why the view is partial. */
export function freeMedicineBasis(data: Pick<FreeMedicine, 'how_valued' | 'attribution' | 'state_note' | 'as_of'>): string {
  const asOf = data.as_of ? ` As of ${data.as_of.slice(0, 10)}.` : ''
  return [data.how_valued, data.state_note, `Source: ${data.attribution}.${asOf}`].filter(Boolean).join(' ')
}

export type FreeMedicineState = 'loading' | 'error' | 'unavailable' | 'none' | 'list'

export function freeMedicineState(load: { isPending: boolean; isError: boolean }, data: FreeMedicine | undefined): FreeMedicineState {
  if (load.isPending) return 'loading'
  if (load.isError) return 'error'
  if (!data?.available) return 'unavailable'
  return data.items.length ? 'list' : 'none'
}

/**
 * The label for the filter the API applies: the state, else National. The route has no city filter, so a town scope still
 * reads its state, and the label says the state, not the town (web_app/CLAUDE.md, scope label matches the filter).
 */
export function freeMedicineScopeLabel(stateCode?: string | null): string {
  if (!stateCode) return 'National'
  return STATE_CODE_TO_NAME[stateCode.toUpperCase()] ?? stateCode.toUpperCase()
}

/**
 * One row per program: its latest tax year, keeping the route's order (largest filed amount first) among the programs. The
 * route returns one row per program and year, so without this one large program could fill several of the first slots.
 */
export function latestPerProgram(items: FreeMedicineItem[]): FreeMedicineItem[] {
  const latest = new Map<string, FreeMedicineItem>()
  for (const i of items) {
    const seen = latest.get(i.grantor_ein)
    if (!seen || Number(i.tax_year) > Number(seen.tax_year)) latest.set(i.grantor_ein, i)
  }
  const order: string[] = []
  for (const i of items) if (!order.includes(i.grantor_ein)) order.push(i.grantor_ein)
  return order.map((ein) => latest.get(ein)!)
}
