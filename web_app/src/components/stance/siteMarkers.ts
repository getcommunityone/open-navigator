import type { LegendItem } from '../chart/ChartFrame'
import type { Feat } from '../../lib/dotMatrix'

/**
 * Data center sites on a topic's state map (#2212, owner 2026-12-06): where public comment is too thin to colour the map,
 * the sites we hold (US Data Center Registry, Epoch AI; `GET /api/data-centers/sites`) still show where data centers are.
 * Diamonds, so they never read as a town's circle or a school district's square. One dark ink in three fills, so the
 * marks never read as a side's teal or red: operating filled, under construction grey, planned outlined. Cancelled sites and sites with no coordinates are not drawn.
 */
export type DataCenterStatus = 'operating' | 'under_construction' | 'planned'
/** #2675: a shelter on the homelessness map has no status; it is drawn as one kind of mark. */
export type SiteStatus = DataCenterStatus | 'shelter'
/** Per-status counts of a cluster or state bubble; `shelter` is present only on the shelters layer. */
export interface SiteCounts {
  operating: number
  under_construction: number
  planned: number
  shelter?: number
}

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
  /** #2675, shelters only: how to reach it, and the credit its source asks for. */
  phone?: string | null
  websiteUrl?: string | null
  attribution?: string | null
  /** The site card's details (#2663); each null/absent when the record doesn't say. */
  county?: string | null
  statusAsOf?: string | null
  capacityMwPlanned?: number | null
  capacityMwOperational?: number | null
  sourceCount?: number | null
  coordinatePrecision?: string | null
  hasStructure?: boolean
}

/** The Data explorer's slate green (#2255): the maps share one palette. */
export const SITE_INK = '#354F52'

/** A `/api/data-centers/site-points` item as a map site (#2233). */
export function toMapSite(p: { id: string; name: string; status: string; latitude: number; longitude: number; operator?: string | null; state_code?: string | null; source_name?: string | null; license?: string | null; city?: string | null; address?: string | null; source_url?: string | null; county?: string | null; status_as_of?: string | null; capacity_mw_planned?: number | null; capacity_mw_operational?: number | null; source_count?: number | null; coordinate_precision?: string | null; has_structure?: boolean }): MapSite {
  return { id: p.id, name: p.name, status: p.status, latitude: p.latitude, longitude: p.longitude, operator: p.operator ?? null, stateCode: p.state_code ?? null, sourceName: p.source_name ?? null, license: p.license ?? null, city: p.city ?? null, address: p.address ?? null, sourceUrl: p.source_url ?? null, county: p.county ?? null, statusAsOf: p.status_as_of ?? null, capacityMwPlanned: p.capacity_mw_planned ?? null, capacityMwOperational: p.capacity_mw_operational ?? null, sourceCount: p.source_count ?? null, coordinatePrecision: p.coordinate_precision ?? null, hasStructure: p.has_structure ?? false }
}

/** A `/api/homeless-resources/shelter-points` item as a map site (#2675). */
export function toShelterSite(p: { id: string; name: string; latitude: number; longitude: number; state_code?: string | null; city?: string | null; address?: string | null; phone?: string | null; website_url?: string | null; source?: string | null; attribution?: string | null; source_url?: string | null }): MapSite {
  return { id: p.id, name: p.name, status: 'shelter', latitude: p.latitude, longitude: p.longitude, operator: null, stateCode: p.state_code ?? null, sourceName: p.source ?? null, license: null, city: p.city ?? null, address: p.address ?? null, sourceUrl: p.source_url ?? null, phone: p.phone ?? null, websiteUrl: p.website_url ?? null, attribution: p.attribution ?? null }
}

/** One shelter colour, apart from the data center slate green and the state bubbles' teal. */
export const SHELTER_INK = '#B45309'

export const SITE_STYLE: Record<SiteStatus, { fill: string; stroke: string; shape: 'diamond' | 'diamond-outline'; words: string }> = {
  operating: { fill: SITE_INK, stroke: '#ffffff', shape: 'diamond', words: 'operating' },
  under_construction: { fill: '#52796F', stroke: '#ffffff', shape: 'diamond', words: 'under construction' },
  planned: { fill: '#ffffff', stroke: SITE_INK, shape: 'diamond-outline', words: 'planned' },
  shelter: { fill: SHELTER_INK, stroke: '#ffffff', shape: 'diamond', words: 'shelter' },
}

