import type { ReactNode } from 'react'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { MapPicker } from './MapPickers'
import MapStatusBar from './MapStatusBar'

/** Every state the map draws. Puerto Rico has no outline on it, so it is offered only when a link has already opened it. */
const STATES = Object.entries(STATE_CODE_TO_NAME)
  .map(([value, label]) => ({ value, label }))
  .sort((a, b) => a.label.localeCompare(b.label))

interface Props {
  /** The framed map with its key. It is handed the dark bar, which stands right under the map and over the key. */
  map: (bar: ReactNode) => ReactNode
  /** The open state's two-letter code, or null for the whole country. */
  state: string | null
  onState: (code: string | null) => void
  /** The dark bar under the map. */
  status: string
  /** The right column's cards. */
  aside: ReactNode
  /** Drawn under the dark bar. */
  children?: ReactNode
}

/** The local government maps' layout (#5286), the same as the census map's (#5538): a state picker, the map and its dark
 *  bar on the left, the area's details on the right. */
export default function ExplorerMapLayout({ map, state, onState, status, aside, children }: Props) {
  return (
    <div className="grid min-w-0 grid-cols-1 items-start gap-3 lg:grid-cols-[minmax(0,1fr)_minmax(260px,19rem)]">
      <div className="min-w-0 space-y-3 sm:rounded-xl sm:border sm:border-slate-200 sm:bg-white sm:p-4">
        <div className="sm:max-w-xs">
          <MapPicker label="State" value={state ?? ''} options={[{ value: '', label: 'United States' }, ...STATES.filter((s) => s.value !== 'PR' || state === 'PR')]} onPick={(code) => onState(code || null)} />
        </div>
        {map(<MapStatusBar level={state ? 'State' : 'Nation'} status={status} onReset={state ? () => onState(null) : undefined} />)}
        {children}
      </div>
      <aside className="flex min-w-0 flex-col gap-3">{aside}</aside>
    </div>
  )
}

/** The right column's first card, worded like the census map's. */
export function RegionDetails({ name, level, showing, help, hint, children }: { name: string | null; level: 'nation' | 'state'; showing: string; help?: ReactNode; /** What to do while nothing is pointed at, when a map's areas aren't what the reader presses. */ hint?: string; children?: ReactNode }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4">
      <div className="flex items-start justify-between gap-2">
        <div className="text-[15px] font-semibold leading-snug text-slate-900">
          {name ?? hint ?? (level === 'nation' ? 'Point at a state to see its figure. Pick it to open it.' : 'Point at a county to see its figure.')}
        </div>
        {help}
      </div>
      {children}
      <div className="mt-2 text-[13px] leading-snug text-slate-600">
        Showing <span className="font-medium text-slate-800">{showing}</span>.
      </div>
    </div>
  )
}
