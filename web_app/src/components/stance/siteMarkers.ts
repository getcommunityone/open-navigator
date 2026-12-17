import type { LegendItem } from '../chart/ChartFrame'
import type { Feat } from '../../lib/dotMatrix'

/**
 * Data center sites on a topic's state map (#2212, owner 2026-12-06): where public comment is too thin to colour the map,
 * the sites we hold (US Data Center Registry, Epoch AI; `GET /api/data-centers/sites`) still show where data centers are.
 * Each status has its own shape and colour (#2845, #2902, #3108): operating blue, under construction orange, planned
 * outlined, so the marks never read as a side's teal or red or as the slate cluster circles. Cancelled sites and sites with no coordinates are not drawn.
 */
export type DataCenterStatus = 'operating' | 'under_construction' | 'planned'
/** #2675: a shelter on the homelessness map has no status; it is drawn as one kind of mark. */
export type SiteStatus = DataCenterStatus | 'shelter' | 'job_center'
/** Per-status counts of a cluster or state bubble; `shelter` is present only on the shelters layer. */
export interface SiteCounts {
  operating: number
  under_construction: number
  planned: number
  shelter?: number
  /** #2709: American Job Centers on the Jobs and workforce map. */
  job_center?: number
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
  /** #3482: the address was looked up from the site's point (shown as "Near ..."), and where from. */
  addressApproximate?: boolean | null
  addressSource?: string | null
  sourceUrl?: string | null
  /** #2675, shelters only: how to reach it, and the credit its source asks for. */
  phone?: string | null
  websiteUrl?: string | null
  attribution?: string | null
  /** #2709, job centers only: who placed the point; `nominatim` needs the OpenStreetMap credit. */
  geocodeSource?: string | null
  /** The site card's details (#2663); each null/absent when the record doesn't say. */
  county?: string | null
  statusAsOf?: string | null
  capacityMwPlanned?: number | null
  capacityMwOperational?: number | null
  sourceCount?: number | null
  coordinatePrecision?: string | null
  hasStructure?: boolean
}

/** Locations ink (#3101, owner 2026-12-11): dark grey, so a group circle, planned outline or camera pin never reads as a side's colour. */
export const SITE_INK = '#374151'

/** A `/api/data-centers/site-points` item as a map site (#2233). */
export function toMapSite(p: { id: string; name: string; status: string; latitude: number; longitude: number; operator?: string | null; state_code?: string | null; source_name?: string | null; license?: string | null; city?: string | null; address?: string | null; address_approximate?: boolean | null; address_source?: string | null; source_url?: string | null; county?: string | null; status_as_of?: string | null; capacity_mw_planned?: number | null; capacity_mw_operational?: number | null; source_count?: number | null; coordinate_precision?: string | null; has_structure?: boolean }): MapSite {
  return { id: p.id, name: p.name, status: p.status, latitude: p.latitude, longitude: p.longitude, operator: p.operator ?? null, stateCode: p.state_code ?? null, sourceName: p.source_name ?? null, license: p.license ?? null, city: p.city ?? null, address: p.address ?? null, addressApproximate: p.address_approximate ?? null, addressSource: p.address_source ?? null, sourceUrl: p.source_url ?? null, county: p.county ?? null, statusAsOf: p.status_as_of ?? null, capacityMwPlanned: p.capacity_mw_planned ?? null, capacityMwOperational: p.capacity_mw_operational ?? null, sourceCount: p.source_count ?? null, coordinatePrecision: p.coordinate_precision ?? null, hasStructure: p.has_structure ?? false }
}

/** A `/api/homeless-resources/shelter-points` item as a map site (#2675). */
export function toShelterSite(p: { id: string; name: string; latitude: number; longitude: number; state_code?: string | null; city?: string | null; address?: string | null; phone?: string | null; website_url?: string | null; source?: string | null; attribution?: string | null; source_url?: string | null }): MapSite {
  return { id: p.id, name: p.name, status: 'shelter', latitude: p.latitude, longitude: p.longitude, operator: null, stateCode: p.state_code ?? null, sourceName: p.source ?? null, license: null, city: p.city ?? null, address: p.address ?? null, sourceUrl: p.source_url ?? null, phone: p.phone ?? null, websiteUrl: p.website_url ?? null, attribution: p.attribution ?? null }
}

