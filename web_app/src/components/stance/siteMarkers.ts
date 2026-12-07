import type { LegendItem } from '../chart/ChartFrame'
import type { Feat } from '../../lib/dotMatrix'

/**
 * Data center sites on a topic's state map (#2212, owner 2026-12-06): where public comment is too thin to colour the map,
 * the sites we hold (US Data Center Registry, Epoch AI; `GET /api/data-centers/sites`) still show where data centers are.
 * Diamonds, so they never read as a town's circle or a school district's square. One dark ink in three fills, so the
 * marks never read as a side's teal or red: operating filled, under construction grey, planned outlined. Cancelled sites and sites with no coordinates are not drawn.
 */
export type SiteStatus = 'operating' | 'under_construction' | 'planned'

export interface MapSite {
  id: string
  name: string
  status: string | null
  latitude: number | null
  longitude: number | null
  operator: string | null
  sourceName: string | null
  license: string | null
  /** Two-letter state the site is in (#2253); null when the inventory doesn't say. */
  stateCode?: string | null
  /** For the street map's popup (#2279); null when the inventory doesn't say. */
  city?: string | null
  address?: string | null
  sourceUrl?: string | null
}

/** The Data explorer's slate green (#2255): the maps share one palette. */
export const SITE_INK = '#354F52'

/** A `/api/data-centers/site-points` item as a map site (#2233). */
export function toMapSite(p: { id: string; name: string; status: string; latitude: number; longitude: number; operator?: string | null; state_code?: string | null; source_name?: string | null; license?: string | null; city?: string | null; address?: string | null; source_url?: string | null }): MapSite {
  return { id: p.id, name: p.name, status: p.status, latitude: p.latitude, longitude: p.longitude, operator: p.operator ?? null, stateCode: p.state_code ?? null, sourceName: p.source_name ?? null, license: p.license ?? null, city: p.city ?? null, address: p.address ?? null, sourceUrl: p.source_url ?? null }
}

export const SITE_STYLE: Record<SiteStatus, { fill: string; stroke: string; shape: 'diamond' | 'diamond-outline'; words: string }> = {
  operating: { fill: SITE_INK, stroke: '#ffffff', shape: 'diamond', words: 'operating' },
  under_construction: { fill: '#52796F', stroke: '#ffffff', shape: 'diamond', words: 'under construction' },
  planned: { fill: '#ffffff', stroke: SITE_INK, shape: 'diamond-outline', words: 'planned' },
}

const ORDER: SiteStatus[] = ['operating', 'under_construction', 'planned']

const isDrawn = (status: string | null): status is SiteStatus => status != null && status in SITE_STYLE

export function drawableSites(sites: readonly MapSite[]): (MapSite & { status: SiteStatus; latitude: number; longitude: number })[] {
  return sites.filter((s): s is MapSite & { status: SiteStatus; latitude: number; longitude: number } => isDrawn(s.status) && s.latitude != null && s.longitude != null)
}

/** One key row per status drawn, with its count. */
export function siteKey(sites: readonly MapSite[]): LegendItem[] {
  return ORDER.flatMap((st) => {
    const n = sites.filter((s) => s.status === st).length
    if (n === 0) return []
    const style = SITE_STYLE[st]
    return [{ key: `site-${st}`, label: `Data center site, ${style.words} (${n})`, color: style.shape === 'diamond-outline' ? style.stroke : style.fill, shape: style.shape }]
  })
}

/** The sources and licences of the sites drawn, for the credit line (CC BY 4.0 asks for attribution). The registry's terms
 *  also ask to credit Compute Atlas for its base data (citations.md). */
export function siteCredit(sites: readonly MapSite[]): string | null {
  const names = [...new Set(sites.map((s) => s.sourceName).filter((n): n is string => !!n))].sort().map((n) => (/suedatacenters/i.test(n) ? `${n}, base data Compute Atlas` : n))
  if (names.length === 0) return null
  const lic = [...new Set(sites.map((s) => s.license).filter((l): l is string => !!l))].sort()
  return `Sites: ${names.join('; ')}.${lic.length ? ` ${lic.join('; ')}.` : ''}`
}

export function siteTitle(s: MapSite): string {
  const words = isDrawn(s.status) ? SITE_STYLE[s.status].words : (s.status ?? 'status unknown')
  return [s.name, s.operator, `${words} data center site`].filter(Boolean).join(' · ')
}

/** Sites close together (#2245): one numbered bubble at their centre, like the Data explorer's place clusters. */
export interface SiteCluster<T extends { site: { status: string | null } } = { site: { status: string | null }; x: number; y: number }> {
  x: number
  y: number
  members: T[]
  counts: Record<SiteStatus, number>
}

/** The cluster bubble's colour: the explorer's slate green, the same for every status (the hover lists them). */
export const CLUSTER_FILL = SITE_INK

/**
 * Greedy clustering in map units: each site joins the first cluster whose centre is within `radius`, else starts one.
 * The centre is the members' mean; clusters whose centres drift within `radius` are then merged. Fast enough for every US
 * site (about 2,100) on each render.
 */
