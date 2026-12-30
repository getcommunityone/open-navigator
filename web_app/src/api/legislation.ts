/**
 * API client for /api/legislation — browse and filter legislative items
 * (bills, resolutions, ordinances, ballot measures).
 *
 * Distinct from the keyword-search bills leg of /api/search.  This endpoint
 * returns every item in the warehouse, paginated, filtered by type / subtype /
 * status / state / city.
 *
 * Issue #2894.
 */

import api from '../lib/api'

/** A single legislative item as returned by GET /api/legislation. */
export interface LegislationItem {
  legislative_item_id: string
  item_type: string
  item_subtype: string
  level: string
  identifier: string
  title: string
  status: string | null
  introduced_date: string | null
  final_action_date: string | null
  jurisdiction_name: string
  state_code: string
  state: string
  source_url: string | null
  /** Internal path like /bill/<id>; null when we hold no page for it. */
  url: string | null
}

export interface LegislationSubtype {
  item_subtype: string
  label: string
  count: number
}

export interface LegislationTypeEntry {
  item_type: string
  label: string
  count: number
  subtypes: LegislationSubtype[]
}

/** Response from GET /api/legislation/facets */
export interface LegislationFacets {
  types: LegislationTypeEntry[]
}

/** Response from GET /api/legislation */
export interface LegislationResponse {
  items: LegislationItem[]
  total: number
}

export interface FetchLegislationParams {
  type?: string
  subtype?: string
  status?: string
  state?: string
  city?: string
  jurisdiction_id?: string
  limit?: number
  page?: number
}

export async function fetchLegislation(params: FetchLegislationParams): Promise<LegislationResponse> {
  const p: Record<string, unknown> = {}
  if (params.type) p.type = params.type
  if (params.subtype) p.subtype = params.subtype
  if (params.status) p.status = params.status
  if (params.state) p.state = params.state
  if (params.city) p.city = params.city
  if (params.jurisdiction_id) p.jurisdiction_id = params.jurisdiction_id
  p.limit = params.limit ?? 20
  if (params.page && params.page > 1) p.page = params.page
  const res = await api.get<LegislationResponse>('/legislation', { params: p })
  return res.data
}

export async function fetchLegislationFacets(params: { state?: string; city?: string }): Promise<LegislationFacets> {
  const p: Record<string, unknown> = {}
  if (params.state) p.state = params.state
  if (params.city) p.city = params.city
  const res = await api.get<LegislationFacets>('/legislation/facets', { params: p })
  return res.data
}

/** Human-readable scope label: "Joint resolutions in Alabama" */
export function legislationScopeLabel(opts: {
  typeFacet: LegislationTypeEntry | undefined
  subtypeFacet: LegislationSubtype | undefined
  state: string
  city: string
}): string {
  const { typeFacet, subtypeFacet, state, city } = opts
  const typeLabel = subtypeFacet ? subtypeFacet.label : typeFacet ? typeFacet.label : 'Legislation'
  const place = city && state ? `${city}, ${state}` : state || null
  return place ? `${typeLabel} in ${place}` : typeLabel
}
