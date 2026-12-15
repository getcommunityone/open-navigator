import { lazy, Suspense, type ReactNode } from 'react'
import ChartFrame, { type LegendItem } from '../chart/ChartFrame'
import { HEALTH_COLOR } from './healthColor'
import { HOUSE_THEME } from '../../utils/houseTheme'

const HealthClusterMap = lazy(() => import('./HealthClusterMap'))

/** The key for the health center layer: what a pin and a bubble mean, from the same colour the map draws. */
export const HEALTH_KEY: readonly LegendItem[] = [
  { key: 'health-center', label: 'A health center site', color: HEALTH_COLOR, shape: 'dot', className: 'folio-dot-ring' },
  { key: 'health-group', label: 'Sites grouped where they crowd (the number is how many); click or zoom in to separate them', color: HEALTH_COLOR, shape: 'ring' },
]

/**
 * Legend entry for the state fill on the national map (#3765): the same neutral the data-center
 * locations map uses (`HOUSE_THEME.neutral` = #D3D9DB), so the legend names every colour drawn.
 */
const STATE_SHAPE_KEY: LegendItem = { key: 'health-state', label: 'State', color: HOUSE_THEME.neutral, shape: 'square' }

/**
 * The "Health center locations" layer of the Access to health care map (#2960): the same frame as the comments map
 * (title, key, the Show switch) around clustered pins of every HRSA health center site, credited to HRSA.
 */
export default function HealthLayerFrame({ stateCode = null, scopeLabel, controls, note }: { stateCode?: string | null; scopeLabel: string; controls: ReactNode; note?: string | null }) {
  // At the national level (#3765) the map draws state fills; include them in the legend so every colour is named.
  const legend: readonly LegendItem[] = stateCode === null ? [STATE_SHAPE_KEY, ...HEALTH_KEY] : HEALTH_KEY
  return (
    <figure className="stance-map stance-map--health" data-layer="health">
      <ChartFrame
        title={`Health center locations · ${scopeLabel}`}
        caption="Federally funded health centers (community health centers) that HRSA lists, by site"
        legend={legend}
        controls={controls}
        source={
          <span data-health-credit="">
            Health center sites: <a href="https://data.hrsa.gov/data/download">HRSA Data Warehouse</a>, U.S. Health Resources and Services Administration · map © <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>
          </span>
        }
      >
        <Suspense fallback={<div style={{ height: 'min(70vh, 560px)' }} role="status">Loading the health center map…</div>}>
          <HealthClusterMap stateCode={stateCode} scopeLabel={scopeLabel} />
        </Suspense>
      </ChartFrame>
      {note && <p className="stance-note" data-layer-note="health">{note}</p>}
    </figure>
  )
}
