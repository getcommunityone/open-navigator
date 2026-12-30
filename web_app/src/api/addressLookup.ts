import { tracedFetch } from '../lib/api'
import type { components } from '../lib/api.types'

export type AddressMatch = components['schemas']['AddressMatch']

/**
 * Where a street address is, for the pin on Maps (#5639, owner 2026-12-29). The address goes in the request's body, never in
 * an address of ours. It is asked for once, on Enter, and nothing keeps the answer but the page's own memory: no React Query,
 * no storage, no analytics.
 */
export async function lookUpAddress(address: string): Promise<AddressMatch> {
  const r = await tracedFetch('/api/geocode/address', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ address }),
    cache: 'no-store',
  })
  if (!r.ok) throw new Error('address lookup')
  return r.json()
}