const ORDER: DataCenterStatus[] = ['operating', 'under_construction', 'planned']

const isDrawn = (status: string | null): status is SiteStatus => status != null && status in SITE_STYLE

export function drawableSites(sites: readonly MapSite[]): (MapSite & { status: SiteStatus; latitude: number; longitude: number })[] {
  return sites.filter((s): s is MapSite & { status: SiteStatus; latitude: number; longitude: number } => isDrawn(s.status) && s.latitude != null && s.longitude != null)
}

/** One key row per status drawn, with its count. */
export function siteKey(sites: readonly MapSite[]): LegendItem[] {
  const shelters = sites.filter((s) => s.status === 'shelter').length
  if (shelters > 0) return [{ key: 'site-shelter', label: `Shelter (${shelters.toLocaleString('en-US')})`, color: SHELTER_INK, shape: 'diamond' }]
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
  // #2675: a shelter's source asks for its own credit line.
  if (sites.some((s) => s.status === 'shelter')) {
    const credits = [...new Set(sites.map((s) => s.attribution).filter((a): a is string => !!a))].sort()
    return credits.length ? `Shelters: ${credits.join('; ')}.` : null
  }
  const names = [...new Set(sites.map((s) => s.sourceName).filter((n): n is string => !!n))].sort().map((n) => (/suedatacenters/i.test(n) ? `${n}, base data Compute Atlas` : n))
  if (names.length === 0) return null
  const lic = [...new Set(sites.map((s) => s.license).filter((l): l is string => !!l))].sort()
  return `Sites: ${names.join('; ')}.${lic.length ? ` ${lic.join('; ')}.` : ''}`
}

export function siteTitle(s: MapSite): string {
  if (s.status === 'shelter') return [s.name, s.city, 'shelter'].filter(Boolean).join(' · ')
  const words = isDrawn(s.status) ? SITE_STYLE[s.status].words : (s.status ?? 'status unknown')
  return [s.name, s.operator, `${words} data center site`].filter(Boolean).join(' · ')
}

/** Sites close together (#2245): one numbered bubble at their centre, like the Data explorer's place clusters. */
export interface SiteCluster<T extends { site: { status: string | null } } = { site: { status: string | null }; x: number; y: number }> {
  x: number
  y: number
  members: T[]
  counts: SiteCounts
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
      if (st) c.counts[st] = (c.counts[st] ?? 0) + 1
    } else {
      const counts: SiteCounts = { operating: 0, under_construction: 0, planned: 0 }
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
        if (b.counts.shelter) a.counts.shelter = (a.counts.shelter ?? 0) + b.counts.shelter
        out.splice(j, 1)
        merged = true
        break
      }
    }
  }
  return out.map(({ sx: _sx, sy: _sy, ...c }) => c)
}

export function clusterTitle(c: { counts: SiteCounts }): string {
  if (c.counts.shelter) return `${c.counts.shelter.toLocaleString('en-US')} shelters close together`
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
  counts: SiteCounts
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
  const by = new Map<string, SiteCounts>()
  for (const s of sites) {
    if (!s.stateCode || !isDrawn(s.status)) continue
    const c: SiteCounts = by.get(s.stateCode) ?? { operating: 0, under_construction: 0, planned: 0 }
    c[s.status] = (c[s.status] ?? 0) + 1
    by.set(s.stateCode, c)
  }
  const rows = [...by.entries()].map(([code, counts]) => ({ code, counts, n: ORDER.reduce((a, k) => a + counts[k], 0) + (counts.shelter ?? 0) }))
  const max = Math.max(1, ...rows.map((r) => r.n))
  const out: StateSiteBubble[] = []
  for (const r of rows) {
    const pt = centreOf(r.code)
    if (!pt) continue
    out.push({ ...r, x: pt[0], y: pt[1], r: unit * Math.max(0.75, 3.4 * Math.sqrt(r.n / max)) })
  }
  return out.sort((a, b) => b.n - a.n || a.code.localeCompare(b.code))
}

