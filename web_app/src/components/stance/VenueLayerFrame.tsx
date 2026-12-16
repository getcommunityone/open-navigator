import { lazy, Suspense, useState, type ReactNode } from 'react'
import type { EntertainmentLocations } from '../../api/entertainmentLocations'
import ChartFrame, { type LegendItem } from '../chart/ChartFrame'
import { areaKey } from './areaKey'
import { PARK_COLOR, VENUE_COLOR } from './venueColor'

const VenueClusterMap = lazy(() => import('./VenueClusterMap'))

/** The key for the Venues and parks layer: what each mark means, from the same colours and shapes the map draws. */
export const VENUE_KEY: readonly LegendItem[] = [
  { key: 'venue', label: 'Music venue, arena or stadium', color: VENUE_COLOR, shape: 'dot' },
  { key: 'park', label: 'Park', color: PARK_COLOR, shape: 'square' },
  { key: 'venue-group', label: 'Venues grouped where they crowd (the number is how many)', color: VENUE_COLOR, shape: 'ring' },
  { key: 'park-group', label: 'Parks grouped where they crowd; click or zoom in to separate them', color: PARK_COLOR, shape: 'box' },
]

/** Shown before the first answer, and wherever the API's own note is missing: what OpenStreetMap coverage leaves out. */
export const VENUE_COVERAGE_FALLBACK =
  'OpenStreetMap is mapped by volunteers, so small or new venues are often missing and park mapping varies by county.'

/** A plain description: no count is served for a whole state yet, so the title never claims one (CLAUDE.md, chart titles). */
export const venueTitle = (scopeLabel: string) => `Music venues and parks · ${scopeLabel}`

/**
 * The "Venues and parks" layer of the Entertainment map (#3978): the same frame as the comments map (title, key, the Show
 * switch) around clustered pins of the music venues, arenas and parks OpenStreetMap maps, with its ODbL credit.
 */
export default function VenueLayerFrame({ stateCode = null, scopeLabel, controls, note }: { stateCode?: string | null; scopeLabel: string; controls: ReactNode; note?: string | null }) {
  const [street, setStreet] = useState(false)
  const [data, setData] = useState<EntertainmentLocations | undefined>(undefined)
  return (
    <figure className="stance-map stance-map--venues" data-layer="venues">
      <ChartFrame
        title={venueTitle(scopeLabel)}
        titleSupport={data?.coverage_note || VENUE_COVERAGE_FALLBACK}
        caption="Each mark is a place OpenStreetMap maps. A place's card gives its name, kind, town and source."
        legend={street ? VENUE_KEY : [areaKey(stateCode), ...VENUE_KEY]}
        controls={controls}
        source={
          <span data-venue-credit="">
            Venues and parks: <a href="https://www.openstreetmap.org/copyright">© OpenStreetMap contributors</a> (ODbL)
          </span>
        }
      >
        <Suspense fallback={<div style={{ height: 'min(70vh, 560px)' }} role="status">Loading the venues and parks map…</div>}>
          <VenueClusterMap key={stateCode ?? 'national'} stateCode={stateCode} scopeLabel={scopeLabel} onStreet={setStreet} onData={setData} />
        </Suspense>
      </ChartFrame>
      {note && <p className="stance-note" data-layer-note="venues">{note}</p>}
    </figure>
  )
}
