import { useState, useEffect } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useLocation } from '../contexts/LocationContext'
import { NEUTRAL_LINE } from '../utils/neutralLine'
import { nonprofitQuery, placeFromLink } from '../utils/nonprofitPlace'
import { formatCurrency, formatCityState } from '../utils/formatters'
import { tracedFetch } from '../lib/api'
import InlineSkeleton from '../components/loading/InlineSkeleton'
import PanelSkeleton from '../components/loading/PanelSkeleton'

interface Nonprofit {
  source: string
  ein: string
  name: string
  city?: string
  state?: string
  description?: string
  mission?: string
  logo_url?: string
  website_url?: string
  ntee_code?: string
  ntee_description?: string
  revenue_amount?: number
  asset_amount?: number
  income_amount?: number
  /** Its page here (#4409), where its record and any give button are; null when we have none. */
  master_org_id?: string | null
}

/** The nonprofit's name, linked to its page here when we have one (#4409). Never a link to a page that doesn't exist. */
// eslint-disable-next-line react-refresh/only-export-components
export function NonprofitName({ org }: { org: Pick<Nonprofit, 'name' | 'master_org_id'> }) {
  return (
    <h3 className="text-lg font-semibold text-gray-900">
      {org.master_org_id ? (
        <Link to={`/organizations/${encodeURIComponent(org.master_org_id)}`} className="text-teal-800 underline underline-offset-4 hover:text-teal-900">
          {org.name}
        </Link>
      ) : (
        org.name
      )}
    </h3>
  )
}

