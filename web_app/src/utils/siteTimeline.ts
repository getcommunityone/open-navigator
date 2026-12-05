// The Data Center Story's "Over time" screen (#1348, #1428): pure helpers over GET /api/data-centers/sites-timeline.
// Every site is drawn. A site appears in the year of its start date (appear_basis announced / epoch_first_report); a site
// with no start date appears in the year a source first listed it (listed_by: an upper bound, it may be older) and is drawn
// as "start date not on record"; a site with no date at all (none) appears only at today. Never a guessed year.
// `phaseInYear` mirrors the API's PHASE_SQL (api/routes/data_center_sites_timeline.py), so a year's dots and its totals agree:
//   an Epoch AI site with a dated timeline: planned before its first dated row, under construction from it, operating
//   from its first row with a building operational (a year after this one is Epoch's projection);
//   any other site: its status today (the registry publishes no history).
import type { SitesTimelineResponse, TimelineSite, TimelineYear } from '../api/sitesTimeline'
import { pickDisplay, type DisplayKind } from './displayFit'

export type Phase = 'planned' | 'under_construction' | 'operating' | 'cancelled' | 'no_longer_listed' | 'status_not_published'

/** The phases in drawing order (the strip stacks them bottom-up in this order). */
export const PHASES: Phase[] = ['operating', 'under_construction', 'planned', 'cancelled', 'no_longer_listed', 'status_not_published']

export const PHASE_LABEL: Record<Phase, string> = {
  operating: 'Operating',
  under_construction: 'Under construction',
  planned: 'Planned',
  cancelled: 'Cancelled',
  no_longer_listed: 'No longer listed',
  status_not_published: 'Status not published',
}

const num = (y: string | null | undefined): number | null => {
  if (y == null) return null
  const n = Number.parseInt(y, 10)
  return Number.isFinite(n) ? n : null
}

/** No start date on record: placed by the year a source listed it (listed_by), or only at today (none). */
export const isUndated = (site: TimelineSite): boolean => site.appear_basis === 'listed_by' || site.appear_basis === 'none'

/** The year the site enters the map: its appear year; a site with no date at all enters at `today` (null without one). */
export function enterYear(site: TimelineSite, today?: number | null): number | null {
  const appear = num(site.appear_year)
  if (appear != null) return appear
  return site.appear_basis === 'none' && today != null && Number.isFinite(today) ? today : null
}

/** How far along a site is, for the three statuses that are steps on one path. */
const PROGRESS: Partial<Record<Phase, number>> = { planned: 0, under_construction: 1, operating: 2 }
const STEPS: Phase[] = ['planned', 'under_construction', 'operating']
/** The served status when it is one this chart knows, else null (an unknown word is never used as a phase). */
const knownStatus = (v: unknown): Phase | null => (typeof v === 'string' && (PHASES as string[]).includes(v) ? (v as Phase) : null)

/**
 * The site's phase in `year`, or null before it appears. `today` places the sites with no date at all.
 *
 * A registry site keeps its status today in every year. An Epoch site with dates moves by them (planned, under
 * construction from its first report, operating from its operating year). With `resting` (the year the screen opens on,
 * #1705) the served status sets the frame, so the counts equal the Sites screen and a site never steps backwards:
 * - before the resting year it is never shown further along than its status today;
 * - at the resting year it has its status today;
 * - after it, it starts from its status today and moves on only at a dated step that is still ahead. A cancelled or
 *   no-longer-listed site stays so.
 * A site with no status, or one this chart doesn't know, follows its dates throughout.
 */
