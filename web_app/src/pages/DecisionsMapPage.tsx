import ChartFrame from '../components/chart/ChartFrame'
import { useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { MapContainer, TileLayer, CircleMarker, Popup } from 'react-leaflet'
import { DECISION_POPUP_OPTIONS, decisionMeetingsHref } from '../lib/decisionPopup'
import { useQuery } from '@tanstack/react-query'
import api from '../lib/api'
import { withSpan } from '../instrumentation'
import { expandStateName } from '../utils/formatters'
import { STATE_CODES } from '../lib/usStates'
import { voteText } from '../components/feed/posts'
import { approximateLine, pinSpots } from '../utils/decisionPins'
import 'leaflet/dist/leaflet.css'

/**
 * A single geocoded civic-decision pin from `GET /api/decision/map`.
 *
 * NOTE: this maps the `event_decision` mart, NOT `event_policy_decision`. The
 * `/decisions/{id}` detail route resolves against a *different* mart, so do not
 * deep-link `event_decision_id` to that page (it will 404). When `geoid` is
 * present (exact source match from `event_meeting_jurisdiction`, #1158), the
 * popup links to `/jurisdiction/{geoid}/meetings`.
 */
interface DecisionPin {
  event_decision_id: number | string
  decision_id: number | string | null
  place_id: number | string | null
  latitude: number
  longitude: number
  headline: string | null
  primary_theme: string | null
  outcome: string | null
  vote_tally: { yes?: number | null; no?: number | null } | null
  jurisdiction_name: string | null
  state_code: string | null
  geoid?: string | null
  /** Wire calendar values can arrive as ISO date strings; treat as display text. */
  event_date: string | null
  normalized_address: string | null
  is_primary: boolean | null
  /** It may be a private home: the point is one inside its Census tract, named in `area_name` (#5560). */
  location_is_approximate?: boolean
  area_name?: string | null
}

/**
 * Controlled-vocabulary `primary_theme` → color. Labels mirror the canonical
 * theme strings used elsewhere in the app (see Home.tsx cause icon map). Any
 * theme not listed (or null) falls back to a neutral slate.
 */
const THEME_COLORS: Record<string, string> = {
  'Fiscal and Budget Management': '#16a34a',
  'Zoning and Land Use': '#9333ea',
  'Infrastructure and Capital Projects': '#ea580c',
  'Economic Development and Business': '#0d9488',
  'Social Protection': '#db2777',
  'Recreation, Culture, and Religion': '#d97706',
  Recreation: '#d97706',
  'General Public Services': '#2563eb',
  'Governance and Administrative Policy': '#2563eb',
  'Public Engagement and Communications': '#0891b2',
  Defense: '#64748b',
  Transportation: '#dc2626',
}
const FALLBACK_COLOR = '#475569'
/** A dot that holds decisions on more than one theme. */
const MIXED_COLOR = '#0f172a'

function themeColor(theme: string | null): string {
  if (!theme) return FALLBACK_COLOR
  return THEME_COLORS[theme] ?? FALLBACK_COLOR
}

/** One theme's colour, or the "more than one theme" colour for a dot that holds several. */
function spotColor(pins: readonly DecisionPin[]): string {
  return pins.some((p) => p.primary_theme !== pins[0].primary_theme) ? MIXED_COLOR : themeColor(pins[0].primary_theme)
}

const isApproximate = (pins: readonly DecisionPin[]): boolean => pins.every((p) => p.location_is_approximate)

/** One decision in a dot's popup. */
function DecisionDetails({ p }: { p: DecisionPin }) {
  const meetingsHref = decisionMeetingsHref(p.geoid)
  const place = approximateLine(p) ?? p.normalized_address
  const vote = voteText(p.vote_tally?.yes, p.vote_tally?.no)
  return (
    <div className="py-2 first:pt-0 last:pb-0">
      <h4 className="font-bold text-gray-900">{p.headline || 'Untitled decision'}</h4>
      {p.primary_theme && (
        <p className="mt-2 text-sm text-gray-700">
          <strong>Theme:</strong> {p.primary_theme}
        </p>
      )}
      {p.outcome && (
        <p className="text-sm text-gray-700">
          <strong>Outcome:</strong> {p.outcome}
        </p>
      )}
      {vote && (
        <p className="text-sm text-gray-700">
          <strong>Vote:</strong> {vote}
        </p>
      )}
      {p.jurisdiction_name && (
        <p className="text-sm text-gray-700">
          <strong>Jurisdiction:</strong> {p.jurisdiction_name}
          {p.state_code ? `, ${expandStateName(p.state_code)}` : ''}
        </p>
      )}
      {p.event_date && (
        <p className="text-sm text-gray-700">
          <strong>Date:</strong> {p.event_date}
        </p>
      )}
      {place && <p className="mt-1 text-xs text-gray-600">{place}</p>}
      {meetingsHref && (
        <Link
          to={meetingsHref}
          className="mt-2.5 block rounded-md bg-teal-600 px-3 py-2 text-center text-sm font-semibold text-white no-underline hover:bg-teal-700"
        >
          Open meetings →
        </Link>
      )}
    </div>
  )
}

/** Center of the contiguous US, matching the Heatmap reference. */
const US_CENTER: [number, number] = [39.8283, -98.5795]

export default function DecisionsMapPage() {
  // Deep-link support: `?state=AL` (e.g. the "Follow the money" spending headline
  // drills down here scoped to a state). Normalize to the 2-letter upper form.
  const [searchParams, setSearchParams] = useSearchParams()
  const initialState = (searchParams.get('state') || '').trim().toUpperCase()
  const [selectedState, setSelectedState] = useState<string>(
    STATE_CODES.includes(initialState) ? initialState : '',
  )
  const [selectedTheme, setSelectedTheme] = useState<string>('')

  const {
    data: pins,
    isLoading,
    isError,
  } = useQuery<DecisionPin[]>({
    queryKey: ['decisions-map', selectedState, selectedTheme],
    queryFn: async () => {
      // The most the API gives: with fewer, a dot would count and list only some of its decisions.
      const params: Record<string, string> = { limit: '5000' }
      if (selectedState) params.state = selectedState
      if (selectedTheme) params.theme = selectedTheme
      // Trace the data load with low-cardinality attributes only.
      return withSpan(
        'decisions_map.fetch',
        async () => {
          const response = await api.get('/decision/map', { params })
          // Tolerate both a bare array and an envelope ({ decisions: [...] }).
          const data = response.data
          if (Array.isArray(data)) return data as DecisionPin[]
          if (Array.isArray(data?.decisions)) return data.decisions as DecisionPin[]
          if (Array.isArray(data?.pins)) return data.pins as DecisionPin[]
          return [] as DecisionPin[]
        },
        {
          'decisions_map.has_state': !!selectedState,
          'decisions_map.has_theme': !!selectedTheme,
        },
      )
    },
  })

  // Only pins with finite coordinates are renderable — the backend returns a
  // handful of geocoded rows today, the rest get filtered out here defensively.
  const geocoded = useMemo(
    () =>
      (pins ?? []).filter(
        (p) =>
          typeof p.latitude === 'number' &&
          typeof p.longitude === 'number' &&
          Number.isFinite(p.latitude) &&
          Number.isFinite(p.longitude),
      ),
    [pins],
  )

  const spots = useMemo(() => pinSpots(geocoded), [geocoded])
  // A decision about several places has several pins: the count is of decisions, as in the popups.
  const decisionCount = useMemo(() => new Set(geocoded.map((p) => p.event_decision_id)).size, [geocoded])

  // Theme legend: the canonical themes that actually appear in the data, so the
  // legend stays relevant as the geocode backfill grows.
  const presentThemes = useMemo(() => {
    const set = new Set<string>()
    for (const p of geocoded) if (p.primary_theme) set.add(p.primary_theme)
    return Array.from(set).sort()
  }, [geocoded])

  const onStateChange = (v: string) =>
    withSpan(
      'decisions_map.filter_state',
      () => {
        setSelectedState(v)
        // Keep the URL shareable/back-button friendly in sync with the filter.
        setSearchParams(
          (prev) => {
            const next = new URLSearchParams(prev)
            if (v) next.set('state', v)
            else next.delete('state')
            return next
          },
          { replace: true },
        )
      },
      { 'decisions_map.has_state': !!v },
    )
  const onThemeChange = (v: string) =>
    withSpan('decisions_map.filter_theme', () => setSelectedTheme(v), {
      'decisions_map.has_theme': !!v,
    })

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-gray-900">Civic Decisions Map</h1>
        <p className="mt-1 text-sm text-gray-600">
          Geocoded local-government decisions nationwide, colored by policy theme.
          Coverage grows as the address geocode backfill runs.
        </p>
      </div>

      {/* Filters */}
      <div className="card flex flex-col gap-4 sm:flex-row">
        <div className="flex-1">
          <label htmlFor="decisions-map-state" className="mb-2 block text-sm font-medium text-gray-700">
            Filter by State
          </label>
          <select
            id="decisions-map-state"
            className="block w-full rounded-md border-gray-300 text-gray-900 shadow-sm focus:border-primary-500 focus:ring-primary-500"
            value={selectedState}
            onChange={(e) => onStateChange(e.target.value)}
          >
            <option value="">All States</option>
            {STATE_CODES.map((code) => (
              <option key={code} value={code}>
                {code}
              </option>
            ))}
          </select>
        </div>

        <div className="flex-1">
          <label htmlFor="decisions-map-theme" className="mb-2 block text-sm font-medium text-gray-700">
            Filter by Theme
          </label>
          <select
            id="decisions-map-theme"
            className="block w-full rounded-md border-gray-300 text-gray-900 shadow-sm focus:border-primary-500 focus:ring-primary-500"
            value={selectedTheme}
            onChange={(e) => onThemeChange(e.target.value)}
          >
            <option value="">All Themes</option>
            {Object.keys(THEME_COLORS).map((theme) => (
              <option key={theme} value={theme}>
                {theme}
              </option>
            ))}
          </select>
        </div>
      </div>

      <ChartFrame
        title={isLoading || isError
          ? 'Decisions by policy theme'
          : `${decisionCount.toLocaleString()} mapped ${decisionCount === 1 ? 'decision' : 'decisions'} in this view`}
        legendFirst
        legend={
          <div className="flex flex-wrap gap-x-4 gap-y-2">
            <span>Larger dots mark primary decisions.</span>
            {spots.some((s) => s.pins.length > 1) && <span>The largest dots hold several decisions. Select one to read them all.</span>}
            {spots.some((s) => isApproximate(s.pins)) && (
              <span className="flex items-center gap-2">
                <i className="h-3 w-3 rounded-full border border-dashed border-slate-700" />
                An address that may be a private home: shown at a point inside its Census tract
              </span>
            )}
            {[...presentThemes, ...(geocoded.some((p) => !p.primary_theme) ? [null] : [])].map((theme) => (
              <span key={theme ?? 'no-theme'} className="flex items-center gap-2">
                <i className="h-3 w-3 rounded-full" style={{ backgroundColor: themeColor(theme) }} />
                {theme ?? 'No theme recorded'}
              </span>
            ))}
            {spots.some((s) => spotColor(s.pins) === MIXED_COLOR) && (
              <span className="flex items-center gap-2">
                <i className="h-3 w-3 rounded-full" style={{ backgroundColor: MIXED_COLOR }} />
                More than one theme
              </span>
            )}
          </div>
        }
      >
        <div className="card relative h-[600px]">
          <MapContainer
            center={US_CENTER}
            zoom={4}
            scrollWheelZoom={false}
            style={{ height: '100%', width: '100%' }}
          >
            <TileLayer
              attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
              url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            />

            {spots.map(({ key, latitude, longitude, pins: here }) => {
              const approximate = isApproximate(here)
              const color = spotColor(here)
              return (
                <CircleMarker
                  key={key}
                  center={[latitude, longitude]}
                  radius={here.length > 1 ? 12 : here[0].is_primary ? 9 : 7}
                  pathOptions={{
                    fillColor: color,
                    fillOpacity: approximate ? 0.35 : 0.75,
                    color,
                    weight: 2,
                    dashArray: approximate ? '4 4' : undefined,
                  }}
                >
                  <Popup {...DECISION_POPUP_OPTIONS} maxHeight={320}>
                    <div className="min-w-[260px] divide-y divide-gray-200 p-1">
                      {here.length > 1 && (
                        <p className="pb-2 text-sm font-semibold text-gray-700">{here.length.toLocaleString()} decisions at this point</p>
                      )}
                      {here.map((p, i) => (
                        <DecisionDetails key={`${p.event_decision_id}-${p.place_id ?? ''}-${i}`} p={p} />
                      ))}
                    </div>
                  </Popup>
                </CircleMarker>
              )
            })}
          </MapContainer>

          {/* Overlay states — non-blocking, sit above the map chrome */}
          {isLoading && (
            <div className="pointer-events-none absolute inset-0 z-[1000] flex items-center justify-center bg-white/60">
              <span className="text-sm font-medium text-gray-700">Loading decisions…</span>
            </div>
          )}
          {!isLoading && isError && (
            <div className="pointer-events-none absolute inset-x-0 top-2 z-[1000] mx-auto w-fit rounded-md bg-red-50 px-3 py-1.5 text-sm text-red-700 shadow">
              Couldn’t load decisions. Try again.
            </div>
          )}
          {!isLoading && !isError && geocoded.length === 0 && (
            <div className="pointer-events-none absolute inset-x-0 top-2 z-[1000] mx-auto w-fit rounded-md bg-amber-50 px-3 py-1.5 text-sm text-amber-800 shadow">
              No geocoded decisions in view
              {selectedState ? ` for ${selectedState}` : ''}
              {selectedTheme ? ` · ${selectedTheme}` : ''}.
            </div>
          )}
        </div>
      </ChartFrame>

      {/* Summary */}
      <div className="card">
        <h2 className="mb-2 text-lg font-semibold">Summary</h2>
        <p className="text-gray-600">
          Showing <strong>{decisionCount}</strong> geocoded decision
          {decisionCount === 1 ? '' : 's'}
          {selectedState && ` in ${selectedState}`}
          {selectedTheme && ` · ${selectedTheme}`}.
        </p>
      </div>
    </div>
  )
}