/** An `/api/job-resources/points` item as a map site (#2709). Name, address, phone and website are the center's own; the credit is the Department of Labor's. */
export function toJobSite(p: { resource_id: string; name: string; resource_type?: string | null; latitude: number; longitude: number; state_code?: string | null; city?: string | null; address?: string | null; phone?: string | null; website_url?: string | null; geocode_source?: string | null }): MapSite {
  return { id: p.resource_id, name: p.name, status: 'job_center', latitude: p.latitude, longitude: p.longitude, operator: p.resource_type === 'american_job_center_comprehensive' ? 'Comprehensive American Job Center' : p.resource_type === 'american_job_center_affiliate' ? 'Affiliate American Job Center' : null, stateCode: p.state_code ?? null, sourceName: JOB_SOURCE_NAME, license: null, city: p.city ?? null, address: p.address ?? null, sourceUrl: JOB_SOURCE_URL, phone: p.phone ?? null, websiteUrl: p.website_url ?? null, attribution: null, geocodeSource: p.geocode_source ?? null }
}

export const JOB_SOURCE_NAME = 'U.S. Department of Labor, CareerOneStop'
export const JOB_SOURCE_URL = 'https://www.careeronestop.org/Developers/Data/comprehensive-and-affiliate-american-job-centers.aspx'
/** OpenStreetMap's data is ODbL: a center placed by its geocoder needs this credit, with a link to its copyright page. */
export const OSM_GEOCODING_CREDIT = 'Geocoding © OpenStreetMap contributors'
export const OSM_COPYRIGHT_URL = 'https://www.openstreetmap.org/copyright'

/** One job center colour, apart from the data center slate green, the shelter amber and the state bubbles' teal. */
export const JOB_INK = '#1D4ED8'

/** One shelter colour, apart from the data center slate green and the state bubbles' teal. */
export const SHELTER_INK = '#B45309'

/**
 * #2902: each data center mark has its own colour as well as its own shape (#2845), so pins are told apart at a glance.
 * #3108 (owner, 2026-12-10): operating is blue and under construction is orange, like a roadwork sign. An operating site
 * with a matched building is bright blue, the same ink as its building outline on the street map; an operating site
 * without one is navy. Neither is the slate of the numbered cluster circles (`CLUSTER_FILL`), so a pin never reads as a
 * bubble. Never teal or red, which mean for and against (map colour rule).
 */
export const BUILDING_INK = '#2563EB'
export const OPERATING_INK = '#1E3A8A'
export const CONSTRUCTION_INK = '#EA580C'

export const SITE_STYLE: Record<SiteStatus, { fill: string; stroke: string; shape: 'diamond' | 'diamond-outline'; words: string }> = {
  operating: { fill: OPERATING_INK, stroke: '#ffffff', shape: 'diamond', words: 'operating' },
  under_construction: { fill: CONSTRUCTION_INK, stroke: '#ffffff', shape: 'diamond', words: 'under construction' },
  planned: { fill: '#ffffff', stroke: SITE_INK, shape: 'diamond-outline', words: 'planned' },
  shelter: { fill: SHELTER_INK, stroke: '#ffffff', shape: 'diamond', words: 'shelter' },
  job_center: { fill: JOB_INK, stroke: '#ffffff', shape: 'diamond', words: 'job center' },
}

const ORDER: DataCenterStatus[] = ['operating', 'under_construction', 'planned']

/**
 * #2845: the mark each site is drawn with, so shape (not only colour) says what it is. An operating site whose building
 * we matched (USA Structures, `hasStructure`) is a square, a building; an operating site without one is a diamond; a
 * site under construction is a triangle, like a roadwork sign; a planned site is an outline diamond. Only operating sites
 * get the square, because the building on a planned or under-construction site's spot isn't the data center yet.
 */
export type SiteMark = 'building' | 'operating' | 'construction' | 'planned' | 'shelter' | 'job_center'
export type MarkShape = 'square' | 'diamond' | 'triangle' | 'diamond-outline'

export const MARK_STYLE: Record<SiteMark, { fill: string; stroke: string; shape: MarkShape; words: string }> = {
  building: { fill: BUILDING_INK, stroke: '#ffffff', shape: 'square', words: 'operating, building mapped' },
  operating: { fill: OPERATING_INK, stroke: '#ffffff', shape: 'diamond', words: 'operating' },
  construction: { fill: CONSTRUCTION_INK, stroke: '#ffffff', shape: 'triangle', words: 'under construction' },
  planned: { fill: '#ffffff', stroke: SITE_INK, shape: 'diamond-outline', words: 'planned' },
  shelter: { fill: SHELTER_INK, stroke: '#ffffff', shape: 'diamond', words: 'shelter' },
  job_center: { fill: JOB_INK, stroke: '#ffffff', shape: 'diamond', words: 'job center' },
}

