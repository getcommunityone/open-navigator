import { useState, useRef, useEffect, useMemo } from 'react'
import { useSearchParams, useNavigate, Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import api from '../lib/api'
import {
  MagnifyingGlassIcon,
  XMarkIcon,
  AdjustmentsHorizontalIcon,
  CheckIcon,
  MapPinIcon,
  ArrowLeftIcon
} from '@heroicons/react/24/outline'
import JurisdictionDiscovery from '../components/JurisdictionDiscovery'
import PlaceClusterMap from '../components/PlaceClusterMap'
import StateSelect from '../components/StateSelect'
import { STATE_CODE_TO_NAME } from '../utils/stateMapping'
import { useDocumentTitle } from '../utils/useDocumentTitle'
import {
  MIN_POPULATIONS,
  NO_PLACES_FILTERS,
  hasPlacesFilter,
  pageWindow,
  readPlacesFilters,
  writePlacesFilters,
  type PlacesFilters,
} from '../lib/placesFilters'

/** A single state group of real indexed places for the browse list. */
interface PlaceGroup {
  stateCode: string
  stateName: string
  places: JurisdictionResult[]
}

const MAX_CITIES_PER_STATE = 12

interface JurisdictionResult {
  type: 'jurisdiction'
  title: string
  subtitle: string
  description: string
  url: string
  score: number
  metadata: {
    level?: string
    state?: string
    state_code?: string
    /** Census GEOID — the stable jurisdiction identifier used for scoped routes. */
    geoid?: string
    type?: string
    county?: string
    population?: number
    website?: string
    /** #2873: special districts only. */
    district_function_code?: string
    district_function?: string
    is_tracked?: boolean
    youtube_channels?: string[]
    facebook?: string
    twitter?: string
    agenda_portal?: string
    meeting_platform?: string
    completeness?: number
  }
}

interface SearchResponse {
  query: string
  total_results: number
  results: {
    jurisdictions: JurisdictionResult[]
  }
  pagination: {
    page: number
    limit: number
    offset: number
    total_pages: number
    has_next: boolean
    has_prev: boolean
  }
  filters: {
    state?: string
    jurisdiction_levels?: string[]
    /** #2927: the county a district list is narrowed to, and its name from the matched districts. */
    district_county?: string | null
    district_county_name?: string | null
  }
}

interface DistrictFunction {
  code: string
  name: string
  districts: number
  tracked: number
}

const JURISDICTION_LEVELS = [
  { id: 'city', label: 'Cities', icon: '🏙️' },
  { id: 'county', label: 'Counties', icon: '🏛️' },
  { id: 'state', label: 'States', icon: '🗺️' },
  { id: 'school_district', label: 'School Districts', icon: '🎓' },
  { id: 'special_district', label: 'Special Districts', icon: '⚙️' },
  { id: 'town', label: 'Towns', icon: '🏘️' },
  { id: 'village', label: 'Villages', icon: '🏡' },
] as const

/** Says what a minimum population leaves out (#4145): `jurisdictions.population` is empty for every town. */
const NO_POPULATION_NOTE = 'Towns and special districts have no population on record, so a minimum leaves them out.'

export default function JurisdictionsSearch() {
  const [searchParams, setSearchParams] = useSearchParams()
  useDocumentTitle('Places')
  const navigate = useNavigate()

  // "Find a state" filter for the browse chip list (client-side only).
  const [stateFilter, setStateFilter] = useState('')
  const browseRef = useRef<HTMLDivElement>(null)

  // #4145: the URL holds every filter (lib/placesFilters), so a change can't be undone by a copy of the old value.
  const filters = readPlacesFilters(searchParams)
  const {
    q: activeQuery,
    levels: selectedLevels,
    state: selectedState,
    city: selectedCity,
    county: selectedCounty,
    geoid: selectedGeoid,
    districtFunction: selectedFunction,
    districtCounty: selectedDistrictCounty,
    minPopulation,
    hasWebsite,
    page: currentPage,
  } = filters
  /** Change filters: writes the URL and goes back to page 1. */
  const applyFilters = (patch: Partial<PlacesFilters>) =>
    setSearchParams(writePlacesFilters({ ...filters, page: 1, ...patch }))

  // The text boxes' drafts: the search text is applied on Search, the city on Enter or Apply, so typing runs no search.
  const [query, setQuery] = useState(activeQuery)
  const [cityDraft, setCityDraft] = useState(selectedCity)
  useEffect(() => setQuery(activeQuery), [activeQuery])
  useEffect(() => setCityDraft(selectedCity), [selectedCity])
  const [showFilters, setShowFilters] = useState(false)

  const searchInputRef = useRef<HTMLInputElement>(null)

  const anyFilter = hasPlacesFilter(filters)

  // Main search results
  const { data: searchResults, isLoading: isSearching, error } = useQuery<SearchResponse>({
    queryKey: ['jurisdictions-search', activeQuery, selectedLevels, selectedState, selectedCity, selectedCounty, selectedGeoid, selectedFunction, selectedDistrictCounty, minPopulation, hasWebsite, currentPage],
    queryFn: async () => {
      // Allow searching with query OR with filters (browse mode)
      if (!activeQuery && !anyFilter) {
        return null
      }
      
      const params: Record<string, string | number | boolean> = {
        types: 'jurisdictions',
        limit: 20,
        page: currentPage
      }
      
      // Query is optional - can browse by state/level/city/county/geoid
      if (activeQuery) {
        params.q = activeQuery
      }
      
      if (selectedState) {
        params.state = selectedState
      }
      
      if (selectedCity) {
        params.city = selectedCity
      }

      if (selectedGeoid) {
        params.geoid = selectedGeoid
      }
      
      if (selectedCounty) {
        params.county = selectedCounty
      }
      
      if (selectedLevels.length > 0) {
        params.jurisdiction_levels = selectedLevels.join(',')
      }

      if (selectedFunction && selectedLevels.includes('special_district')) {
        params.district_function = selectedFunction
      }

      if (selectedDistrictCounty && selectedLevels.includes('special_district')) {
        params.district_county = selectedDistrictCounty
      }

      if (minPopulation) params.min_population = minPopulation
      if (hasWebsite) params.has_website = true

      const response = await api.get('/search/', { params })
      return response.data
    },
    // Enable if we have query OR filters (browse mode)
    enabled: activeQuery.length >= 2 || anyFilter
  })

  // BROWSE MODE: shown only when there is no active query and no active filters.
  const isBrowseMode = !activeQuery && !anyFilter

  const { data: browseData, isLoading: isBrowseLoading } = useQuery<SearchResponse>({
    queryKey: ['jurisdictions-browse-places'],
    queryFn: async () => {
      // limit is capped at 100 by the /search API; this is the browse sample
      // (real indexed places), grouped by state below — not an exhaustive list.
      const response = await api.get('/search/', {
        params: { types: 'jurisdictions', limit: 100 }
      })
      return response.data
    },
    enabled: isBrowseMode,
    staleTime: 1000 * 60 * 30 // 30 min — this is a slow-moving index
  })

  // Group the real places by state_code, preserving API order within each state.
  const placeGroups = useMemo<PlaceGroup[]>(() => {
    const rows = browseData?.results?.jurisdictions ?? []
    const byState = new Map<string, JurisdictionResult[]>()
    for (const row of rows) {
      const code = row.metadata?.state_code
      // Need both a state and a geoid: the chips link to /jurisdiction/{geoid}/
      // meetings, so a place without a geoid isn't linkable — skip it (no
      // fabricated links).
      if (!code || !row.metadata?.geoid) continue
      if (!byState.has(code)) byState.set(code, [])
      byState.get(code)!.push(row)
    }
    const groups: PlaceGroup[] = []
    for (const [stateCode, places] of byState.entries()) {
      groups.push({
        stateCode,
        stateName: STATE_CODE_TO_NAME[stateCode] || stateCode,
        places: places.slice(0, MAX_CITIES_PER_STATE)
      })
    }
    // Sort alphabetically by full state name.
    groups.sort((a, b) => a.stateName.localeCompare(b.stateName))
    return groups
  }, [browseData])

  // Apply the client-side "find a state" substring filter (on full state name).
  const visibleGroups = useMemo(() => {
    const q = stateFilter.trim().toLowerCase()
    if (!q) return placeGroups
    return placeGroups.filter((g) => g.stateName.toLowerCase().includes(q))
  }, [placeGroups, stateFilter])

  const handleSearch = (e?: React.FormEvent) => {
    e?.preventDefault()
    if (query.trim().length >= 2 || anyFilter) applyFilters({ q: query })
  }

  const handlePageChange = (newPage: number) => {
    applyFilters({ page: newPage })
    // Scroll to top
    window.scrollTo({ top: 0, behavior: 'smooth' })
  }

  const toggleLevel = (level: string) =>
    applyFilters({
      levels: selectedLevels.includes(level) ? selectedLevels.filter((l) => l !== level) : [...selectedLevels, level],
    })

  const districtsSelected = selectedLevels.includes('special_district')
  // The API returns districts only under a county filter (#2927), so the headline names districts then too.
  const districtCountyActive = districtsSelected && !!selectedDistrictCounty
  const districtsOnly = districtsSelected && (selectedLevels.length === 1 || districtCountyActive)
  // Real function list with district counts (public.special_districts), for the picker and the scope label.
  const { data: functionData } = useQuery<{ functions: DistrictFunction[] }>({
    queryKey: ['special-district-functions', selectedState],
    queryFn: async () => {
      const response = await api.get('/search/special-district-functions', {
        params: selectedState ? { state: selectedState } : {},
      })
      return response.data
    },
    enabled: districtsSelected,
    staleTime: 1000 * 60 * 30,
  })
  const selectedFunctionName =
    functionData?.functions.find((f) => f.code === selectedFunction)?.name ?? ''
  const districtNoun = selectedFunction
    ? `${(selectedFunctionName || 'special').toLowerCase()} districts`
    : 'special districts'
  // The function counts are statewide, so a one-county list shows no total.
  const districtCountyName = districtCountyActive
    ? (searchResults?.filters?.district_county_name ?? null)
    : null
  const districtCount =
    !activeQuery && !selectedCity && !districtCountyActive && !hasWebsite && !minPopulation && functionData
      ? functionData.functions
          .filter((f) => !selectedFunction || f.code === selectedFunction)
          .reduce((n, f) => n + f.districts, 0)
      : null
  const stateName = selectedState ? (STATE_CODE_TO_NAME[selectedState] ?? selectedState) : ''
  const districtPlace = districtCountyActive
    ? ` in ${districtCountyName ?? 'the chosen county'}${stateName ? `, ${stateName}` : ''}`
    : stateName
      ? ` in ${stateName}`
      : ''
  const districtHeadline =
    districtCount !== null
      ? `${districtCount.toLocaleString()} ${districtNoun}${districtPlace}`
      : `${districtNoun.charAt(0).toUpperCase()}${districtNoun.slice(1)}${districtPlace}${activeQuery ? ` matching "${activeQuery}"` : ''}`

  const getLevelColor = (level: string) => {
    const colors: Record<string, string> = {
      city: 'bg-blue-100 text-blue-700 border-blue-200',
      county: 'bg-purple-100 text-purple-700 border-purple-200',
      state: 'bg-green-100 text-green-700 border-green-200',
      school_district: 'bg-yellow-100 text-yellow-700 border-yellow-200',
      special_district: 'bg-orange-100 text-orange-700 border-orange-200',
      town: 'bg-teal-100 text-teal-700 border-teal-200',
      village: 'bg-pink-100 text-pink-700 border-pink-200',
    }
    return colors[level] || 'bg-gray-100 text-gray-700 border-gray-200'
  }

  // Badge count on the single "Filters" button — how many filters are engaged.
  const activeFilterCount = [
    selectedState,
    selectedCity,
    selectedCounty,
    selectedGeoid,
    selectedLevels.length > 0 ? 'levels' : null,
    selectedFunction && districtsSelected ? 'function' : null,
    districtCountyActive ? 'district_county' : null,
    minPopulation ? 'min_population' : null,
    hasWebsite ? 'website' : null,
  ].filter(Boolean).length

  return (
    <div
      className={`min-h-screen page-bg transition-[padding] duration-300 ${
        showFilters ? 'md:pr-96' : ''
      }`}
    >
      <div className="max-w-6xl mx-auto px-6 pb-6">
        {/* Back button — very first element on the page */}
        <button
          onClick={() => navigate(-1)}
          className="flex items-center gap-1.5 text-sm text-gray-600 hover:text-gray-900 transition-colors pt-4 pb-3"
        >
          <ArrowLeftIcon className="h-4 w-4" />
          Back
        </button>

        {/* Header card — title + search, matching Browse Topics/Causes style. */}
        <div className="bg-white rounded-lg shadow-sm p-6 mb-6">
          <h1 className="text-3xl font-bold text-gray-900">Places</h1>

          {/* Search Bar + single Filters button on one row (matches the main
              Search page). All filter controls — levels, state, and the advanced
              data-availability toggles — live in the flyout below. */}
          <div className="flex items-stretch gap-3 mt-4">
            <form onSubmit={handleSearch} className="flex flex-1 items-stretch gap-3">
              <div className="relative flex-1">
                <input
                  ref={searchInputRef}
                  type="text"
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  placeholder="Search for cities, counties, states, school districts..."
                  className="w-full pl-4 pr-12 py-3 rounded-lg border-2 border-gray-200 bg-gray-50 focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent text-lg text-gray-900 shadow-sm"
                />

                {query && (
                  <button
                    type="button"
                    onClick={() => {
                      setQuery('')
                      applyFilters({ q: '' })
                      searchInputRef.current?.focus()
                    }}
                    className="absolute right-4 top-3.5 text-gray-500 hover:text-gray-700"
                  aria-label="Clear search"
                  >
                    <XMarkIcon className="h-6 w-6" aria-hidden="true" />
                  </button>
                )}
              </div>
              <button
                type="submit"
                aria-label="Search"
                className="flex shrink-0 items-center justify-center rounded-lg bg-primary-600 px-5 text-white transition-colors hover:bg-primary-700"
              >
                <MagnifyingGlassIcon className="h-6 w-6" />
              </button>
            </form>

            <button
              onClick={() => setShowFilters(!showFilters)}
              className={`flex-shrink-0 flex items-center gap-2 px-3 sm:px-4 py-3 rounded-lg border-2 transition-colors text-sm ${
                showFilters
                  ? 'border-primary-500 bg-primary-50 text-primary-700'
                  : 'border-gray-300 text-gray-700 hover:border-gray-400 hover:bg-gray-50'
              }`}
            >
              <AdjustmentsHorizontalIcon className="h-4 w-4 sm:h-5 sm:w-5" />
              <span>Filters</span>
              {activeFilterCount > 0 && (
                <span className="ml-1 px-2 py-0.5 bg-primary-600 text-white text-xs rounded-full">
                  {activeFilterCount}
                </span>
              )}
            </button>
          </div>

          {/* Active Filters Display */}
          {anyFilter && (
            <div className="mt-3 flex items-center gap-2 flex-wrap">
              <span className="text-sm text-gray-600">Active filters:</span>
              {selectedState && (
                <span className="inline-flex items-center gap-1 px-3 py-1 bg-blue-100 text-blue-800 rounded-full text-sm">
                  State: {selectedState}
                  <button
                    onClick={() => applyFilters({ state: '' })}
                    aria-label="Remove the state filter"
                    className="hover:bg-blue-200 rounded-full p-0.5"
                  >
                    <XMarkIcon className="h-3 w-3" />
                  </button>
                </span>
              )}
              {selectedCity && (
                <span className="inline-flex items-center gap-1 px-3 py-1 bg-green-100 text-green-800 rounded-full text-sm">
                  City: {selectedCity}
                  <button
                    onClick={() => applyFilters({ city: '', geoid: '' })}
                    aria-label="Remove the city filter"
                    className="hover:bg-green-200 rounded-full p-0.5"
                  >
                    <XMarkIcon className="h-3 w-3" />
                  </button>
                </span>
              )}
              {selectedCounty && (
                <span className="inline-flex items-center gap-1 px-3 py-1 bg-amber-100 text-amber-800 rounded-full text-sm">
                  County: {selectedCounty}
                  <button
                    onClick={() => applyFilters({ county: '' })}
                    aria-label="Remove the county filter"
                    className="hover:bg-amber-200 rounded-full p-0.5"
                  >
                    <XMarkIcon className="h-3 w-3" />
                  </button>
                </span>
              )}
              {selectedLevels.length > 0 && (
                <span className="inline-flex items-center gap-1 px-3 py-1 bg-purple-100 text-purple-800 rounded-full text-sm">
                  {selectedLevels.length} Level{selectedLevels.length > 1 ? 's' : ''}
                  <button
                    onClick={() => applyFilters({ levels: [] })}
                    aria-label="Remove the level filter"
                    className="hover:bg-purple-200 rounded-full p-0.5"
                  >
                    <XMarkIcon className="h-3 w-3" />
                  </button>
                </span>
              )}
              {minPopulation > 0 && (
                <span className="inline-flex items-center gap-1 px-3 py-1 bg-blue-100 text-blue-800 rounded-full text-sm">
                  {minPopulation.toLocaleString()} or more people
                  <button
                    onClick={() => applyFilters({ minPopulation: 0 })}
                    aria-label="Remove the population filter"
                    className="hover:bg-blue-200 rounded-full p-0.5"
                  >
                    <XMarkIcon className="h-3 w-3" />
                  </button>
                </span>
              )}
              {hasWebsite && (
                <span className="inline-flex items-center gap-1 px-3 py-1 bg-blue-100 text-blue-800 rounded-full text-sm">
                  Has a website
                  <button
                    onClick={() => applyFilters({ hasWebsite: false })}
                    aria-label="Remove the website filter"
                    className="hover:bg-blue-200 rounded-full p-0.5"
                  >
                    <XMarkIcon className="h-3 w-3" />
                  </button>
                </span>
              )}
            </div>
          )}

          {/* Filters Flyout — levels, state, and advanced data-availability
              filters consolidated into a single right-hand panel, matching the
              main Search page. */}
          {showFilters && (
            <>
              {/* Backdrop — only on mobile, where the panel covers the screen.
                  On md+ the panel docks and the page content (incl. the map)
                  reflows beside it, so we never dim/cover the map there. */}
              <div
                className="fixed inset-0 bg-black bg-opacity-50 z-40 md:hidden"
                onClick={() => setShowFilters(false)}
              />

              {/* Sidebar */}
              <div className="fixed right-0 top-0 h-full w-full md:w-96 bg-white shadow-2xl z-50 overflow-y-auto">
                <div className="p-6">
                  {/* Header */}
                  <div className="flex items-center justify-between mb-6">
                    <h3 className="text-xl font-bold text-gray-900">Filters</h3>
                    <button
                      onClick={() => setShowFilters(false)}
                      className="p-2 text-gray-600 hover:text-gray-800 hover:bg-gray-100 rounded-md transition-colors"
                    >
                      <XMarkIcon className="h-6 w-6" />
                    </button>
                  </div>

                  {/* Filters */}
                  <div className="space-y-6">
                    {/* Jurisdiction Levels */}
                    <div>
                      <label className="block text-sm font-medium text-gray-700 mb-3">
                        Levels
                      </label>
                      <div className="flex flex-wrap gap-2">
                        {JURISDICTION_LEVELS.map((level) => (
                          <button
                            key={level.id}
                            onClick={() => toggleLevel(level.id)}
                            className={`flex items-center gap-1.5 px-3 py-1.5 rounded-full border-2 transition-all text-sm ${
                              selectedLevels.includes(level.id)
                                ? `${getLevelColor(level.id)} border-current font-medium shadow-sm`
                                : 'border-gray-300 bg-white text-gray-600 hover:border-gray-400 hover:bg-gray-50'
                            }`}
                          >
                            {selectedLevels.includes(level.id) && (
                              <CheckIcon className="h-4 w-4 flex-shrink-0" />
                            )}
                            <span>{level.icon}</span>
                            <span>{level.label}</span>
                          </button>
                        ))}
                      </div>
                    </div>

                    {/* #2873: special-district function, shown only with the Special Districts level */}
                    {districtsSelected && (
                      <div>
                        <label htmlFor="district-function" className="block text-sm font-medium text-gray-700 mb-2">
                          What the district does
                        </label>
                        <select
                          id="district-function"
                          value={selectedFunction}
                          onChange={(e) => applyFilters({ districtFunction: e.target.value })}
                          className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500 focus:outline-none text-sm"
                        >
                          <option value="">All functions</option>
                          {(functionData?.functions ?? []).map((f) => (
                            <option key={f.code} value={f.code}>
                              {f.name} ({f.districts.toLocaleString()})
                            </option>
                          ))}
                        </select>
                      </div>
                    )}

                    {/* State Filter */}
                    <div>
                      <label className="block text-sm font-medium text-gray-700 mb-2">
                        State
                      </label>
                      <StateSelect
                        value={selectedState}
                        onChange={(code) => applyFilters({ state: code })}
                      />
                    </div>

                    {/* City Filter — free text (matched ILIKE on city /
                        jurisdiction name server-side). Applied on Enter or via
                        the Apply Filters button so we don't search per keystroke. */}
                    <div>
                      <label htmlFor="places-city-filter" className="block text-sm font-medium text-gray-700 mb-2">
                        City
                      </label>
                      <input
                        id="places-city-filter"
                        type="text"
                        value={cityDraft}
                        onChange={(e) => setCityDraft(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter') applyFilters({ city: cityDraft.trim() })
                        }}
                        placeholder="e.g. Tuscaloosa"
                        className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500 text-gray-900 bg-white"
                      />
                    </div>

                    {/* #4145: only filters the search can apply. No served column says which places have a YouTube channel or a
                        meeting platform, so there is no box for either. */}
                    <label className="flex items-center gap-3 p-3 bg-gray-50 rounded-lg hover:bg-gray-100 cursor-pointer transition-colors">
                      <input
                        type="checkbox"
                        checked={hasWebsite}
                        onChange={(e) => applyFilters({ hasWebsite: e.target.checked })}
                        className="h-4 w-4 text-primary-600 focus:ring-primary-500 border-gray-300 rounded"
                      />
                      <span className="text-sm font-medium text-gray-900">Has a website</span>
                    </label>

                    <div>
                      <label htmlFor="places-min-population" className="block text-sm font-medium text-gray-700 mb-2">
                        Minimum population
                      </label>
                      <select
                        id="places-min-population"
                        value={minPopulation || ''}
                        onChange={(e) => applyFilters({ minPopulation: Number(e.target.value) })}
                        aria-describedby="places-min-population-note"
                        className="w-full px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500 text-gray-900 bg-white"
                      >
                        <option value="">Any size</option>
                        {MIN_POPULATIONS.map((n) => (
                          <option key={n} value={n}>
                            {n.toLocaleString()} or more
                          </option>
                        ))}
                      </select>
                      <p id="places-min-population-note" className="mt-1 text-xs text-gray-600">
                        {NO_POPULATION_NOTE}
                      </p>
                    </div>
                  </div>

                  {/* Footer Actions */}
                  <div className="mt-8 pt-6 border-t border-gray-200 space-y-3">
                    <button
                      onClick={() => {
                        setCityDraft('')
                        applyFilters({ ...NO_PLACES_FILTERS, q: activeQuery })
                      }}
                      className="w-full px-4 py-2.5 bg-gray-200 text-gray-700 rounded-md hover:bg-gray-300 transition-colors font-medium"
                    >
                      Clear All Filters
                    </button>
                    <button
                      onClick={() => {
                        setShowFilters(false)
                        applyFilters({ city: cityDraft.trim() })
                      }}
                      className="w-full px-4 py-2.5 bg-primary-600 text-white rounded-md hover:bg-primary-700 transition-colors font-medium"
                    >
                      Apply Filters
                    </button>
                  </div>
                </div>
              </div>
            </>
          )}
        </div>

        {/* Clustered pin map of every indexed place (state/county/city/school
            district levels, each independently filterable). Always shown — it's
            a global explore tool independent of the list filters below, so a
            filtered deep-link (e.g. ?state=AL&city=Tuscaloosa) keeps the map.
            The active state/city/level filters scope and zoom the map live. */}
        {/* #2934: districts have no coordinates, so a places map would contradict a districts-only list. */}
        {!districtsOnly && (
          <>
            {(minPopulation > 0 || hasWebsite) && (
              <p className="mb-2 text-sm text-gray-600" data-testid="map-not-narrowed">
                The population and website filters narrow the list below, not this map.
              </p>
            )}
            <PlaceClusterMap filterState={selectedState} filterCity={selectedCity} filterLevels={selectedLevels} />
          </>
        )}

        {/* Places browse — state-grouped chips of real indexed places. Shown
            only in browse mode (no active query/filters). Every city is a real
            row from the jurisdictions search API, linked to its place home. */}
        {isBrowseMode && (
          <div ref={browseRef} className="bg-white rounded-lg shadow-sm p-6 mb-6">
            {/* "Find a state" filter */}
            <div className="relative mb-6 max-w-md">
              <MapPinIcon className="absolute left-3 top-1/2 -translate-y-1/2 h-5 w-5 text-gray-500" />
              <input
                type="text"
                value={stateFilter}
                onChange={(e) => setStateFilter(e.target.value)}
                placeholder="Type to find a state…"
                className="w-full pl-10 pr-10 py-2.5 border border-gray-300 rounded-lg focus:ring-2 focus:ring-primary-500 focus:border-primary-500 focus:outline-none"
              />
              {stateFilter && (
                <button
                  onClick={() => setStateFilter('')}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-gray-500 hover:text-gray-600"
                  aria-label="Clear state filter"
                >
                  <XMarkIcon className="h-5 w-5" />
                </button>
              )}
            </div>

            {isBrowseLoading && (
              <div className="text-center py-12">
                <div className="inline-block animate-spin rounded-full h-10 w-10 border-b-2 border-primary-500"></div>
                <p className="mt-4 text-gray-600">Loading places…</p>
              </div>
            )}

            {!isBrowseLoading && visibleGroups.length === 0 && (
              <p className="text-center py-12 text-gray-500">
                {placeGroups.length === 0
                  ? 'No places indexed yet.'
                  : `No states match "${stateFilter}".`}
              </p>
            )}

            {!isBrowseLoading && visibleGroups.length > 0 && (
              <div className="space-y-6">
                {visibleGroups.map((group) => (
                  <div key={group.stateCode}>
                    <h2 className="text-lg font-bold text-gray-900 mb-3">{group.stateName}</h2>
                    <div className="flex flex-wrap gap-2">
                      {group.places.map((place) => (
                        <Link
                          key={place.metadata!.geoid as string}
                          to={`/jurisdiction/${encodeURIComponent(place.metadata!.geoid as string)}/meetings`}
                          className="inline-flex items-center px-3 py-1.5 rounded-full bg-primary-50 text-primary-700 text-sm font-medium border border-primary-100 hover:bg-primary-100 hover:border-primary-500 transition-colors"
                        >
                          {place.title}
                        </Link>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Search Results */}
        {(activeQuery || selectedState || selectedLevels.length > 0 || searchResults) && (
          <div>
            {isSearching && (
              <div className="text-center py-12">
                <div className="inline-block animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600"></div>
                <p className="mt-4 text-gray-600">Searching...</p>
              </div>
            )}

            {error && (
              <div className="bg-red-50 border border-red-200 rounded-lg p-6 text-center">
                <p className="text-red-600">Error loading search results. Please try again.</p>
              </div>
            )}

            {searchResults && searchResults.total_results !== undefined && searchResults.pagination && (
              <>
                {/* Results Summary */}
                <div className="mb-6">
                  {districtsOnly ? (
                    // #2934: name what is listed. The count is the real total from public.special_districts for the
                    // same state and function; with a text or city filter it doesn't apply, so no number is shown.
                    <h2 className="text-xl font-semibold text-gray-900">
                      {districtHeadline}
                      {searchResults.total_results > 0 && (
                        <span className="text-base font-normal text-gray-600 ml-2">
                          (showing {searchResults.pagination.offset + 1}-
                          {searchResults.pagination.offset + searchResults.results.jurisdictions.length})
                        </span>
                      )}
                    </h2>
                  ) : null}
                  {districtsOnly && districtCountyActive ? (
                    // #2927: a one-county list (by the district's mailing address) can broaden to the whole state.
                    <p className="text-sm text-gray-600 mt-1" data-testid="district-county-scope">
                      Listed by the county of each district's mailing address.{' '}
                      <button
                        type="button"
                        onClick={() => applyFilters({ districtCounty: '' })}
                        className="text-primary-600 hover:text-primary-700 underline font-medium"
                      >
                        {stateName ? `All of ${stateName}` : 'All counties'}
                      </button>
                    </p>
                  ) : null}
                  {districtsOnly ? null : (
                    <>
                  <h2 className="text-xl font-semibold text-gray-900">
                    {searchResults.query ? (
                      <>
                        {searchResults.total_results.toLocaleString()} jurisdictions for "{searchResults.query}"
                        {searchResults.total_results > 0 && (
                          <span className="text-base font-normal text-gray-600 ml-2">
                            (showing {searchResults.pagination.offset + 1}-
                            {Math.min(searchResults.pagination.offset + searchResults.pagination.limit, searchResults.total_results)})
                          </span>
                        )}
                      </>
                    ) : (
                      <>
                        {searchResults.total_results.toLocaleString()} jurisdictions
                        {searchResults.total_results > 0 && (
                          <span className="text-base font-normal text-gray-600 ml-2">
                            (showing {searchResults.pagination.offset + 1}-
                            {Math.min(searchResults.pagination.offset + searchResults.pagination.limit, searchResults.total_results)})
                          </span>
                        )}
                      </>
                    )}
                  </h2>
                  {selectedState && (
                    <p className="text-sm text-gray-600 mt-1">
                      Filtered by state: {selectedState}
                    </p>
                  )}
                  {districtsSelected && selectedFunction && (
                    <p className="text-sm text-gray-600 mt-1">
                      Special districts: {selectedFunctionName || `function ${selectedFunction}`}
                    </p>
                  )}
                    </>
                  )}
                  {minPopulation > 0 && (
                    <p className="text-sm text-gray-600 mt-1" data-testid="min-population-scope">
                      With {minPopulation.toLocaleString()} or more people. {NO_POPULATION_NOTE}
                    </p>
                  )}
                  {hasWebsite && (
                    <p className="text-sm text-gray-600 mt-1" data-testid="website-scope">
                      With a website on record.
                    </p>
                  )}
                </div>

                {/* Results */}
                <div className="space-y-4">
                  {searchResults.results.jurisdictions.map((result, index) => (
                    <JurisdictionDiscovery
                      key={index}
                      jurisdiction={{
                        jurisdiction_id: result.metadata.geoid,
                        name: result.title,
                        // #2873: match evidence on district tiles: what it does and its county.
                        kind:
                          result.metadata.type === 'special_district'
                            ? [
                                result.metadata.district_function || 'Special district',
                                [result.metadata.county, result.metadata.state_code].filter(Boolean).join(', '),
                              ]
                                .filter(Boolean)
                                .join(' · ')
                            : undefined,
                        state: result.metadata.state || '',
                        website: result.metadata.website,
                        youtube_channels: result.metadata.youtube_channels,
                        facebook: result.metadata.facebook,
                        twitter: result.metadata.twitter,
                        agenda_portal: result.metadata.agenda_portal,
                        meeting_platform: result.metadata.meeting_platform,
                        completeness: result.metadata.completeness
                      }}
                    />
                  ))}
                </div>

                {/* No Results */}
                {searchResults.total_results === 0 && (
                  <div className="bg-gray-50 border border-gray-200 rounded-lg p-12 text-center">
                    <MapPinIcon className="h-16 w-16 text-gray-500 mx-auto mb-4" />
                    <h3 className="text-xl font-semibold text-gray-900 mb-2">No jurisdictions found</h3>
                    <p className="text-gray-600">
                      Try adjusting your search terms or filters
                    </p>
                  </div>
                )}

                {/* Pagination */}
                {searchResults.total_results > 0 && searchResults.pagination.total_pages > 1 && (
                  <div className="mt-8 flex items-center justify-center gap-2">
                    <button
                      onClick={() => handlePageChange(currentPage - 1)}
                      disabled={!searchResults.pagination.has_prev}
                      className={`px-4 py-2 rounded-lg ${
                        searchResults.pagination.has_prev
                          ? 'bg-white border border-gray-300 text-gray-700 hover:bg-gray-50'
                          : 'bg-gray-100 text-gray-600 cursor-not-allowed'
                      }`}
                    >
                      Previous
                    </button>
                    
                    <div className="flex items-center gap-2">
                      {pageWindow(currentPage, searchResults.pagination.total_pages).map((pageNum) => {
                        return (
                          <button
                            key={pageNum}
                            onClick={() => handlePageChange(pageNum)}
                            className={`px-4 py-2 rounded-lg ${
                              currentPage === pageNum
                                ? 'bg-primary-600 text-white'
                                : 'bg-white border border-gray-300 text-gray-700 hover:bg-gray-50'
                            }`}
                          >
                            {pageNum}
                          </button>
                        )
                      })}
                    </div>
                    
                    <button
                      onClick={() => handlePageChange(currentPage + 1)}
                      disabled={!searchResults.pagination.has_next}
                      className={`px-4 py-2 rounded-lg ${
                        searchResults.pagination.has_next
                          ? 'bg-white border border-gray-300 text-gray-700 hover:bg-gray-50'
                          : 'bg-gray-100 text-gray-600 cursor-not-allowed'
                      }`}
                    >
                      Next
                    </button>
                  </div>
                )}
              </>
            )}
          </div>
        )}
      </div>
    </div>
  )
}
