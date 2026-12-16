import { lazy, Suspense, useState, type ReactNode } from 'react'
import type { CrashStates } from '../../api/deadlyCrashes'
import ChartFrame, { type LegendItem } from '../chart/ChartFrame'
import { areaKey } from './areaKey'
import { CRASH_COLOR } from './crashColor'
import { useCrashStates } from './useCrashStates'

const CrashClusterMap = lazy(() => import('./CrashClusterMap'))

/** The key for the deadly crashes layer: what a pin and a bubble mean, from the same colour the map draws. */
export const CRASH_KEY: readonly LegendItem[] = [
  { key: 'crash', label: 'A crash where someone died', color: CRASH_COLOR, shape: 'dot', className: 'folio-dot-ring' },
  { key: 'crash-group', label: 'Crashes grouped where they crowd (the number is how many); click or zoom in to separate them', color: CRASH_COLOR, shape: 'ring' },
]

/** The title, and what the info button says. Counts come from the served crashes; with none to read, a plain description. */
export function crashTitle(d: CrashStates | undefined, stateCode: string | null, scopeLabel: string): { title: string; support: string | null } {
  const plain = { title: `Deadly crashes · ${scopeLabel}`, support: null }
  if (!d?.available || !d.first_year || !d.last_year) return plain
  const at = stateCode ? d.states.find((s) => s.state_code === stateCode) : { crashes: d.crashes, deaths: d.deaths }
  if (!at || at.crashes < 1) return plain
  const n = (v: number) => v.toLocaleString('en-US')
  const years = d.first_year === d.last_year ? `in ${d.last_year}` : `from ${d.first_year} to ${d.last_year}`
  const where = stateCode ? scopeLabel : 'the United States'
  const people = at.deaths === 1 ? '1 person' : `${n(at.deaths)} people`
  return {
    title: `${people} died in road crashes mapped in ${where} ${years}`,
    support:
      `${n(at.crashes)} deadly ${at.crashes === 1 ? 'crash' : 'crashes'} with a location, from the federal record of every crash on a public road where someone died within 30 days. ` +
      `Crashes with no usable location are left out, so the real total is a little higher. Crashes where no one died aren't in this record.` +
      (d.provisional_year ? ` The ${d.provisional_year} numbers can still change.` : ''),
  }
}

/**
 * The "Deadly crashes" layer of the Traffic safety map (#4022): the same frame as the comments map (title, key, the Show
 * switch) around clustered pins of every deadly road crash NHTSA gives a location for, credited to NHTSA.
 */
export default function CrashLayerFrame({ stateCode = null, scopeLabel, controls, note }: { stateCode?: string | null; scopeLabel: string; controls: ReactNode; note?: string | null }) {
  const [street, setStreet] = useState(false)
  const q = useCrashStates()
  const { title, support } = crashTitle(q.data, stateCode, scopeLabel)
  return (
    <figure className="stance-map stance-map--crashes" data-layer="crashes">
      <ChartFrame
        title={title}
        titleSupport={support}
        caption="Each dot is where a crash happened. We don't show who was in it."
        legend={street ? CRASH_KEY : [areaKey(stateCode), ...CRASH_KEY]}
        controls={controls}
        source={
          <span data-crash-credit="">
            Deadly crashes: <a href="https://www.nhtsa.gov/research-data/fatality-analysis-reporting-system-fars">NHTSA, Fatality Analysis Reporting System</a>
            {street && (
              <>
                {' '}· map © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>
              </>
            )}
          </span>
        }
      >
        <Suspense fallback={<div style={{ height: 'min(70vh, 560px)' }} role="status">Loading the deadly crashes map…</div>}>
          <CrashClusterMap stateCode={stateCode} scopeLabel={scopeLabel} onStreet={setStreet} />
        </Suspense>
      </ChartFrame>
      {note && <p className="stance-note" data-layer-note="crashes">{note}</p>}
    </figure>
  )
}
