import type { ReactNode } from 'react'
import { DATA_EXPLORER_MATRIX, DATA_EXPLORER_SCORECARD } from '../../utils/dataExplorerPaths'
import { MATRIX_TAB_LABEL } from '../../utils/matrixSuggest'
import TownMoreTabs from '../place/TownMoreTabs'

const OTHER_VIEWS = [
  { key: 'matrix', label: MATRIX_TAB_LABEL, to: DATA_EXPLORER_MATRIX },
  { key: 'scorecard', label: 'Scorecard', to: DATA_EXPLORER_SCORECARD },
  { key: 'stories', label: 'Data stories', to: '/maps' },
]

/** The one row over the map (#5858): which kind of map, the search when it has room here, and the other views behind More. */
export default function MapTopRow({ kind, search }: { kind: ReactNode; search?: ReactNode }) {
  return (
    <div className="flex items-center gap-2 sm:gap-4" data-testid="map-top-row">
      <div className="min-w-0 flex-1 sm:flex-none">{kind}</div>
      {search ? <div className="min-w-0 flex-1">{search}</div> : null}
      <nav aria-label="More map views" className="shrink-0 sm:ml-auto">
        <TownMoreTabs name="maps-more" tabs={OTHER_VIEWS} />
      </nav>
    </div>
  )
}
