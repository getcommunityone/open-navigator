import { useState, useEffect, useRef } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import api from '../lib/api'
import { MagnifyingGlassIcon, UserGroupIcon } from '@heroicons/react/24/outline'
import { useLocation } from '../contexts/LocationContext'
import FollowTargetButton from '../components/FollowTargetButton'
import { useAuth } from '../contexts/AuthContext'
import { fetchMyFollows, followKeys } from '../lib/follows'
import { STATE_CODE_TO_NAME } from '../utils/stateMapping'
import { OPEN_FIND_TOWN_EVENT } from '../utils/nextSteps'
import PanelSkeleton from '../components/loading/PanelSkeleton'
import NeutralLineNote from '../components/NeutralLineNote'

interface Person {
  /** The official's stable id (contact_official.id = person_government.person_id, the /person/:id id); never a list position (#3569). */
  id: string
  name: string
  specificRole: string
  organization: string
  location: string
  stateCode?: string
  contact?: string
}

interface LeaderResult {
  title?: string
  metadata?: {
    id?: unknown
    name?: string
    title?: string
    role_type?: string
    /** The government or body they serve, as the API names it ("Auburn Government", "Office of the Governor"). */
    jurisdiction?: string
    state?: string
    state_code?: unknown
    city?: string
    email?: string
  }
}

/**
 * Leader search results -> cards. Each card keeps the official's own id from the API (`metadata.id`), so Follow and the
 * card key name that person whatever the list order (#3569: it used to be the card's position). Results without an id
 * are left out rather than given a made-up one.
 */
// eslint-disable-next-line react-refresh/only-export-components
export function toPeople(results: LeaderResult[]): Person[] {
  const people: Person[] = []
  for (const r of results) {
    const m = r?.metadata
    if (!m || typeof m.id !== 'string' || m.id.trim() === '') continue
    people.push({
      id: m.id,
      name: m.name || r.title || 'Unknown', // metadata.name canonical; title fallback
      specificRole: m.title || m.role_type || 'Official',
      organization: m.jurisdiction?.replace(/ Government$/, '').trim() || m.state || 'Government',
      location: `${m.city || m.state || ''}`.trim(),
      stateCode: typeof m.state_code === 'string' ? m.state_code : undefined,
      contact: m.email || undefined,
    })
  }
  return people
}

/** Officials per page (the API's maximum). */
const PAGE_SIZE = 100

/**
 * The count line (#4565): the state's real total from the API, never the page's 100 rows as if they were all. With no total
 * from the API, it says only what is on this page.
 */
// eslint-disable-next-line react-refresh/only-export-components
export function officialsSummary(o: {
  total: number | null
  shown: number
  onPage: number
  page: number
  stateName: string
  filtered: boolean
}): string {
  if (o.total === null) return `Showing ${o.shown} of ${o.onPage} officials on this page`
  if (!o.filtered && o.onPage > 0) {
    const first = (o.page - 1) * PAGE_SIZE + 1
    const last = first + o.onPage - 1
    return `Showing ${first.toLocaleString()}–${last.toLocaleString()} of ${o.total.toLocaleString()} officials in ${o.stateName}`
  }
  return `Showing ${o.shown} of the ${o.onPage} officials on this page (${o.total.toLocaleString()} in ${o.stateName})`
}

