import { MATRIX_TAB_LABEL } from '../utils/matrixSuggest'
import { NavLink, Outlet, useLocation } from 'react-router-dom'
import {
  DATA_EXPLORER_JURISDICTION_QUALITY,
  DATA_EXPLORER_MAP_BASE,
  DATA_EXPLORER_MATRIX,
  DATA_EXPLORER_SCORECARD,
  DATA_EXPLORER_STORY_QUALITY,
} from '../utils/dataExplorerPaths'

function tabCls({ isActive }: { isActive: boolean }) {
  return [
    'inline-flex items-center gap-1.5 border-b-2 px-2 py-1 text-[13px] font-medium sm:px-2.5 sm:py-1.5 sm:text-sm transition-colors',
    isActive
      ? 'border-teal-600 text-teal-800'
      : 'border-transparent text-slate-600 hover:border-slate-300 hover:text-slate-900',
  ].join(' ')
}

export default function DataExplorerLayout() {
  const { pathname } = useLocation()
  const onScorecard = pathname.startsWith(DATA_EXPLORER_SCORECARD)
  const onJurisdictionQuality =
    pathname === DATA_EXPLORER_JURISDICTION_QUALITY || pathname.startsWith(`${DATA_EXPLORER_JURISDICTION_QUALITY}/`)

  return (
    <div className="flex min-h-[calc(100dvh-4.25rem)] flex-1 flex-col page-bg">
      <div className="mx-auto flex w-full max-w-[1600px] flex-1 min-h-0 flex-col px-3 py-1 sm:px-4 sm:py-1.5 md:px-5 md:py-2">
        {/* One row (owner, 2026-12-04): the title and the tabs side by side, the description for screen readers only, so the
            header does not take the top of the screen and push the map down. */}
        <header className="shrink-0 flex flex-wrap items-center gap-x-4 gap-y-1 rounded-lg border border-slate-300/80 bg-white px-2 py-1 shadow-sm sm:px-3">
          <h1 className="sr-only sm:not-sr-only shrink-0 text-base font-semibold leading-tight text-slate-900">Data explorer</h1>
          <p className="sr-only">
            American Community Survey (ACS) 5-year estimates — map and scorecard — plus jurisdiction website mapping
            coverage (counties, cities, school districts) from directory seeds and dbt marts.
          </p>
          <nav
            className="-mx-1 flex min-w-0 flex-1 gap-0.5 overflow-x-auto px-1 sm:mx-0 sm:flex-wrap sm:overflow-visible sm:px-0"
            aria-label="Data explorer views"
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
            <NavLink
              to={DATA_EXPLORER_JURISDICTION_QUALITY}
              end
              className={({ isActive }) => `${tabCls({ isActive })} shrink-0 whitespace-nowrap`}
            >
              Data quality
            </NavLink>
            <NavLink
              to={DATA_EXPLORER_STORY_QUALITY}
              end
              className={({ isActive }) => `${tabCls({ isActive })} shrink-0 whitespace-nowrap`}
            >
              Story quality
            </NavLink>
          </nav>
          {(onScorecard || onJurisdictionQuality) && (
            <p className="mt-0.5 text-[10px] leading-snug text-slate-600 sm:text-[11px]" aria-live="polite">
              {onScorecard
                ? 'Trend windows follow the vintage list in the published bundle (1-, 3-, and 5-year lookbacks when years exist).'
                : 'Mapping rates use NACo, USCM, NCES directory, GSA .gov, Wikidata, and overrides — snapshot from `web_app/public/data/jurisdiction_mapping_quality.json`.'}
            </p>
          )}
        </header>

        {/* Workspace: mid-slate so white cards read clearly (slate-100 alone looked “all white”). */}
        <div className="mt-1 min-h-0 min-w-0 flex-1 rounded-xl border border-stone-300 bg-stone-200/50 p-1 shadow-inner sm:mt-2 sm:p-2 md:p-2.5">
          <Outlet />
        </div>
      </div>
    </div>
  )
}
