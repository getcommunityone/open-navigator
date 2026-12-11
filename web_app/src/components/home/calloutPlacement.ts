import type { ReactNode } from 'react'

/**
 * #2631: where the home map's numbers card sits. On a wide screen with the page's column it is always in that column (the
 * hover quote card goes below it); over the map's right edge only where no page gives a column. Never on a phone.
 */
export function calloutPlacement(o: { phone: boolean; hasSlot: boolean; inSlot: boolean }): { inColumn: boolean; overMap: boolean; className: string } {
  const inColumn = !o.phone && o.hasSlot && o.inSlot
  const overMap = !o.phone && !inColumn
  // #3107 (owner): in the column the card is the national map's compact rows, with no box around them.
  const className = inColumn
    ? ''
    : 'mt-2 rounded-lg border border-stone-200 bg-white/95 p-3 shadow-sm md:absolute md:right-2 md:top-2 md:mt-0 md:w-56 md:max-h-[calc(100%-1rem)] md:overflow-y-auto'
  return { inColumn, overMap, className }
}

/** The numbers card's rows stay whatever is hovered: a state, a county or a neighbouring state changes only the reading above them. */
export function calloutKpis(mapState: string | null, kpis: ReactNode | undefined): ReactNode | null {
  return mapState ? kpis ?? null : null
}
