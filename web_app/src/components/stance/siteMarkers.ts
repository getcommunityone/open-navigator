import type { LegendItem } from '../chart/ChartFrame'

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
}

/** The Data explorer's slate green (#2255): the maps share one palette. */
export const SITE_INK = '#354F52'

/** A `/api/data-centers/site-points` item as a map site (#2233). */
export function toMapSite(p: { id: string; name: string; status: string; latitude: number; longitude: number; operator?: string | null; source_name?: string | null; license?: string | null }): MapSite {
  return { id: p.id, name: p.name, status: p.status, latitude: p.latitude, longitude: p.longitude, operator: p.operator ?? null, sourceName: p.source_name ?? null, license: p.license ?? null }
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
