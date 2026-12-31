import type { ReactNode, RefObject } from 'react'
import { useMediaQuery } from '../../hooks/useMediaQuery'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { MapPicker, type PickerOption } from './MapPickers'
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
  /** The open state's counties, for a map that opens them; `value` is the open one, '' for all. */
  county?: { value: string; options: readonly PickerOption[]; onPick: (geoid: string | null) => void }
  /** The dark bar under the map. */
  status: ReactNode
  /** What the bar is about, when it isn't the open area: "Your county". */
  level?: string
  /** The right column's cards. */
  aside: ReactNode
  /** The right column's first card on a wide screen; on a narrow one it comes right after the map (#5791). */
  first?: ReactNode
  /** Drawn right under the map. */
  children?: ReactNode
  /** Drawn last: under the map's column on a wide screen, after the right column's cards on a phone. */
  after?: ReactNode
  /** The map, for a list that opens an area and then shows it. */
  mapRef?: RefObject<HTMLDivElement>
}

/** The local government maps' layout (#5286), the same as the census map's (#5538): the pickers, the map and its dark bar on
 *  the left, the area's details on the right. */
export default function ExplorerMapLayout({ map, state, onState, county, status, level, aside, first, children, after, mapRef }: Props) {
  const open = county?.value ? county : null
  const wide = useMediaQuery('(min-width: 1024px)')
  const bar = open ? (
    <MapStatusBar level="County" status={status} onReset={() => open.onPick(null)} resetLabel={`Show all of ${STATE_CODE_TO_NAME[state ?? ''] ?? 'the state'}`} />
  ) : (
    <MapStatusBar level={level ?? (state ? 'State' : 'Nation')} status={status} onReset={state ? () => onState(null) : undefined} resetLabel={level ? 'All states' : undefined} />
  )
  return (
    <div className="grid min-w-0 grid-cols-1 items-start gap-3 lg:grid-cols-[minmax(0,1fr)_minmax(260px,19rem)] lg:grid-rows-[auto_1fr]">
      <div className="min-w-0 space-y-3 lg:col-start-1 lg:row-start-1">
        <div className="min-w-0 space-y-3 sm:rounded-xl sm:border sm:border-slate-200 sm:bg-white sm:p-4">
          <div className={`flex gap-3 ${county ? 'sm:max-w-xl' : 'sm:max-w-xs'}`}>
            <MapPicker quiet label="State" value={state ?? ''} options={[{ value: '', label: 'United States' }, ...STATES.filter((s) => s.value !== 'PR' || state === 'PR')]} onPick={(code) => onState(code || null)} />
            {county?.options.length ? <MapPicker quiet label="County" value={county.value} options={[{ value: '', label: 'All counties' }, ...county.options]} onPick={(id) => county.onPick(id || null)} /> : null}
          </div>
          <div ref={mapRef} tabIndex={-1} className="scroll-mt-20 rounded focus:outline-none focus-visible:ring-2 focus-visible:ring-teal-700 focus-visible:ring-offset-4">
            {map(bar)}
          </div>
        </div>
        {wide ? null : first}
        {children}
      </div>
      <aside className="flex min-w-0 flex-col gap-3 lg:col-start-2 lg:row-span-2 lg:row-start-1">
        {wide ? first : null}
        {aside}
      </aside>
      {after ? <div className="min-w-0 lg:col-start-1 lg:row-start-2">{after}</div> : null}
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
