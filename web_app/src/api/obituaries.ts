/**
 * The obituary directory's client side (#3244): reads the free public API `GET /api/v1/public/obituaries`
 * (`api/routes/public_obituaries.py`, #3242). Types are written by hand to mirror `PublicObituary`; the route is the
 * authority. Nothing here invents a notice: an empty answer stays empty.
 */
import api from '../lib/api'

export interface ObituarySource {
  type: 'partner' | 'family'
  name?: string
  website_url?: string | null
}

export interface ServiceDetails {
  date?: string
  time?: string
  location_name?: string
  address?: string
  livestream_url?: string
}

export interface PublicObituary {
  id: string
  slug: string
  url: string
  full_name: string
  birth_date: string | null
  death_date: string
  age: number | null
  city: string | null
  region: string | null
  state_code: string | null
  state: string | null
  obituary_text: string
  photo_url: string | null
  service_details: ServiceDetails | null
  source: ObituarySource
  license_type: string
  license_url: string
  attribution: string
  published_at: string
  updated_at: string
  match_snippet: string | null
}

export interface PublicObituaryList {
  items: PublicObituary[]
  page: number
  limit: number
  total: number
}

export interface ObituaryQuery {
  q?: string
  city?: string
  state?: string
  page?: number
  limit?: number
}

export const PUBLIC_PATH = '/v1/public/obituaries'
export const PAGE_SIZE = 20

/** Short licence label for the badge. An unknown licence is shown as the API names it. */
export function licenseLabel(type: string): string {
  if (type === 'CC-BY-4.0') return 'CC BY 4.0'
  if (type === 'CC0') return 'CC0 1.0'
  return type
}

export async function fetchObituaries(query: ObituaryQuery, signal?: AbortSignal): Promise<PublicObituaryList> {
  const res = await api.get<PublicObituaryList>(PUBLIC_PATH, {
    signal,
    params: {
      q: query.q?.trim() || undefined,
      city: query.city?.trim() || undefined,
      state_code: query.state?.trim().toUpperCase() || undefined,
      page: query.page && query.page > 1 ? query.page : undefined,
      limit: query.limit ?? PAGE_SIZE,
    },
  })
  return res.data
}

export async function fetchObituary(slug: string, signal?: AbortSignal): Promise<PublicObituary> {
  const res = await api.get<PublicObituary>(`${PUBLIC_PATH}/${encodeURIComponent(slug)}`, { signal })
  return res.data
}

/** "Jane Doe (1940 to 2026), Tuscaloosa, AL" style one-liner of the place. */
export function placeLine(o: Pick<PublicObituary, 'city' | 'state_code'>): string {
  return [o.city, o.state_code].filter(Boolean).join(', ')
}

/** The plain-text copy: the notice, then the attribution line the licence asks for, then the source link. */
export function plainTextCopy(o: PublicObituary): string {
  return `${o.full_name}\n\n${o.obituary_text.trim()}\n\n${o.attribution}\n${o.url}\nLicence: ${licenseLabel(o.license_type)} ${o.license_url}`
}

const escapeHtml = (s: string) =>
  s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')

/** A small HTML snippet reusers can paste: the text in paragraphs, then a linked attribution line. */
export function htmlEmbed(o: PublicObituary): string {
  const paragraphs = o.obituary_text
    .trim()
    .split(/\n{2,}/)
    .map((p) => `  <p>${escapeHtml(p).replace(/\n/g, '<br>')}</p>`)
    .join('\n')
  return (
    `<article class="obituary">\n  <h2>${escapeHtml(o.full_name)}</h2>\n${paragraphs}\n` +
    `  <p><small>${escapeHtml(o.attribution)}. ` +
    `<a href="${escapeHtml(o.url)}">Read it on CommunityOne</a> · ` +
    `<a href="${escapeHtml(o.license_url)}">${escapeHtml(licenseLabel(o.license_type))}</a></small></p>\n</article>`
  )
}

/** The JSON API link for one notice, as an absolute URL under the given origin. */
export function jsonLink(o: Pick<PublicObituary, 'slug'>, origin: string): string {
  return `${origin}/api${PUBLIC_PATH}/${encodeURIComponent(o.slug)}`
}
