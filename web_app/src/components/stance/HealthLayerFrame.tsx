import { lazy, Suspense, useState, type ReactNode } from 'react'
import ChartFrame, { type LegendItem } from '../chart/ChartFrame'
import { HEALTH_COLOR } from './healthColor'
import { areaKey } from './areaKey'

const HealthClusterMap = lazy(() => import('./HealthClusterMap'))

/** The key for the health center layer: what a pin and a bubble mean, from the same colour the map draws. */
export const HEALTH_KEY: readonly LegendItem[] = [
  { key: 'health-center', label: 'A health center site', color: HEALTH_COLOR, shape: 'dot', className: 'folio-dot-ring' },
  { key: 'health-group', label: 'Sites grouped where they crowd (the number is how many); click or zoom in to separate them', color: HEALTH_COLOR, shape: 'ring' },
]

/**
 * The "Health center locations" layer of the Access to health care map (#2960): the same frame as the comments map
 * (title, key, the Show switch) around clustered pins of every HRSA health center site, credited to HRSA.
 */
export default function HealthLayerFrame({ stateCode = null, scopeLabel, controls, note }: { stateCode?: string | null; scopeLabel: string; controls: ReactNode; note?: string | null }) {
  // #4023: the key names the shaded shapes while they are drawn, and drops them once the road map takes over.
  const [street, setStreet] = useState(false)
  return (
    <figure className="stance-map stance-map--health" data-layer="health">
      <ChartFrame
        title={`Health center locations · ${scopeLabel}`}
        caption="Federally funded health centers (community health centers) that HRSA lists, by site"
        legend={street ? HEALTH_KEY : [areaKey(stateCode), ...HEALTH_KEY]}
        controls={controls}
        source={
          <span data-health-credit="">
            Health center sites: <a href="https://data.hrsa.gov/data/download">HRSA Data Warehouse</a>, U.S. Health Resources and Services Administration
            {street && (
              <>
                {' '}· map © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>
              </>
            )}
          </span>
        }
      >
        <Suspense fallback={<div style={{ height: 'min(70vh, 560px)' }} role="status">Loading the health center map…</div>}>
          <HealthClusterMap stateCode={stateCode} scopeLabel={scopeLabel} onStreet={setStreet} />
        </Suspense>
      </ChartFrame>
      {note && <p className="stance-note" data-layer-note="health">{note}</p>}
    </figure>
  )
}
