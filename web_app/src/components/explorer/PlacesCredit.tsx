import { PointCredit } from '../stance/PointLayer'
import SiteCreditLine from '../stance/SiteCreditLine'
import { SHELTER_PRIVACY_NOTE } from '../stance/mapLayer'
import { siteCredit, type MapSite } from '../stance/siteMarkers'
import type { PlacesMap } from './placesMaps'
import { pointLayerFor } from './usePlacesData'

/** A credit longer than this many letters is folded under a line of its own. */
const LONG_CREDIT = 240

/** Who the places come from, beside the map: each source and its licence. */
export default function PlacesCredit({ m, sites }: { m: PlacesMap; sites: readonly MapSite[] }) {
  const layer = pointLayerFor(m.layer)
  const listed = layer || m.layer === 'jobs' ? null : siteCredit(sites)
  return (
    <div className="text-[11px] leading-snug text-slate-600 [&_a]:underline">
      {m.layer === 'shelters' ? <p className="mb-1">{SHELTER_PRIVACY_NOTE}</p> : null}
      {layer ? (
        <PointCredit layer={layer} />
      ) : m.layer === 'jobs' ? (
        <SiteCreditLine sites={sites} />
      ) : listed && listed.length > LONG_CREDIT ? (
        // Shelters come from dozens of cities' open data: all named, one press away.
        <details>
          <summary className="min-h-11 cursor-pointer py-3 text-[13px] font-semibold text-teal-800">Where these come from</summary>
          {listed}
        </details>
      ) : (
        <p>{listed}</p>
      )}
    </div>
  )
}
