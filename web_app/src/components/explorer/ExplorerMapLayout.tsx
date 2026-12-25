import type { ReactNode } from 'react'
import { XMarkIcon } from '@heroicons/react/24/outline'

interface Props {
  /** The map card's content: the framed map with its legend. */
  map: ReactNode
  /** The dark strip under the map. */
  level: 'nation' | 'state'
  status: string
  onReset: () => void
  /** The right column's cards. */
  aside: ReactNode
  /** Drawn under the status strip. */
  children?: ReactNode
}

/** The census map's layout (#5286): map card and status strip on the left, the area's details on the right. */
export default function ExplorerMapLayout({ map, level, status, onReset, aside, children }: Props) {
  return (
    <div className="grid min-w-0 grid-cols-1 items-start gap-3 lg:grid-cols-[minmax(0,1fr)_minmax(260px,19rem)]">
      <div className="flex min-w-0 flex-col gap-2">
        <div className="rounded-lg border border-slate-200 bg-white p-2 shadow-sm">{map}</div>
        <div className="flex items-center justify-between gap-2 rounded-md border border-slate-200 bg-slate-900 px-3 py-1.5 text-xs text-slate-200 shadow-sm">
          <span className="font-mono text-[10px] text-amber-200">{level === 'nation' ? 'NATION' : 'STATE'}</span>
          <span className="min-w-0 flex-1">{status}</span>
          {level === 'state' ? (
            <button type="button" onClick={onReset} className="rounded p-0.5 text-slate-400 hover:bg-slate-700 hover:text-slate-100" aria-label="Back to the United States">
              <XMarkIcon className="h-4 w-4" />
            </button>
          ) : null}
        </div>
        {children}
      </div>
      <aside className="flex min-w-0 flex-col gap-3 lg:sticky lg:top-4">{aside}</aside>
    </div>
  )
}

/** The right column's first card, worded like the census map's. */
export function RegionDetails({ name, level, showing, help, children }: { name: string | null; level: 'nation' | 'state'; showing: string; help?: ReactNode; children?: ReactNode }) {
  return (
    <div className="rounded-lg border border-slate-200 bg-white p-3 shadow-sm">
      <div className="flex items-center justify-between gap-2">
        <div className="text-[10px] font-semibold text-slate-500">Region details</div>
        {help}
      </div>
      <div className="mt-0.5 text-sm font-semibold leading-snug text-slate-900">
        {name ?? (level === 'nation' ? 'Hover any state for details · click to zoom' : 'Hover any county for details')}
      </div>
      {children}
      <div className="mt-2 text-[11px] leading-snug text-slate-500">
        Showing <span className="font-medium text-slate-700">{showing}</span>.
      </div>
    </div>
  )
}