export function phaseInYear(site: TimelineSite, year: number, today?: number | null, resting?: number | null): Phase | null {
  const appear = enterYear(site, today)
  if (appear == null || year < appear) return null
  const status = knownStatus(site.status)
  const first = num(site.first_report_year)
  const oper = num(site.operating_year)
  if (!(site.source === 'epoch' && first != null)) return status ?? 'status_not_published'
  const dated: Phase = oper != null && year >= oper ? 'operating' : year >= first ? 'under_construction' : 'planned'
  if (resting == null || status == null) return dated
  if (year === resting) return status
  const now = PROGRESS[status]
  if (year < resting) return now != null && PROGRESS[dated]! > now ? status : dated
  if (now == null) return status === 'status_not_published' ? dated : status
  let step = now
  if (first > resting && year >= first) step = Math.max(step, 1)
  if (oper != null && oper > resting && year >= oper) step = Math.max(step, 2)
  return STEPS[step]!
}

/**
 * Every site in the response by its phase at the resting year, zero counts left out (#1705): what the strip above the
 * map boxes, by the same rule as the map and the year columns. A site not yet placed in a year counts by its status.
 */
export function restingCounts(res: SitesTimelineResponse | null | undefined): Partial<Record<Phase, number>> {
  const out: Partial<Record<Phase, number>> = {}
  if (!res?.sites?.length) return out
  const rest = restYear(res)
  const current = Number.parseInt(res.current_year ?? '', 10)
  const today = Number.isFinite(current) ? current : null
  for (const site of res.sites) {
    const phase = phaseInYear(site, rest, today, rest) ?? knownStatus(site.status) ?? 'status_not_published'
    out[phase] = (out[phase] ?? 0) + 1
  }
  return out
}

export interface SiteInYear {
  site: TimelineSite
  phase: Phase
  /** First shown this year. */
  isNew: boolean
  /** No start date on record (drawn as an outlined square, never as an opening). */
  undated: boolean
}

/** The sites on record by `year`, with their phase then. */
export function sitesInYear(sites: TimelineSite[], year: number, today?: number | null, resting?: number | null): SiteInYear[] {
  const out: SiteInYear[] = []
  for (const site of sites) {
    const phase = phaseInYear(site, year, today, resting)
    if (phase) out.push({ site, phase, isNew: enterYear(site, today) === year, undated: isUndated(site) })
  }
  return out
}

const hasPoint = (s: TimelineSite) => s.latitude != null && s.longitude != null

export interface FrameLegend {
  /** Mapped sites in the frame by phase: these sum to `mapped`. */
  byPhase: Record<Phase, number>
  mapped: number
  /** Of `mapped`: drawn as "start date not on record". */
  undatedMapped: number
  /** Sites in the frame not drawn: no coordinates, or a point off the map (a territory outside the US map). */
  notMapped: number
}

/**
 * The legend for a frame: phase counts of the mapped sites (summing to all mapped sites), plus the not-mapped line.
 * `isPlaced` says whether the map can draw a site (defaults to "has coordinates").
 */
export function frameLegend(inYear: SiteInYear[], isPlaced: (s: TimelineSite) => boolean = hasPoint): FrameLegend {
  const byPhase = Object.fromEntries(PHASES.map((p) => [p, 0])) as Record<Phase, number>
  let mapped = 0
  let undatedMapped = 0
  let notMapped = 0
  for (const s of inYear) {
    if (!isPlaced(s.site)) {
      notMapped += 1
      continue
    }
    mapped += 1
    byPhase[s.phase] += 1
    if (s.undated) undatedMapped += 1
  }
  return { byPhase, mapped, undatedMapped, notMapped }
}

export interface StripColumn {
  year: number
  /** Sites with a start date, by phase that year. */
  dated: Record<Phase, number>
  /** Sites with no start date on record in the frame (the API's per-year `undated`). */
  undated: number
  total: number
  isFuture: boolean
}

/** The strip's columns: the API's SQL totals per year, split into start-dated sites by phase and the undated rest. */
export function stripColumns(res: SitesTimelineResponse | null | undefined): StripColumn[] {
  const today = num(res?.current_year)
  const dated = (res?.sites ?? []).filter((s) => !isUndated(s))
  const resting = restYear(res) || null
  return (res?.years ?? []).flatMap((y) => {
    const year = num(y.year)
    if (year == null) return []
    const byPhase = Object.fromEntries(PHASES.map((p) => [p, 0])) as Record<Phase, number>
    for (const s of sitesInYear(dated, year, today, resting)) byPhase[s.phase] += 1
    return [{ year, dated: byPhase, undated: y.undated ?? 0, total: y.total ?? 0, isFuture: Boolean(y.is_future) }]
  })
}

