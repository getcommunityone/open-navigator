import { MATRIX_TAB_LABEL } from '../utils/matrixSuggest'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import {
  DATA_EXPLORER_MAP_BASE,
  DATA_EXPLORER_MATRIX,
  DATA_EXPLORER_SCORECARD,
} from '../utils/dataExplorerPaths'
import { PLAIN_NAMES } from '../utils/plainNames'

function tabCls({ isActive }: { isActive: boolean }) {
  return [
    'inline-flex min-h-11 items-center border-b-[3px] px-2 text-[15px] font-semibold sm:px-3 transition-colors',
    isActive
      ? 'border-teal-700 text-teal-800'
      : 'border-transparent text-slate-700 hover:border-slate-300 hover:text-slate-900',
  ].join(' ')
}

export default function DataExplorerLayout() {
  const { pathname } = useLocation()
  const onScorecard = pathname.startsWith(DATA_EXPLORER_SCORECARD)
  const onMap = pathname.startsWith(DATA_EXPLORER_MAP_BASE)

  return (
    <div className="flex min-h-[calc(100dvh-4.25rem)] flex-1 flex-col page-bg">
      <div className="flex w-full min-h-0 flex-1 flex-col pb-6 pt-2 sm:pt-3">
        {/* One row (owner, 2026-12-04): the title and the tabs side by side, the description for screen readers only, so the
            header does not take the top of the screen and push the map down. As wide as the site's header, with no box round
            it (#5538). On a phone the menu under the page already says Maps, so the title gives its row to the map (#5774). */}
        {/* The map draws its own row, the kind of map and "More", so nothing else stands over it (#5858). */}
        <header className={onMap ? 'sr-only' : 'mx-auto flex w-full max-w-[1280px] shrink-0 flex-wrap items-center gap-x-6 px-3 sm:px-5'}>
          <h1 className="shrink-0 font-display max-sm:sr-only text-[26px] font-bold leading-tight text-slate-900 sm:text-[32px]">{PLAIN_NAMES.explore}</h1>
          <p className="sr-only">
            American Community Survey (ACS) 5-year estimates: a map, a comparison of states and a scorecard.
          </p>
          {onMap ? null : <nav
            className="-mx-2 flex min-w-0 basis-full gap-0.5 overflow-x-auto sm:mx-0 sm:flex-1 sm:basis-auto sm:flex-wrap sm:overflow-visible"
            aria-label="Community data views"
            style={{ WebkitOverflowScrolling: 'touch' }}
          >
            <NavLink
              to={DATA_EXPLORER_MAP_BASE}
              className={({ isActive }) => `${tabCls({ isActive })} shrink-0 whitespace-nowrap`}
            >
              Map view
            </NavLink>
            <NavLink
              to={DATA_EXPLORER_MATRIX}
              className={({ isActive }) => `${tabCls({ isActive })} shrink-0 whitespace-nowrap`}
            >
              {MATRIX_TAB_LABEL}
            </NavLink>
            <NavLink
              to={DATA_EXPLORER_SCORECARD}
              className={({ isActive }) => `${tabCls({ isActive })} shrink-0 whitespace-nowrap`}
            >
              Scorecard
            </NavLink>
            {/* The Maps tab opens this page (#5505); the story cards it used to open are one press away, here. */}
            <Link
              to="/maps"
              className={`${tabCls({ isActive: false })} shrink-0 whitespace-nowrap`}
              data-testid="explorer-stories-link"
            >
              Data stories
            </Link>
          </nav>}
          {onScorecard && (
            <p className="mt-0.5 text-[13px] leading-snug text-slate-700" aria-live="polite">
              Trends look back 1, 3 and 5 years, where we have those years.
            </p>
          )}
        </header>

        {/* The map is as wide as the header over it. The comparison and the scorecard are wide tables, so they keep the room. */}
        <div className={`mx-auto mt-2 min-h-0 w-full min-w-0 flex-1 px-3 sm:px-5 ${onMap ? 'max-w-[1280px]' : 'max-w-[1640px] sm:mt-3'}`}>
          <Outlet />
        </div>
      </div>
    </div>
  )
}