export function siteMark(s: Pick<MapSite, 'status' | 'hasStructure'>): SiteMark {
  switch (s.status) {
    case 'operating':
      return s.hasStructure ? 'building' : 'operating'
    case 'under_construction':
      return 'construction'
    case 'planned':
      return 'planned'
    case 'shelter':
      return 'shelter'
    case 'job_center':
      return 'job_center'
    default:
      return 'operating'
  }
}

/** The SVG path of a mark centred on (x, y), `h` from the centre to a corner (the diamond's half-diagonal). */
export function markPath(shape: MarkShape, x: number, y: number, h: number): string {
  if (shape === 'square') {
    const a = h * 0.78
    return `M${x - a} ${y - a}H${x + a}V${y + a}H${x - a}Z`
  }
  if (shape === 'triangle') {
    const r = h * 1.1
    return `M${x} ${y - r}L${x + r * 0.95} ${y + r * 0.7}H${x - r * 0.95}Z`
  }
  return `M${x} ${y - h}L${x + h} ${y}L${x} ${y + h}L${x - h} ${y}Z`
}

const MARK_ORDER: SiteMark[] = ['building', 'operating', 'construction', 'planned']

const isDrawn = (status: string | null): status is SiteStatus => status != null && status in SITE_STYLE

export function drawableSites(sites: readonly MapSite[]): (MapSite & { status: SiteStatus; latitude: number; longitude: number })[] {
  return sites.filter((s): s is MapSite & { status: SiteStatus; latitude: number; longitude: number } => isDrawn(s.status) && s.latitude != null && s.longitude != null)
}

/** One key row per status drawn, with its count. */
export function siteKey(sites: readonly MapSite[]): LegendItem[] {
  const jobs = sites.filter((s) => s.status === 'job_center').length
  if (jobs > 0) return [{ key: 'site-job-center', label: `American Job Center (${jobs.toLocaleString('en-US')})`, color: JOB_INK, shape: 'diamond' }]
  const shelters = sites.filter((s) => s.status === 'shelter').length
  if (shelters > 0) return [{ key: 'site-shelter', label: `Shelter (${shelters.toLocaleString('en-US')})`, color: SHELTER_INK, shape: 'diamond' }]
  // #2845: one row per mark drawn, in the marks' own shapes; a mark with no sites gets no row.
  return MARK_ORDER.flatMap((mk) => {
    const n = sites.filter((s) => isDrawn(s.status) && siteMark(s) === mk).length
    if (n === 0) return []
    const style = MARK_STYLE[mk]
    return [{ key: `site-${mk}`, label: `Data center site, ${style.words} (${n})`, color: style.shape === 'diamond-outline' ? style.stroke : style.fill, shape: style.shape }]
  })
}

/** The sources and licences of the sites drawn, for the credit line (CC BY 4.0 asks for attribution). The registry's terms
 *  also ask to credit Compute Atlas for its base data (citations.md). */
export function siteCredit(sites: readonly MapSite[]): string | null {
  // #2709: job centers credit the Department of Labor; OpenStreetMap's credit is added where the page links it (OSM_GEOCODING_CREDIT).
  if (sites.some((s) => s.status === 'job_center')) return `Job centers: ${JOB_SOURCE_NAME}.`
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
  if (s.status === 'job_center') return [s.name, s.city, 'job center'].filter(Boolean).join(' · ')
  if (s.status === 'shelter') return [s.name, s.city, 'shelter'].filter(Boolean).join(' · ')
  const words = isDrawn(s.status) ? MARK_STYLE[siteMark(s)].words : (s.status ?? 'status unknown')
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
        if (b.counts.job_center) a.counts.job_center = (a.counts.job_center ?? 0) + b.counts.job_center
        out.splice(j, 1)
        merged = true
        break
      }
    }
  }
  return out.map(({ sx: _sx, sy: _sy, ...c }) => c)
}

export function clusterTitle(c: { counts: SiteCounts }): string {
  if (c.counts.job_center) return `${c.counts.job_center.toLocaleString('en-US')} job centers close together`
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
  /** #3978: the hover words of a layer that isn't data center sites, shelters or job centers. */
  title?: string
  counts: SiteCounts
  x: number
  y: number
  r: number
}

/**
 * The state bubble's fill (#2801, owner): the same slate as a drilled map's cluster circle, so a count of sites looks the same
 * at every level. Never teal, which the map colour rule keeps for "for".
 */