export function clusterSites<T extends { site: { status: string | null }; x: number; y: number }>(points: readonly T[], radius: number): SiteCluster<T>[] {
  const r2 = radius * radius
  const out: (SiteCluster<T> & { sx: number; sy: number })[] = []
  for (const pt of points) {
    const c = out.find((k) => (k.x - pt.x) ** 2 + (k.y - pt.y) ** 2 <= r2)
    const st = isDrawn(pt.site.status) ? pt.site.status : null
    if (c) {
      c.members.push(pt)
      c.sx += pt.x
      c.sy += pt.y
      c.x = c.sx / c.members.length
      c.y = c.sy / c.members.length
      if (st) c.counts[st] += 1
    } else {
      const counts = { operating: 0, under_construction: 0, planned: 0 }
      if (st) counts[st] = 1
      out.push({ x: pt.x, y: pt.y, sx: pt.x, sy: pt.y, members: [pt], counts })
    }
  }
  // Centres drift as sites join, so two clusters can end up within the radius (overlapping bubbles): merge them until none are.
  for (let merged = true; merged; ) {
    merged = false
    for (let i = 0; i < out.length && !merged; i++) {
      for (let j = i + 1; j < out.length; j++) {
        const a = out[i]!
        const b = out[j]!
        if ((a.x - b.x) ** 2 + (a.y - b.y) ** 2 > r2) continue
        a.members.push(...b.members)
        a.sx += b.sx
        a.sy += b.sy
        a.x = a.sx / a.members.length
        a.y = a.sy / a.members.length
        for (const k of ORDER) a.counts[k] += b.counts[k]
        out.splice(j, 1)
        merged = true
        break
      }
    }
  }
  return out.map(({ sx: _sx, sy: _sy, ...c }) => c)
}

export function clusterTitle(c: { counts: Record<SiteStatus, number> }): string {
  const n = ORDER.reduce((a, s) => a + c.counts[s], 0)
  const parts = ORDER.filter((s) => c.counts[s] > 0).map((s) => `${c.counts[s]} ${SITE_STYLE[s].words}`)
  return `${n} data center sites close together: ${parts.join(', ')}`
}

/** Bubble radius in map units, by count (the explorer's 34 / 42 / 50 px steps). */
export function clusterRadius(n: number, unit: number): number {
  return unit * (n < 10 ? 1.7 : n < 100 ? 2.1 : 2.5)
}

/** `folio-dot-ring` keeps the swatch round inside the folio theme, which squares every corner. */
export const CLUSTER_KEY: LegendItem = { key: 'site-cluster', label: 'Number: data center sites close together', color: CLUSTER_FILL, shape: 'dot', className: 'folio-dot-ring' }

/** One state's circle on the national sites map (#2253): the Data explorer's Bubbles view, counted by state. */
export interface StateSiteBubble {
  code: string
  n: number
  counts: Record<SiteStatus, number>
  x: number
  y: number
  r: number
}

/** The state bubble's fill: the Data explorer's bubble teal (#2A9D8F). */
export const STATE_BUBBLE_FILL = '#2a9d8f'

/**
 * One circle per state with at least one drawn site, at `centreOf(code)`, its area scaled by the state's count (so a
 * state with four times the sites has twice the radius). Sites with no state are left out, never guessed. Largest first,
 * so smaller circles draw on top where neighbours overlap. `unit` is the map's grid step.
 */
export function stateSiteBubbles(
  sites: readonly { status: string | null; stateCode?: string | null }[],
  centreOf: (code: string) => [number, number] | null,
  unit: number,
): StateSiteBubble[] {
  const by = new Map<string, Record<SiteStatus, number>>()
  for (const s of sites) {
    if (!s.stateCode || !isDrawn(s.status)) continue
    const c = by.get(s.stateCode) ?? { operating: 0, under_construction: 0, planned: 0 }
    c[s.status] += 1
    by.set(s.stateCode, c)
  }
  const rows = [...by.entries()].map(([code, counts]) => ({ code, counts, n: ORDER.reduce((a, k) => a + counts[k], 0) }))
  const max = Math.max(1, ...rows.map((r) => r.n))
  const out: StateSiteBubble[] = []
  for (const r of rows) {
    const pt = centreOf(r.code)
    if (!pt) continue
    out.push({ ...r, x: pt[0], y: pt[1], r: unit * Math.max(0.75, 3.4 * Math.sqrt(r.n / max)) })
  }
  return out.sort((a, b) => b.n - a.n || a.code.localeCompare(b.code))
}

export function stateBubbleTitle(name: string, b: { n: number; counts: Record<SiteStatus, number> }): string {
  const parts = ORDER.filter((s) => b.counts[s] > 0).map((s) => `${b.counts[s]} ${SITE_STYLE[s].words}`)
  return `${name}: ${b.n} data center ${b.n === 1 ? 'site' : 'sites'} (${parts.join(', ')})`
}

/** A state shape's visual centre: the area-weighted centroid of its largest polygon's outer ring (bbox centre if degenerate). */
export function featCentre(f: Feat): [number, number] {
  let best: { a: number; x: number; y: number } | null = null
  for (const rings of f.polys) {
    const ring = rings[0]
    if (!ring || ring.length < 3) continue
    let a = 0
    let cx = 0
    let cy = 0
    for (let i = 0; i < ring.length; i++) {
      const [x0, y0] = ring[i]!
      const [x1, y1] = ring[(i + 1) % ring.length]!
      const k = x0! * y1! - x1! * y0!
      a += k
      cx += (x0! + x1!) * k
      cy += (y0! + y1!) * k
    }
    if (Math.abs(a) < 1e-9) continue
    if (!best || Math.abs(a) > Math.abs(best.a)) best = { a, x: cx / (3 * a), y: cy / (3 * a) }
  }
  return best ? [best.x, best.y] : [(f.bbox[0] + f.bbox[2]) / 2, (f.bbox[1] + f.bbox[3]) / 2]
}

export const STATE_BUBBLE_KEY: LegendItem = { key: 'site-state-bubble', label: 'Circle and number: data center sites in the state (bigger = more)', color: STATE_BUBBLE_FILL, shape: 'dot', className: 'folio-dot-ring' }