/** The years the slider runs over, as numbers (the API sends 4-digit strings). */
export function timelineYears(res: SitesTimelineResponse | null | undefined): number[] {
  return (res?.years ?? []).map((y) => num(y.year)).filter((y): y is number => y != null)
}

/**
 * The year the timeline rests on (#1698): this year, or the last year on record before it, never a projected one. 0 with no years.
 */
export function restYear(res: SitesTimelineResponse | null | undefined): number {
  const years = timelineYears(res)
  if (!years.length) return 0
  const first = years[0]!
  const last = years[years.length - 1]!
  const current = Number.parseInt(res?.current_year ?? '', 10)
  return Math.min(last, Number.isFinite(current) ? Math.max(current, first) : last)
}

/**
 * Where Play starts (#1698). At the resting year (where the screen opens) or beyond it, Play runs the whole history from
 * the first year, so the first press is never just the projected years. From an earlier year the reader paused on or
 * moved to, it carries on from there.
 */
export function playStart(year: number, firstYear: number, restingYear: number): number {
  return year >= restingYear ? firstYear : year
}

/** A site's dot fades or pops in only after the reader has moved the year: nothing moves on landing (#1698). */
export function dotEnters({ isNew, reduced, moved }: { isNew: boolean; reduced: boolean; moved: boolean }): boolean {
  return isNew && !reduced && moved
}

export function yearRow(res: SitesTimelineResponse | null | undefined, year: number): TimelineYear | undefined {
  return res?.years?.find((y) => num(y.year) === year)
}

const fmt = (n: number) => n.toLocaleString('en-US')
const sites = (n: number) => `${fmt(n)} data center ${n === 1 ? 'site' : 'sites'}`

/** The display the shared rule picks (#1289): 1–5 sites are a list, not an animation. */
export function timelineDisplay(res: SitesTimelineResponse | null | undefined): DisplayKind {
  // The categories are the phases in the latest year: one status only and under 20 sites is a list too (the shared rule).
  const last = res?.years?.[res.years.length - 1]
  const categories = last ? PHASES.map((p) => (last[p] as number | undefined) ?? 0) : []
  const d = pickDisplay({ items: res?.total ?? 0, categories })
  return d.kind === 'empty' || d.kind === 'list' ? d.kind : 'units'
}

/**
 * The screen's headline (#1428): every site on record, then how many have a start date and how many are only listed.
 * "2,379 data center sites on record across the country: 728 with a known start date, 1,651 listed by 2026 with no
 * earlier date on record". It never says when an undated site began.
 */
export function timelineHeadline(res: SitesTimelineResponse | null | undefined, label: string): string {
  const where = label === 'National' ? 'across the country' : `in ${label}`
  if (!res?.available) return 'Data center sites over time'
  const total = res.total ?? 0
  if (total === 0) return `No data center sites on record ${where}`
  const dated = res.dated ?? 0
  const listed = (res.undated ?? 0) - (res.unplaced ?? 0)
  const parts = [`${fmt(dated)} with a known start date`]
  if (listed > 0) parts.push(`${fmt(listed)} listed by ${res.listed_year ?? res.current_year} with no earlier date on record`)
  if ((res.unplaced ?? 0) > 0) parts.push(`${fmt(res.unplaced ?? 0)} with no date on record`)
  if (dated === total) return `${cap(sites(total))} on record ${where}, all with a known start date`
  return `${cap(sites(total))} on record ${where}: ${parts.join(', ')}`
}

const cap = (s: string) => s.charAt(0).toUpperCase() + s.slice(1)