export function stateBubbleTitle(name: string, b: { n: number; counts: SiteCounts }): string {
  if (b.counts.shelter) return `${name}: ${b.n.toLocaleString('en-US')} ${b.n === 1 ? 'shelter' : 'shelters'}`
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

export const SHELTER_STATE_BUBBLE_KEY: LegendItem = { key: 'site-state-bubble', label: 'Circle and number: shelters in the state (bigger = more)', color: STATE_BUBBLE_FILL, shape: 'dot', className: 'folio-dot-ring' }
export const SHELTER_CLUSTER_KEY: LegendItem = { key: 'site-cluster', label: 'Number: shelters close together', color: CLUSTER_FILL, shape: 'dot', className: 'folio-dot-ring' }
export const STATE_BUBBLE_KEY: LegendItem = { key: 'site-state-bubble', label: 'Circle and number: data center sites in the state (bigger = more)', color: STATE_BUBBLE_FILL, shape: 'dot', className: 'folio-dot-ring' }

/** A box in map units: minX, minY, maxX, maxY. */
export type SiteBox = readonly [number, number, number, number]

/** The box around some points in map units, or null for none. */
export function pointsBox(points: readonly { x: number; y: number }[]): SiteBox | null {
  if (points.length === 0) return null
  let x0 = Infinity
  let y0 = Infinity
  let x1 = -Infinity
  let y1 = -Infinity
  for (const p of points) {
    x0 = Math.min(x0, p.x)
    y0 = Math.min(y0, p.y)
    x1 = Math.max(x1, p.x)
    y1 = Math.max(y1, p.y)
  }
  return [x0, y0, x1, y1]
}

/**
 * The view a cluster click zooms to (#2641): the members' box padded by `pad` (15%) each side, at least `minSpan` wide
 * (so two sites a block apart never zoom absurdly far), grown to the full view's aspect ratio so the map frame still fits,
 * and kept centred on the members.
 */
export function zoomToBox(box: SiteBox, aspect: number, opts: { pad?: number; minSpan: number }): SiteBox {
  const pad = opts.pad ?? 0.15
  const cx = (box[0] + box[2]) / 2
  const cy = (box[1] + box[3]) / 2
  let w = (box[2] - box[0]) * (1 + pad * 2)
  let h = (box[3] - box[1]) * (1 + pad * 2)
  w = Math.max(w, opts.minSpan)
  h = Math.max(h, opts.minSpan / aspect)
  // Grow the short side to the frame's aspect (width / height).
  if (w / h < aspect) w = h * aspect
  else h = w / aspect
  return [cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2]
}

/** How many times closer a view is than the full one, by width (1 = the full view). */
export function zoomFactor(fullWidth: number, view: SiteBox): number {
  const w = view[2] - view[0]
  return w > 0 ? Math.max(1, fullWidth / w) : 1
}

/**
 * Map units per screen pixel at a zoom: the mark size and the cluster radius (`unit * near`) both shrink by the zoom, so
 * a cluster stays the same size on screen while its sites move apart in the map and split into smaller clusters.
 */
export function scaledUnit(unit: number, zoom: number): number {
  return unit / Math.max(1, zoom)
}

/** A zoom is worth taking only when it brings the view clearly closer (else the sites sit on top of each other: open the list). */
export function zoomHelps(current: SiteBox, target: SiteBox): boolean {
  return target[2] - target[0] < (current[2] - current[0]) * 0.9
}

/**
 * Whether zooming from `current` to `target` would pull a cluster's sites apart. Sites are grouped when they are closer than
 * `clusterDist` (map units at the current zoom); that distance shrinks with the zoom. Sites at one spot (a town's centre,
 * several buildings on one campus) never split, so their click opens the list instead of zooming into empty map.
 */
export function zoomSplits(points: SiteBox, current: SiteBox, target: SiteBox, clusterDist: number): boolean {
  const spread = Math.max(points[2] - points[0], points[3] - points[1])
  const cw = current[2] - current[0]
  const after = cw > 0 ? (clusterDist * (target[2] - target[0])) / cw : clusterDist
  return spread > after
}