export default function Nonprofits() {
  const [params] = useSearchParams()
  const { location: savedPlace } = useLocation()
  const [nonprofits, setNonprofits] = useState<Nonprofit[]>([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  // The place in the link, else the reader's saved place. With neither, the page waits for a place (#4353).
  const [place, setPlace] = useState(() => placeFromLink(params) || placeFromLink(savedPlace))
  const [searched, setSearched] = useState('')

  const searchNonprofits = async () => {
    const wanted = place.trim()
    if (!wanted) return
    setLoading(true)
    setError(null)

    try {
      const response = await tracedFetch(`/api/nonprofits?${nonprofitQuery(wanted)}`)
      if (!response.ok) throw new Error('Failed to fetch nonprofits')

      const data = await response.json()
      setNonprofits(data.nonprofits || [])
      setSearched(wanted)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'An error occurred')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    searchNonprofits()
  }, [])

  // formatCurrency imported from utils/formatters

  return (
    <div className="min-h-screen p-8" style={{ backgroundColor: '#F1F5F9' }}>
      <div className="max-w-7xl mx-auto space-y-6">
        <div>
          <h1 className="text-3xl font-bold mb-2" style={{ color: '#354F52' }}>Nonprofits</h1>
          <p className="text-gray-600">
            Find nonprofits in a city or a whole state. A listing is not an endorsement.
          </p>
        </div>

      {/* Search Form */}
      <div className="bg-white rounded-lg shadow-sm p-6">
        <form
          className="flex flex-col gap-4 sm:flex-row sm:items-end"
          onSubmit={(e) => {
            e.preventDefault()
            void searchNonprofits()
          }}
        >
          <div className="flex-1">
            <label htmlFor="nonprofit-place" className="block text-sm font-medium text-gray-700 mb-1">
              City and state, or a state
            </label>
            <input
              id="nonprofit-place"
              type="text"
              value={place}
              onChange={(e) => setPlace(e.target.value)}
              className="w-full px-3 py-2 border border-gray-300 rounded-md focus:outline-none focus:ring-2 focus:ring-[#354F52] placeholder:text-gray-500"
              placeholder="For example, Athens, GA or GA"
            />
          </div>
          <button
            type="submit"
            disabled={loading || !place.trim()}
            className="px-6 py-2 bg-[#354F52] text-white rounded-md hover:bg-[#2b4043] disabled:bg-gray-500 disabled:cursor-not-allowed"
          >
            {loading ? 'Searching...' : 'Search'}
          </button>
        </form>

        <div className="mt-4 text-sm text-gray-500">
          <p>
            <strong>Data Sources:</strong> ProPublica Nonprofit Explorer • Every.org • IRS TEOS
          </p>
          <p className="mt-1">
            <a 
              href="https://projects.propublica.org/nonprofits/api" 
              target="_blank" 
              rel="noopener noreferrer"
              className="text-blue-600 hover:underline"
            >
              ProPublica API
            </a>
            {' • '}
            <a 
              href="https://www.every.org/nonprofit-api" 
              target="_blank" 
              rel="noopener noreferrer"
              className="text-blue-600 hover:underline"
            >
              Every.org API
            </a>
            {' • '}
            <a 
              href="https://www.irs.gov/charities-non-profits/tax-exempt-organization-search-bulk-data-downloads" 
              target="_blank" 
              rel="noopener noreferrer"
              className="text-blue-600 hover:underline"
            >
              IRS TEOS
            </a>
          </p>
        </div>
      </div>

      {/* Error Message */}
      {error && (
        <div className="bg-red-50 border border-red-200 rounded-lg p-4 text-red-700">
          {error}
        </div>
      )}

      {/* Results */}
      <div className="bg-white rounded-lg shadow-sm">
        <div className="px-6 py-4 border-b border-gray-200">
          <h2 className="text-lg font-semibold text-gray-900">
            {loading
              ? <InlineSkeleton width="14ch" />
              : !searched
                ? 'Enter a city and state, or a state'
                : nonprofits.length === 0
                  ? `No nonprofits found for ${searched}`
                  : `First ${nonprofits.length} results for ${searched}`}
          </h2>
        </div>
        
        <div className="divide-y divide-gray-200">
          {loading && nonprofits.length === 0 ? (
            <div className="p-4">
              <PanelSkeleton what="the nonprofits" minHeight={160} />
            </div>
          ) : nonprofits.length === 0 ? (
            <div className="px-6 py-12 text-center text-gray-500">
              {searched ? 'Try a city and its two-letter state, such as Athens, GA, or a state code alone, such as GA.' : 'Nonprofits there will show here.'}
            </div>
          ) : (
            nonprofits.map((org, index) => (
              <div key={`${org.ein}-${index}`} className="px-6 py-4 hover:bg-gray-50">
                <div className="flex items-start justify-between">
                  <div className="flex-1">
                    <div className="flex items-center gap-3">
                      {org.logo_url ? (
                        <img 
                          src={org.logo_url} 
                          alt={org.name}
                          className="w-12 h-12 rounded object-contain bg-gray-100 border border-gray-200"
                          onError={(e) => {
                            e.currentTarget.style.display = 'none'
                            const fallback = e.currentTarget.nextElementSibling as HTMLElement | null
                            if (fallback) fallback.style.display = 'flex'
                          }}
                        />
                      ) : null}
                      <div 
                        className="w-12 h-12 rounded flex items-center justify-center text-white text-lg font-bold"
                        style={{ 
                          backgroundColor: '#52796F',
                          display: org.logo_url ? 'none' : 'flex'
                        }}
                      >
                        {org.name.charAt(0)}
                      </div>
                      <div>
                        <NonprofitName org={org} />
                        <p className="text-sm text-gray-500">
                          EIN: {org.ein} • {formatCityState(org.city, org.state)}
                        </p>
                      </div>
                    </div>
                    
                    {(org.description || org.mission) && (
                      <p className="mt-2 text-gray-600">
                        {org.description || org.mission}
                      </p>
                    )}
                    
                    <div className="mt-2 flex flex-wrap gap-2">
                      {org.ntee_description && (
                        <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-blue-100 text-blue-800">
                          {org.ntee_description}
                        </span>
                      )}
                      <span className="inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium bg-gray-100 text-gray-800">
                        Source: {org.source}
                      </span>
                    </div>
                    
                    {/* Financial Info (from ProPublica) */}
                    {(org.revenue_amount || org.asset_amount) && (
                      <div className="mt-3 grid grid-cols-3 gap-4 text-sm">
                        {org.revenue_amount && (
                          <div>
                            <span className="text-gray-500">Revenue: </span>
                            <span className="font-medium text-gray-900">
                              {formatCurrency(org.revenue_amount)}
                            </span>
                          </div>
                        )}
                        {org.asset_amount && (
                          <div>
                            <span className="text-gray-500">Assets: </span>
                            <span className="font-medium text-gray-900">
                              {formatCurrency(org.asset_amount)}
                            </span>
                          </div>
                        )}
                        {org.income_amount && (
                          <div>
                            <span className="text-gray-500">Income: </span>
                            <span className="font-medium text-gray-900">
                              {formatCurrency(org.income_amount)}
                            </span>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                  
                  {org.website_url && (
                    <a
                      href={org.website_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="ml-4 px-4 py-2 bg-blue-600 text-white text-sm rounded-md hover:bg-blue-700"
                    >
                      Visit Website
                    </a>
                  )}
                </div>
              </div>
            ))
          )}
        </div>
      </div>
      
      <p className="text-sm text-gray-600">{NEUTRAL_LINE}</p>
      </div>
    </div>
  )
}