/**
 * The frame's caption for sites with no start date: "plus 1,651 sites with no start date on record (listed by 2026; they
 * may be older)" once they are on the map, and before then a line saying when they join, so no frame implies they didn't exist.
 */
export function undatedCaption(res: SitesTimelineResponse | null | undefined, year: number): string | null {
  const n = res?.undated ?? 0
  if (!n) return null
  const row = yearRow(res, year)
  const inFrame = row?.undated ?? 0
  const listedYear = res?.listed_year ?? res?.current_year
  if (inFrame > 0) {
    const s = inFrame === 1 ? 'site' : 'sites'
    return `Plus ${fmt(inFrame)} ${s} with no start date on record (squares): listed by ${listedYear}, ${inFrame === 1 ? 'it' : 'they'} may be older.`
  }
  return `${fmt(n)} more ${n === 1 ? 'site has' : 'sites have'} no start date on record and ${n === 1 ? 'joins' : 'join'} the map at ${listedYear}, the year ${n === 1 ? 'it was' : 'they were'} first listed; ${n === 1 ? 'it' : 'they'} may be older.`
}

/** "Announced in 2024" / "Work first on record in 2023 (Epoch AI)" / "Start date not on record; listed by Jul 16, 2026". */
export function appearText(site: TimelineSite): string {
  if (site.appear_basis === 'announced') return `Announced in ${site.appear_year}`
  if (site.appear_basis === 'epoch_first_report') return `Work first on record in ${site.appear_year} (Epoch AI)`
  if (site.appear_basis === 'listed_by') {
    const d = site.listed_on ? new Date(`${site.listed_on}T00:00:00Z`) : null
    const when = d && !Number.isNaN(d.getTime()) ? d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric', timeZone: 'UTC' }) : site.appear_year
    return `Start date not on record; listed by ${when}`
  }
  return 'No date on record'
}

/** The capacity the source publishes, labelled, or null. */
export function capacityText(site: TimelineSite): string | null {
  const mw = (n: number) => `${n.toLocaleString('en-US', { maximumFractionDigits: 1 })} MW`
  const parts: string[] = []
  if (site.capacity_mw_operational != null) parts.push(`${mw(site.capacity_mw_operational)} operating`)
  if (site.capacity_mw_planned != null) parts.push(`${mw(site.capacity_mw_planned)} planned`)
  if (site.it_power_mw != null) parts.push(`${mw(site.it_power_mw)} IT power`)
  return parts.length ? parts.join(' · ') : null
}

/** The operating year, when Epoch dates one: "Operating since 2022" or "Expected operating 2028". */
export function operatingText(site: TimelineSite): string | null {
  if (!site.operating_year) return null
  return site.operating_is_expected ? `Expected operating ${site.operating_year} (Epoch AI projection)` : `Operating since ${site.operating_year}`
}


/**
 * A site's dot radius, in the map's own units (#1724). The radius is a share of the map's width, which is right on a wide
 * screen. On a phone the map is drawn small, and a share of a small map was a dot 1 to 3px across. With `minPx` set, the
 * dot is never narrower than that on screen: the radius grows until it is. The map is fitted whole into its box, so the
 * side that limits the drawing gives the scale. With no drawn size yet (the first render), the share stands.
 */
export function dotRadius({
  vbWidth,
  vbHeight,
  drawnWidth,
  drawnHeight,
  state,
  minPx,
}: {
  vbWidth: number
  vbHeight: number
  drawnWidth: number | null
  drawnHeight: number | null
  state: boolean
  minPx: number
}): number {
  const share = vbWidth / (state ? 70 : 150)
  const scale = mapScale({ vbWidth, vbHeight, drawnWidth, drawnHeight })
  if (!(minPx > 0) || scale == null) return share
  return Math.max(share, minPx / 2 / scale)
}