export const STATE_BUBBLE_FILL = CLUSTER_FILL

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
  const rows = [...by.entries()].map(([code, counts]) => ({ code, counts, n: ORDER.reduce((a, k) => a + counts[k], 0) + (counts.shelter ?? 0) + (counts.job_center ?? 0) }))
  const max = Math.max(1, ...rows.map((r) => r.n))
  const out: StateSiteBubble[] = []
  for (const r of rows) {
    const pt = centreOf(r.code)
    if (!pt) continue
    out.push({ ...r, x: pt[0], y: pt[1], r: unit * Math.max(0.75, 3.4 * Math.sqrt(r.n / max)) })
  }
  return out.sort((a, b) => b.n - a.n || a.code.localeCompare(b.code))
}

export function stateBubbleTitle(name: string, b: { n: number; title?: string; counts: SiteCounts }): string {
  if (b.title) return b.title
  if (b.counts.job_center) return `${name}: ${b.n.toLocaleString('en-US')} ${b.n === 1 ? 'job center' : 'job centers'}`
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
export const JOB_STATE_BUBBLE_KEY: LegendItem = { key: 'site-state-bubble', label: 'Circle and number: American Job Centers in the state (bigger = more)', color: STATE_BUBBLE_FILL, shape: 'dot', className: 'folio-dot-ring' }
export const JOB_CLUSTER_KEY: LegendItem = { key: 'site-cluster', label: 'Number: job centers close together', color: CLUSTER_FILL, shape: 'dot', className: 'folio-dot-ring' }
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

/**
 * #2792: the key of the data center locations layer: one row per mark drawn, plus the numbered circle when at least two
 * sites sit close enough (within `radius`, map units) to be grouped. No circle drawn, no row.
 */
export function siteLayerKey(
  points: readonly { site: MapSite; x: number; y: number }[],
  radius: number,
  clusterKey: LegendItem = CLUSTER_KEY,
): LegendItem[] {
  const rows = siteKey(points.map((p) => p.site))
  const grouped = clusterSites(points, radius).some((c) => c.members.length > 1)
  return grouped ? [...rows, clusterKey] : rows
}

/**
 * #4044: the key entry for grouped pins names the layer's own places: job centers on the Job centers layer, shelters on
 * the Shelters layer, data center sites otherwise. `siteLayerKey` adds only this one, so a map never names data centers
 * it doesn't draw.
 */
export function layerClusterKey(layer: { jobLayer?: boolean; shelterLayer?: boolean }): LegendItem {
  return layer.jobLayer ? JOB_CLUSTER_KEY : layer.shelterLayer ? SHELTER_CLUSTER_KEY : CLUSTER_KEY
}

/**
 * #2792: one plain sentence for sites the card counts but the map cannot draw (no coordinates). `cardCount` is the card's
 * count (`GET /api/data-centers/sites`), `drawnCount` the sites drawn (`/site-points`). A missing count, or a map that draws
 * as many as the card counts, says nothing: never a guessed number.
 */
export function noMapLocationLine(place: string, cardCount: number | null | undefined, drawnCount: number | null | undefined): string | null {
  if (cardCount == null || drawnCount == null || !Number.isFinite(cardCount) || !Number.isFinite(drawnCount)) return null
  const missing = cardCount - drawnCount
  if (missing <= 0 || cardCount <= 0) return null
  const n = (v: number) => v.toLocaleString('en-US')
  return `${n(missing)} of ${place}'s ${n(cardCount)} sites ${missing === 1 ? "isn't" : "aren't"} shown on the map.`
}

/**
 * #2792: state circles on the national map that overlap (the Northeast's small states) are moved apart, each by the least
 * that clears its neighbours by `gap`, so every number reads. Radii and counts are untouched; a circle moves only when it
 * touches another.
 */
export function spreadBubbles<T extends { x: number; y: number; r: number }>(bubbles: readonly T[], gap: number, rounds = 80): T[] {
  const out = bubbles.map((b) => ({ ...b }))
  for (let round = 0; round < rounds; round++) {
    let moved = false
    for (let i = 0; i < out.length; i++) {
      for (let j = i + 1; j < out.length; j++) {
        const a = out[i]!
        const b = out[j]!
        let dx = b.x - a.x
        let dy = b.y - a.y
        let d = Math.hypot(dx, dy)
        const need = a.r + b.r + gap
        if (d >= need - 1e-6) continue
        if (d < 1e-9) {
          dx = 1
          dy = 0
          d = 1
        }
        const push = (need - d) / 2
        a.x -= (dx / d) * push
        a.y -= (dy / d) * push
        b.x += (dx / d) * push
        b.y += (dy / d) * push
        moved = true
      }
    }
    if (!moved) break
  }
  return out
}
