import api from '../lib/api'
import type { components } from '../lib/api.types'

export type CountyOf = components['schemas']['CountyOfCity']

/** The city's county from the served crosswalk (#1181). `GET /api/jurisdictions/county-of`. */
export async function fetchCountyOf(state: string, city: string): Promise<CountyOf> {
  const { data } = await api.get<CountyOf>('/jurisdictions/county-of', { params: { state, city } })
  return data
}

/** "Tuscaloosa" becomes "Tuscaloosa County"; a name that already says what it is stays as it is. */
export function countyLabel(name: string): string {
  return /\b(county|parish|borough|census area|municipality|municipio)$/i.test(name.trim()) ? name.trim() : `${name.trim()} County`
}

/**
 * The county Search may widen to: only when the lookup found exactly one county and it has a name, so the scope label
 * can always say which county is on. Anything else (none, ambiguous, unavailable, no name) offers nothing.
 */
export function broadenTarget(data: CountyOf | undefined): { fips: string; label: string } | null {
  if (!data || data.matched !== 'one' || !data.county_fips || !data.county_name?.trim()) return null
  return { fips: data.county_fips, label: countyLabel(data.county_name) }
}

interface Props {
  target: { fips: string; label: string } | null
  on: boolean
  onChange: (on: boolean) => void
}

/** "Include all of <County>" for a city scope. Renders nothing when the city's county isn't known. */
export function CountyBroadenView({ target, on, onChange }: Props) {
  if (!target) return null
  return (
    <label className="flex items-start gap-2 text-sm text-gray-700" htmlFor="county-broaden">
      <input
        id="county-broaden"
        type="checkbox"
        className="mt-1"
        checked={on}
        onChange={(e) => onChange(e.target.checked)}
      />
      <span>Include all of {target.label}</span>
    </label>
  )
}
