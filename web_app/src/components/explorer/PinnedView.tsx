import PinnedPlaceCard from '../PinnedPlaceCard'
import type { Spot } from '../stance/spot'
import PinnedStreets from './PinnedStreets'
import PlacesCredit from './PlacesCredit'
import { useNearbySites } from './pinned'
import type { PlacesMap } from './placesMaps'

function Credit({ m, spot }: { m: PlacesMap; spot: Spot }) {
  const { near } = useNearbySites(m, spot)
  return <PlacesCredit m={m} sites={near.map((n) => n.site)} />
}

/** A pinned address or town on a topic's map (#5639): its streets with the topic's places around it, and the way back. */
export default function PinnedView({ spot, places, onBack }: { spot: Spot; places: PlacesMap | null; onBack: () => void }) {
  return (
    <div className="grid min-w-0 grid-cols-1 items-start gap-3 lg:grid-cols-[minmax(0,1fr)_minmax(260px,19rem)]">
      <div className="min-w-0 sm:rounded-xl sm:border sm:border-slate-200 sm:bg-white sm:p-4">
        <PinnedStreets key={places?.layer ?? 'streets'} spot={spot} places={places} onBack={onBack} />
      </div>
      <aside className="flex min-w-0 flex-col gap-3">
        <PinnedPlaceCard label={spot.label} kind={spot.kind} onBack={onBack} />
        {places ? <Credit m={places} spot={spot} /> : null}
      </aside>
    </div>
  )
}
