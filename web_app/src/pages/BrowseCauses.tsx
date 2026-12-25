import RecordActions from '../components/actions/RecordActions'
import { useCallback, useMemo, useState } from 'react'
import { useNavigate, useLocation, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ArrowLeftIcon } from '@heroicons/react/24/outline'
import { fetchTrendingCauses, type CauseItem } from '../api/trending'
import DecisionCardList from '../components/DecisionCardList'
import { decisionListTitle } from '../utils/decisionSort'
import type { DecisionSort } from '../api/decisions'

export default function BrowseCauses() {
  // Picking a cause SCOPES the decision cards shown below — it no longer drills
  // into a separate view. The cards stay at the top the whole time (matching
  // Browse Topics). A picked cause filters via ?cause_id= (cause -> decision ->
  // meeting, transcript fallback), not a free-text seed. The URL param is the
  // source of truth so deep links, refresh, and homepage cause picks stay in sync
  // with the pills + decision cards.
  const navigate = useNavigate()
  const routerLocation = useLocation()

  // Place filter carried over from the homepage (e.g. ?state=AL&city=Tuscaloosa),
  // identical to Browse Topics: the cause pills + decision cards scope to that
  // place. Default the decision scope to the city we arrived with (so Tuscaloosa
  // filters to Tuscaloosa, not all of AL), with a one-click broaden to the state.
  const [searchParams, setSearchParams] = useSearchParams()
  const stateCode = (searchParams.get('state') || '').trim().toUpperCase() || undefined
  const cityName = (searchParams.get('city') || '').trim() || undefined
  const causeIdParam = (searchParams.get('cause_id') || '').trim().toLowerCase() || undefined
  const [placeScope, setPlaceScope] = useState<'city' | 'state'>('city')
  const scopedCity = cityName && placeScope === 'city' ? cityName : undefined
  const placeLabel = scopedCity || stateCode

  // Go back to wherever the user came from; fall back to the home page when
  // this is the first in-app view (direct link / refresh).
  const handleBack = () => {
    if (routerLocation.key !== 'default') {
      navigate(-1)
    } else {
      navigate('/')
    }
  }

  // Surface only the top causes (matching Browse Topics' top-pills row), ranked
  // by their REAL meeting count (gold.meeting_cause_link). When a place is in
  // scope the API returns only causes discussed there, with place-scoped counts.
  // We fetch the full catalog (one query) so the Filters-flyout dropdown can
  // offer every cause while the pills stay the top handful.
  const TOP_CAUSE_COUNT = 5

  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['browse-causes', stateCode ?? null, scopedCity ?? null],
    queryFn: () =>
      fetchTrendingCauses({
        source: 'everyorg',
        // The endpoint caps `limit` at 100 (returns 422 above it); the everyorg
        // catalog is well under that, so 100 fetches every cause for the dropdown.
        limit: 100,
        state: stateCode,
        city: scopedCity,
      }),
  })

  // #5304: state and place count marts hold no cause rows in the warehouse, so a
  // place-scoped request returns empty on the served database. When that happens,
  // load the nationwide causes list and label it clearly as nationwide so the
  // scope label matches the counts while DecisionCardList stays place-scoped.
  const placeEmpty = Boolean(placeLabel) && !isLoading && !isError && (data?.causes?.length ?? 0) === 0
  const {
    data: nationwideData,
    isLoading: isNationwideLoading,
    isError: isNationwideError,
    error: nationwideError,
  } = useQuery({
    queryKey: ['browse-causes', null, null],
    enabled: placeEmpty,
    queryFn: () =>
      fetchTrendingCauses({
        source: 'everyorg',
        limit: 100,
      }),
  })

  const usingNationwide = placeEmpty && (nationwideData?.causes?.length ?? 0) > 0
  const activeCausesData = usingNationwide ? nationwideData : data
  const causesLoading = isLoading || (placeEmpty && isNationwideLoading)
  const causesError = isError || (placeEmpty && isNationwideError)
  const activeError = isError ? error : nationwideError

  // Dropdown: the full catalog, alphabetical, for the Filters-flyout scope select.
  const allCauses = useMemo(
    () =>
      [...(activeCausesData?.causes ?? [])].sort((a, b) => a.name.localeCompare(b.name)),
    [activeCausesData],
  )

  // Active cause resolved from ?cause_id= against the loaded catalog.
  const selectedCause = useMemo(
    () =>
      causeIdParam
        ? allCauses.find((c) => (c.cause_id || '').toLowerCase() === causeIdParam) ?? null
        : null,
    [allCauses, causeIdParam],
  )

  const pickCause = useCallback(
    (cause: CauseItem | null) => {
      const next = new URLSearchParams(searchParams)
      if (cause?.cause_id) next.set('cause_id', cause.cause_id)
      else next.delete('cause_id')
      setSearchParams(next, { replace: true })
    },
    [searchParams, setSearchParams],
  )

  // Pills: the top causes by real meeting count, plus the active one when it
  // was picked from the flyout / a deep link outside the top handful.
  const causes = useMemo(() => {
    const top = [...(activeCausesData?.causes ?? [])]
      .sort((a, b) => (b.meeting_count ?? 0) - (a.meeting_count ?? 0))
      .slice(0, TOP_CAUSE_COUNT)
    if (selectedCause && !top.some((c) => c.cause_id === selectedCause.cause_id)) {
      return [...top, selectedCause]
    }
    return top
  }, [activeCausesData, selectedCause])

  // Pill styling for the cause filter row — solid teal when active (theme).
  const chipClass = (on: boolean) =>
    `inline-flex shrink-0 items-center gap-1.5 whitespace-nowrap rounded-full border px-3 py-1.5 text-sm font-medium transition-colors ${
      on
        ? 'border-primary-500 bg-primary-500 text-white'
        : 'border-gray-200 bg-white text-gray-700 hover:border-primary-500 hover:text-primary-700'
    }`

  // Small count badge after the cause name — the real number of analyzed
  // meetings that discuss it (mirrors the Browse Topics count badge).
  const countBadge = (n: number, on: boolean) => (
    <span
      className={`rounded-full px-1.5 py-0.5 text-xs font-semibold tabular-nums ${
        on ? 'bg-black/20 text-white' : 'bg-gray-100 text-gray-600'
      }`}
    >
      {n.toLocaleString()}
    </span>
  )

  // The heading follows the list's sort: Most disputed lists only disputed decisions (#4567).
  const listTitle = (sort: DecisionSort) => decisionListTitle(sort, selectedCause?.name ?? null, placeLabel ?? '')

  return (
    <div className="min-h-screen page-bg py-5">
      <div className="max-w-7xl mx-auto px-4">
        <button
          type="button"
          onClick={handleBack}
          className="inline-flex items-center gap-2 mb-3 text-sm font-medium text-gray-600 hover:text-primary-600 transition-colors"
        >
          <ArrowLeftIcon className="h-4 w-4" />
          Back
        </button>

        {/* Header — title only; the cause pills below scope the cards, and
            the search lives in the card list (one search bar, Search-page style). */}
        <h1 className="text-3xl font-bold text-gray-900 mb-4">
          Browse Causes{placeLabel ? <span className="text-gray-500 font-normal"> · {placeLabel}</span> : null}
        </h1>

        {/* Place scope — default to the city we arrived with, with a one-click
            broaden to the whole state (handy when a city is sparsely analyzed).
            Mirrors Browse Topics. Only shown when we arrived with a city+state. */}
        {cityName && stateCode && (
          <div className="mb-4 inline-flex items-center gap-1 rounded-lg bg-gray-100 p-1 text-sm">
            <button
              type="button"
              onClick={() => setPlaceScope('city')}
              className={`rounded-md px-3 py-1 font-medium transition-colors ${
                placeScope === 'city' ? 'bg-primary-500 text-white shadow-sm' : 'text-gray-600 hover:text-gray-900'
              }`}
            >
              📍 {cityName}
            </button>
            <button
              type="button"
              onClick={() => setPlaceScope('state')}
              className={`rounded-md px-3 py-1 font-medium transition-colors ${
                placeScope === 'state' ? 'bg-primary-500 text-white shadow-sm' : 'text-gray-600 hover:text-gray-900'
              }`}
            >
              All of {stateCode}
            </button>
          </div>
        )}

        {/* Cause filter pills — pick one to scope the decision cards below. The
            cards render immediately (no click-into-a-separate-view needed). */}
        {causesError ? (
          <div className="mb-6 rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-700">
            Couldn&apos;t load causes.{' '}
            {(activeError as { message?: string } | undefined)?.message ?? 'Please try again.'}
          </div>
        ) : (
          <div className="mb-4">
            {usingNationwide && placeLabel && (
              <p className="mb-2 text-xs font-medium text-gray-600">
                No cause data for {placeLabel}; showing nationwide causes.
              </p>
            )}
            <div className="flex flex-wrap items-center gap-2">
              {causesLoading ? (
                <span className="px-2 py-1.5 text-sm text-gray-500">Loading causes…</span>
              ) : causes.length === 0 ? (
                <span className="px-2 py-1.5 text-sm text-gray-500">
                  No causes available yet.
                </span>
              ) : (
                causes.map((cause) => {
                  const on = selectedCause?.cause_id === cause.cause_id
                  return (
                    <button
                      key={cause.cause_id ?? cause.name}
                      type="button"
                      // Clicking the active pill clears it (back to all causes) —
                      // replaces the removed "All causes" reset button.
                      onClick={() => pickCause(on ? null : cause)}
                      className={chipClass(on)}
                    >
                      <span aria-hidden="true">{cause.icon}</span>
                      {cause.name}
                      {!usingNationwide && cause.meeting_count != null && cause.meeting_count > 0 && countBadge(cause.meeting_count, on)}
                    </button>
                  )
                })
              )}
            </div>
          </div>
        )}

        {/* Decision cards — the shared Contested StoryCard grid with YouTube
            meeting previews, shown immediately. A picked cause filters via
            ?cause_id= (cause -> decision -> meeting, transcript fallback); the
            place scope narrows by state/city. `key` remounts on any scope change. */}
        <DecisionCardList
          key={`${selectedCause?.cause_id ?? causeIdParam ?? 'all-causes'}-${stateCode ?? 'us'}-${scopedCity ?? 'state'}`}
          causeId={selectedCause?.cause_id ?? causeIdParam ?? undefined}
          state={stateCode}
          city={scopedCity}
          title={listTitle}
          showAdvancedFilters
          scopeFilter={
            <label className="flex flex-col gap-1 text-xs font-semibold text-gray-600">
              {usingNationwide ? 'Cause (nationwide)' : 'Cause'}
              <select
                value={selectedCause?.name ?? ''}
                onChange={(e) => {
                  const name = e.target.value
                  pickCause(name ? allCauses.find((c) => c.name === name) ?? null : null)
                }}
                disabled={causesLoading || allCauses.length === 0}
                className="rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm font-normal text-gray-900 focus:border-transparent focus:outline-none focus:ring-2 focus:ring-primary-500 disabled:bg-gray-50 disabled:text-gray-400"
              >
                <option value="">All causes</option>
                {allCauses.map((c) => (
                  <option key={c.name} value={c.name}>
                    {c.name}
                  </option>
                ))}
              </select>
            </label>
          }
        />
        {/* #4252: a cause leads to nonprofits working on it. */}
        {selectedCause && <RecordActions kind="cause" causeName={selectedCause.name} />}
      </div>
    </div>
  )
}