/** Screen pixels to one unit of the map, or null when the map's drawn size is not known. The map is fitted whole into its box. */
function mapScale({ vbWidth, vbHeight, drawnWidth, drawnHeight }: { vbWidth: number; vbHeight: number; drawnWidth: number | null; drawnHeight: number | null }): number | null {
  if (!drawnWidth || !drawnHeight || !(vbWidth > 0) || !(vbHeight > 0)) return null
  const scale = Math.min(drawnWidth / vbWidth, drawnHeight / vbHeight)
  return scale > 0 ? scale : null
}

/**
 * The side of the outlined square drawn for a site with no start date (#1724): 1.3 of the dot's radius, so a little
 * smaller than a dot. With `minPx` set it is never narrower than that on screen, as for the dot, so on a phone it is still
 * read as a square and not a speck.
 */
export function squareSide(
  r: number,
  { vbWidth, vbHeight, drawnWidth, drawnHeight, minPx }: { vbWidth: number; vbHeight: number; drawnWidth: number | null; drawnHeight: number | null; minPx: number },
): number {
  const side = r * 1.3
  const scale = mapScale({ vbWidth, vbHeight, drawnWidth, drawnHeight })
  if (!(minPx > 0) || scale == null) return side
  return Math.max(side, minPx / scale)
}

/**
 * The points within `radiusPx` screen pixels of (x, y), nearest first (#1699). `scale` is screen px per SVG unit, so the
 * radius in SVG units is radiusPx / scale; (x, y) and the points are in SVG units.
 */
export function sitesNear<T extends { x: number; y: number }>(points: T[], x: number, y: number, radiusPx: number, scale: number): T[] {
  if (!(scale > 0)) return []
  const reach = radiusPx / scale
  return points
    .map((p) => ({ p, d: Math.hypot(p.x - x, p.y - y) }))
    .filter((e) => e.d <= reach)
    .sort((a, b) => a.d - b.d)
    .map((e) => e.p)
}

/**
 * A pointer position (client px) in the map's own units, with how many screen px one unit is (#1699). Worked out from the
 * svg's box on the page and its viewBox, drawn "meet" and centred (the default). Not from `getScreenCTM()`: under a CSS
 * zoom, which the phone fit applies, Firefox reports that matrix in zoomed units, and a tap landed a fifth of the map away.
 * Null when the box or the viewBox has no size.
 */
export function pointerInViewBox(
  clientX: number,
  clientY: number,
  box: { left: number; top: number; width: number; height: number },
  viewBox: readonly [number, number, number, number],
): { x: number; y: number; scale: number } | null {
  const [vx, vy, vw, vh] = viewBox
  if (!(box.width > 0 && box.height > 0 && vw > 0 && vh > 0)) return null
  const scale = Math.min(box.width / vw, box.height / vh)
  const left = box.left + (box.width - vw * scale) / 2
  const top = box.top + (box.height - vh * scale) / 2
  return { x: vx + (clientX - left) / scale, y: vy + (clientY - top) / scale, scale }
}

/** What a tap on the map opens: nothing, one site's record, or a list of the sites there to choose from. */
export type TapOutcome<T> = { kind: 'none' } | { kind: 'one'; site: T } | { kind: 'many'; sites: T[] }

/**
 * What a tap or click on the map opens (#1699). `points` are the sites drawn and `at` is the pointer, both in SVG units
 * (`at` is null when the pointer can't be placed); `scale` is screen px per SVG unit. `targetId` is the dot the event
 * landed on, if any. `synthetic` is a click with no pointer behind it (a screen reader's "activate"): its position means
 * nothing, so it opens the dot it was sent to.
 *
 * Otherwise every site within `radiusPx` screen px counts. One opens. Several ask which, nearest first: the map never
 * picks the top dot for the reader. With none in reach, the dot the event landed on opens, else nothing does.
 */
