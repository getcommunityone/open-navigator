import { tracedFetch } from '../lib/api'
import { authHeaders } from '../lib/authHeader'
import type { QualityPayload } from '../pages/jurisdiction-quality/EntityQualityDashboard'

export const QUALITY_SNAPSHOT_URL = '/api/jurisdiction-mapping/quality-snapshot'

/** The saved website quality snapshot, or null when this server holds none. Admins only (#4146). */
export async function fetchQualitySnapshot(signal?: AbortSignal): Promise<QualityPayload | null> {
  const res = await tracedFetch(QUALITY_SNAPSHOT_URL, {
    credentials: 'include',
    cache: 'no-store',
    headers: authHeaders(),
    signal,
  })
  if (res.status === 404) return null
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return (await res.json()) as QualityPayload
}