export default function PeopleFinder() {
  const [searchQuery, setSearchQuery] = useState('')
  const [selectedCity, setSelectedCity] = useState<string>('all')
  const [currentPage, setCurrentPage] = useState(1)
  const { location } = useLocation()
  const { isAuthenticated } = useAuth()

  // The leaders this reader follows, loaded once for every card (not one call per card).
  const { data: myLeaderIds } = useQuery({
    queryKey: [...followKeys.list('leader'), 'ids'],
    queryFn: async () => new Set((await fetchMyFollows('leader')).map((f) => f.target_id)),
    enabled: isAuthenticated,
    retry: false,
  })

  // Default to Alabama if no location is set
  const defaultState = 'AL'
  const effectiveState = location?.state || defaultState
  
  // Use location.city as default if available
  const defaultCity = location?.city || null

  // Fetch contacts from API
  const { data: contactsData, isLoading, error } = useQuery({
    queryKey: ['people-finder', effectiveState, currentPage],
    queryFn: async () => {
      const params: any = {
        types: 'leaders',
        limit: PAGE_SIZE, // API max is 100
        state: effectiveState,
        page: currentPage
      }
      
      const response = await api.get('/search', { params })
      return response.data
    },
    staleTime: 60000, // Cache for 1 minute
  })

  // Convert API leader (government official) results to Person format
  const personResults = contactsData?.results?.leaders ?? []
  const people: Person[] = toPeople(personResults)
  // The state's real total from the API (type_totals.leaders), not the rows on this page; null when it isn't sent.
  const rawTotal = contactsData?.type_totals?.leaders
  const total: number | null = typeof rawTotal === 'number' ? rawTotal : null
  const stateName = STATE_CODE_TO_NAME[effectiveState] ?? effectiveState

  // Get unique cities for filter dropdown
  const cities = Array.from(new Set(people.map(p => p.organization).filter(Boolean))).sort()
  
  // Auto-select user's city if they have a location set
  // Once only, so the reader can still choose every place afterwards.
  const pickedHomeCity = useRef(false)
  useEffect(() => {
    if (!pickedHomeCity.current && defaultCity && cities.includes(defaultCity)) {
      pickedHomeCity.current = true
      setSelectedCity(defaultCity)
    }
  }, [defaultCity, cities])
  
  // Add summary counts by city
  const cityCounts = people.reduce((acc, person) => {
    const city = person.organization || 'Unknown'
    acc[city] = (acc[city] || 0) + 1
    return acc
  }, {} as Record<string, number>)

  const filteredPeople = people.filter(person => {
    const matchesSearch = searchQuery === '' || 
      person.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
      person.organization.toLowerCase().includes(searchQuery.toLowerCase()) ||
      person.location.toLowerCase().includes(searchQuery.toLowerCase()) ||
      person.specificRole.toLowerCase().includes(searchQuery.toLowerCase())
    
    // City filter
    const matchesCity = selectedCity === 'all' || person.organization === selectedCity
    
    return matchesSearch && matchesCity
  })

  return (
    <div className="p-8">
      <div className="mb-8">
        <h1 className="text-3xl font-bold mb-2" style={{ color: '#354F52' }}>
          Find Leaders
        </h1>
        <p className="text-gray-600">
          Elected and appointed officials
          <span className="font-medium text-primary-600"> in {stateName}</span>
        </p>
        <NeutralLineNote />
        {!location?.state && (
          <p className="mt-1 text-sm text-gray-600">
            {stateName} is shown because you haven't chosen a place yet.{' '}
            <button
              type="button"
              onClick={() => window.dispatchEvent(new Event(OPEN_FIND_TOWN_EVENT))}
              className="font-semibold text-teal-800 underline"
            >
              Choose your place
            </button>
          </p>
        )}
      </div>

      {/* Loading State */}
      {isLoading && <PanelSkeleton what="the people" minHeight={160} />}

      {/* Error State */}
      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-6 mb-8">
          <h3 className="text-red-800 font-semibold mb-2">Error loading people</h3>
          <p className="text-red-600 text-sm">
            {error instanceof Error ? error.message : 'Failed to load people from the API'}
          </p>
          <button 
            onClick={() => window.location.reload()} 
            className="mt-3 px-4 py-2 bg-red-600 text-white rounded hover:bg-red-700"
          >
            Reload Page
          </button>
        </div>
      )}

      {/* Search Bar and Filters */}
      {!isLoading && !error && (
        <>
      <div className="mb-6 space-y-4">
        {/* Search Input */}
        <div className="relative">
          <input
            type="text"
            placeholder="Search by name, title, organization, or location..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full px-4 py-3 pl-12 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-transparent text-gray-900"
          />
          <MagnifyingGlassIcon className="absolute left-4 top-3.5 h-6 w-6 text-gray-500" />
        </div>

        {/* City Filter Dropdown */}
        <div className="flex flex-wrap gap-x-4 gap-y-2 items-center">
          <label htmlFor="city-filter" className="text-sm font-medium text-gray-700">
            Government or body:
          </label>
          <select
            id="city-filter"
            value={selectedCity}
            onChange={(e) => {
              setSelectedCity(e.target.value)
              setCurrentPage(1) // Reset to first page when filter changes
            }}
            className="max-w-full px-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-primary-500 text-gray-900"
          >
            <option value="all">All on this page ({people.length} officials)</option>
            {cities.map((city) => (
              <option key={city} value={city}>
                {city} ({cityCounts[city]} officials)
              </option>
            ))}
          </select>

          {/* Clear Filters */}
          {(selectedCity !== 'all' || searchQuery !== '') && (
            <button
              onClick={() => {
                setSelectedCity('all')
                setSearchQuery('')
                setCurrentPage(1)
              }}
              className="px-4 py-2 text-sm text-gray-600 hover:text-gray-900 underline"
            >
              Clear all filters
            </button>
          )}
        </div>

        {/* Summary Info */}
        <div className="flex items-center gap-4 text-sm text-gray-600">
          <span>
            {officialsSummary({
              total,
              shown: filteredPeople.length,
              onPage: people.length,
              page: currentPage,
              stateName,
              filtered: selectedCity !== 'all' || searchQuery !== '',
            })}
          </span>
          {selectedCity !== 'all' && (
            <span className="font-medium text-primary-600">
              • Filtered to {selectedCity}
            </span>
          )}
        </div>
      </div>

      {/* Results */}
      <div>
        <div className="flex justify-between items-center mb-4">
          <h2 className="text-xl font-semibold" style={{ color: '#354F52' }}>
            Officials
          </h2>

          {/* Pagination Controls */}
          {contactsData && contactsData.pagination && (
            <div className="flex items-center gap-2">
              <button
                onClick={() => setCurrentPage(p => Math.max(1, p - 1))}
                disabled={!contactsData.pagination.has_prev}
                className="px-3 py-1 border rounded disabled:opacity-50 disabled:cursor-not-allowed hover:bg-gray-50"
              >
                ← Prev
              </button>
              <span className="text-sm text-gray-600">
                Page {currentPage} of {contactsData.pagination.total_pages}
              </span>
              <button
                onClick={() => setCurrentPage(p => p + 1)}
                disabled={!contactsData.pagination.has_next}
                className="px-3 py-1 border rounded disabled:opacity-50 disabled:cursor-not-allowed hover:bg-gray-50"
              >
                Next →
              </button>
            </div>
          )}
        </div>

        {filteredPeople.length === 0 ? (
          <div className="bg-white rounded-lg shadow-md p-8 text-center">
            <p className="text-gray-500">No people found matching your criteria</p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {filteredPeople.map((person) => {
              return (
                <div key={person.id} className="bg-white rounded-lg shadow-md p-6 hover:shadow-lg transition-shadow">
                  <div className="flex items-start gap-3 mb-3">
                    <UserGroupIcon className="h-6 w-6 mt-1" style={{ color: '#354F52' }} aria-hidden />
                    <div className="flex-1">
                      <h3 className="font-semibold text-lg" style={{ color: '#354F52' }}>
                        <Link to={`/person/${encodeURIComponent(person.id)}`} className="underline decoration-stone-300 underline-offset-4 hover:decoration-current">
                          {person.name}
                        </Link>
                      </h3>
                      <p className="text-sm font-medium" style={{ color: '#354F52' }}>
                        {person.specificRole}
                      </p>
                    </div>
                  </div>
                  
                  <div className="space-y-2 text-sm mb-4">
                    <div>
                      <span className="font-medium text-gray-700">Serves:</span>
                      <p className="text-gray-600">{person.organization}</p>
                    </div>
                    <div>
                      <span className="font-medium text-gray-700">Location:</span>
                      <p className="text-gray-600">{person.location}</p>
                    </div>
                    {person.contact && (
                      <div>
                        <span className="font-medium text-gray-700">Contact:</span>
                        {person.contact.includes('@') ? (
                          <a 
                            href={`mailto:${person.contact}`}
                            className="text-cyan-700 hover:underline block"
                          >
                            {person.contact}
                          </a>
                        ) : (
                          <p className="text-gray-600">{person.contact}</p>
                        )}
                      </div>
                    )}
                  </div>

                  {/* Follow button (LinkedIn/Facebook style) */}
                  <div className="pt-4 border-t border-gray-100">
                    {/* The official's own id; the server's real follow state; no count on a card (#3569). */}
                    <FollowTargetButton
                      targetType="leader"
                      targetId={person.id}
                      name={person.name}
                      stateCode={person.stateCode}
                      showCount={false}
                      following={isAuthenticated ? (myLeaderIds?.has(person.id) ?? false) : undefined}
                      compact
                    />
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>
      </>
      )}
    </div>
  )
}