export function tapOutcome<T extends { x: number; y: number }>(
  points: T[],
  at: { x: number; y: number } | null,
  radiusPx: number,
  scale: number,
  idOf: (p: T) => string,
  targetId: string | null,
  synthetic: boolean,
): TapOutcome<T> {
  const target = targetId ? (points.find((p) => idOf(p) === targetId) ?? null) : null
  if (synthetic) return target ? { kind: 'one', site: target } : { kind: 'none' }
  const near = at ? sitesNear(points, at.x, at.y, radiusPx, scale) : []
  if (near.length > 1) return { kind: 'many', sites: near }
  const one = near[0] ?? target
  return one ? { kind: 'one', site: one } : { kind: 'none' }
}

/** The host of a source link without `www.`, or null when it can't be parsed. */
export function sourceHost(url: string | null | undefined): string | null {
  if (!url) return null
  try {
    return new URL(url).hostname.replace(/^www\./, '') || null
  } catch {
    return null
  }
}

/**
 * Hosts whose pages a record never links to (#1700): a third-party facility page can carry a lead form for lawyers, and
 * the owner decides on #1700 whether registry facility pages may be linked. That decision is applied here, as host names
 * without `www.` (e.g. "example.org"); empty until it is made. The record still names the source, with no link.
 */
export const NO_LINK_HOSTS: ReadonlySet<string> = new Set<string>()

/**
 * "Open on suedatacenters.org ↗": the link says where it leaves to; null when the URL has no usable host or its host is
 * one a record never links to. `noLink` is a parameter so a test can pass its own set.
 */
export function sourceLinkText(url: string | null | undefined, noLink: ReadonlySet<string> = NO_LINK_HOSTS): string | null {
  const host = sourceHost(url)
  return host && !noLink.has(host) ? `Open on ${host} ↗` : null
}

/** A mapped site's place on the map, for the arrow keys (#1726). */
export interface KeyPoint {
  id: string
  x: number
  y: number
}

/**
 * The site the arrow keys move to on the national map (#1726): the nearest one in that direction (a cone-weighted
 * distance, so a site straight ahead beats one off to the side). Home and End go to the westmost and eastmost. With no
 * current site, any of these keys starts at the westmost. An arrow with no site that way stays where it is; a key that
 * isn't a move returns null. Screen y grows downward, so Up is toward smaller y.
 */
export function nextSiteInDirection(points: readonly KeyPoint[], currentId: string | null, key: string): string | null {
  if (!points.length) return null
  const west = [...points].sort((a, b) => a.x - b.x || a.y - b.y || a.id.localeCompare(b.id))
  const dirs: Record<string, [number, number]> = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }
  if (key === 'Home') return west[0]!.id
  if (key === 'End') return west[west.length - 1]!.id
  const dir = dirs[key]
  if (!dir) return null
  const cur = currentId == null ? null : points.find((p) => p.id === currentId)
  if (!cur) return west[0]!.id
  let best: { id: string; cost: number } | null = null
  for (const p of points) {
    if (p.id === cur.id) continue
    const dx = p.x - cur.x
    const dy = p.y - cur.y
    const along = dx * dir[0] + dy * dir[1]
    if (along <= 0) continue
    const across = Math.abs(dx * dir[1] - dy * dir[0])
    const cost = along + 2 * across
    if (!best || cost < best.cost || (cost === best.cost && p.id < best.id)) best = { id: p.id, cost }
  }
  return best ? best.id : cur.id
}

/**
 * The attributes the map's svg carries (#1726). A state or city story keeps its dots in the tab order. Nationally the map
 * is one tab stop with the current site named by aria-activedescendant, and the dots are reached by the arrow keys.
 */
export function siteMapAttrs(national: boolean, activeDomId: string | null, hintId: string) {
  return national
    ? ({
        tabIndex: 0,
        role: 'group' as const,
        'aria-roledescription': 'map',
        'aria-describedby': hintId,
        'aria-activedescendant': activeDomId ?? undefined,
      })
    : ({ role: 'img' as const })
}

/** The id a site's dot carries, for aria-activedescendant. */
export const siteDomId = (id: string) => `dc-site-${id}`
