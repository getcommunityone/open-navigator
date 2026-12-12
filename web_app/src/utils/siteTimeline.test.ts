import { describe, expect, it } from 'vitest'
import { nextSiteInDirection, siteMapAttrs } from './siteTimeline'
import type { SitesTimelineResponse, TimelineSite } from '../api/sitesTimeline'
import {
  appearText,
  sitesNear,
  tapOutcome,
  pointerInViewBox,
  sourceHost,
  sourceLinkText,
  capacityText,
  frameLegend,
  operatingText,
  PHASES,
  phaseInYear,
  dotEnters,
  playStart,
  restYear,
  restingCounts,
  sitesInYear,
  stripColumns,
  timelineDisplay,
  timelineHeadline,
  undatedCaption,
  dotRadius,
  squareSide,
} from './siteTimeline'
import { sitesTimelineBoxes } from './screenBoxes'

const site = (kw: Partial<TimelineSite>): TimelineSite =>
  ({
    data_center_site_id: 'x', site_name: 'X', source: 'us_data_center_registry', source_name: 'US Data Center Registry',
    appear_year: '2021', appear_basis: 'announced', status: 'operating', ...kw,
  }) as TimelineSite

// The same fixture as tests/test_api_data_center_sites_timeline.py, so the dots and the SQL totals agree.
const FIXTURE: TimelineSite[] = [
  site({ data_center_site_id: 'e1', source: 'epoch', status: 'operating', appear_year: '2020', first_report_year: '2020', operating_year: '2022' }),
  site({ data_center_site_id: 'e2', source: 'epoch', status: 'under_construction', appear_year: '2024', first_report_year: '2025', operating_year: '2028', operating_is_expected: true }),
  site({ data_center_site_id: 'r1', status: 'operating', appear_year: '2021' }),
  site({ data_center_site_id: 'r2', status: 'cancelled', appear_year: '2023' }),
]

const tally = (year: number) => {
  const t: Record<string, number> = {}
  for (const s of sitesInYear(FIXTURE, year)) t[s.phase] = (t[s.phase] ?? 0) + 1
  return t
}

describe('phaseInYear (#1348), mirroring the API SQL', () => {
  it('matches the per-year totals the SQL test checks', () => {
    expect(tally(2019)).toEqual({})
    expect(tally(2020)).toEqual({ under_construction: 1 })
    expect(tally(2021)).toEqual({ under_construction: 1, operating: 1 })
    expect(tally(2022)).toEqual({ operating: 2 })
    expect(tally(2023)).toEqual({ operating: 2, cancelled: 1 })
    expect(tally(2024)).toEqual({ planned: 1, operating: 2, cancelled: 1 })
    expect(tally(2025)).toEqual({ under_construction: 1, operating: 2, cancelled: 1 })
    expect(tally(2028)).toEqual({ operating: 3, cancelled: 1 })
  })

  it('marks the sites first shown in a year, and never places an undated site', () => {
    expect(sitesInYear(FIXTURE, 2023).filter((s) => s.isNew).map((s) => s.site.data_center_site_id)).toEqual(['r2'])
    expect(phaseInYear(site({ appear_year: undefined as unknown as string }), 2030)).toBeNull()
    // #1428: a site with no date at all enters only at today, never before
    const none = site({ appear_year: null, appear_basis: 'none', status: 'planned' })
    expect(phaseInYear(none, 2025, 2026)).toBeNull()
    expect(phaseInYear(none, 2026, 2026)).toBe('planned')
    expect(phaseInYear(none, 2028, 2026)).toBe('planned')
    expect(phaseInYear(site({ status: null }), 2022)).toBe('status_not_published')
  })
})

const res = (kw: Partial<SitesTimelineResponse>): SitesTimelineResponse =>
  ({ scope: { level: 'state' }, available: true, current_year: '2026', total: 10, dated: 10, undated: 0, unplaced: 0, sites: [], years: [], ...kw }) as SitesTimelineResponse

// #1428: every site, by basis. Same VA fixture as the API's SQL test, plus a listed-by site, a no-date site and one unmapped.
const ALL: TimelineSite[] = [
  ...FIXTURE.map((s) => ({ ...s, latitude: 38.9, longitude: -77.4 })),
  site({ data_center_site_id: 'r5', status: 'operating', appear_year: '2026', appear_basis: 'listed_by', listed_on: '2026-07-16', latitude: 37, longitude: -78 }),
  site({ data_center_site_id: 'r3', status: 'planned', appear_year: null, appear_basis: 'none', latitude: 37.5, longitude: -77 }),
  site({ data_center_site_id: 'e3', source: 'epoch', status: 'under_construction', appear_year: '2024', appear_basis: 'epoch_first_report', first_report_year: '2024', latitude: null, longitude: null }),
]
const ALL_YEARS = [2020, 2021, 2022, 2023, 2024, 2025, 2026, 2027, 2028].map((y) => {
  const t: Record<string, number> = { planned: 0, under_construction: 0, operating: 0, cancelled: 0, no_longer_listed: 0, status_not_published: 0 }
  let undated = 0
  const inYear = sitesInYear(ALL, y, 2026)
  for (const s of inYear) {
    t[s.phase]! += 1
    if (s.undated) undated += 1
  }
  return { year: String(y), ...t, total: inYear.length, undated, is_future: y > 2026 }
})
const ALL_RES = res({ total: 7, dated: 5, mapped: 6, not_mapped: 1, undated: 2, unplaced: 1, listed_year: '2026', sites: ALL, years: ALL_YEARS as never })

describe('the legend and strip count every site (#1428)', () => {
  it('sums the legend to the mapped sites in each frame, plus a not-mapped line', () => {
    for (const y of [2020, 2024, 2026, 2028]) {
      const lg = frameLegend(sitesInYear(ALL, y, 2026))
      expect(PHASES.reduce((n, p) => n + lg.byPhase[p], 0)).toBe(lg.mapped)
      expect(lg.mapped + lg.notMapped).toBe(ALL_YEARS.find((r) => r.year === String(y))!.total)
    }
    // today's frame: every mapped site, at its current status; the undated ones are flagged
    const today = frameLegend(sitesInYear(ALL, 2026, 2026))
    expect(today.mapped).toBe(ALL_RES.mapped)
    expect(today.notMapped).toBe(ALL_RES.not_mapped)
    expect(today.mapped + today.notMapped).toBe(ALL_RES.total)
    expect(today.undatedMapped).toBe(2)
    expect(frameLegend(sitesInYear(ALL, 2025, 2026)).undatedMapped).toBe(0)
    // a site the map can't place (a territory off the US map) moves to "not mapped"; the sum still holds
    const offMap = frameLegend(sitesInYear(ALL, 2026, 2026), (s) => s.latitude != null && s.data_center_site_id !== 'r5')
    expect([offMap.mapped, offMap.notMapped, offMap.undatedMapped]).toEqual([5, 2, 1])
    expect(PHASES.reduce((n, p) => n + offMap.byPhase[p], 0)).toBe(offMap.mapped)
  })

  it('splits each strip column into start-dated phases and the undated rest, summing to the API total', () => {
    for (const c of stripColumns(ALL_RES)) {
      expect(PHASES.reduce((n, p) => n + c.dated[p], 0) + c.undated).toBe(c.total)
    }
    const c26 = stripColumns(ALL_RES).find((c) => c.year === 2026)!
    expect(c26.undated).toBe(2)
    expect(c26.total).toBe(7)
  })
})

describe('the box summary counts today’s frame, not a sum across years (#1428)', () => {
  // #1705: the served per-year row derives a phase from Epoch's dates, which moved 8 sites from under construction to
  // operating on the live site (1,170 against the Sites screen's 1,162). With the resting counts in hand the strip uses
  // them, so it follows the same rule as the map and the year strip.
  it('uses the resting counts when they are given', () => {
    const todayRow = [{ year: '2026', operating: 2, under_construction: 0, planned: 0, cancelled: 0, no_longer_listed: 0, status_not_published: 0, total: 2 }]
    const sites = [
      site({ data_center_site_id: 'a', source: 'epoch', status: 'under_construction', appear_year: '2020', first_report_year: '2020', operating_year: '2025' }),
      site({ data_center_site_id: 'b', status: 'operating' }),
    ]
    const byRow = sitesTimelineBoxes(todayRow as never, 'Testland')!
    expect(byRow.groups.find((g) => g.key === 'Operating')!.count).toBe(2)
    const counts = restingCounts(res({ sites, years: [{ year: '2026', total: 2 }] as never }))
    const byStatus = sitesTimelineBoxes(todayRow as never, 'Testland', counts)!
    expect(byStatus.groups.find((g) => g.key === 'Operating')!.count).toBe(1)
    expect(byStatus.groups.find((g) => g.key === 'Under construction')!.count).toBe(1)
    expect(byStatus.groups.reduce((n, g) => n + g.count, 0)).toBe(2)
  })
  it('boxes every site once', () => {
    const spec = sitesTimelineBoxes(ALL_YEARS as never, 'Virginia')!
    const n = spec.groups.reduce((t, g) => t + g.count, 0)
    expect(n).toBe(ALL_YEARS.find((y) => y.year === '2026')!.total)
  })
})

describe('the screen copy (#1348, #1428)', () => {
  it('headlines every site, with the start-dated and listed-only counts', () => {
    expect(timelineHeadline(res({ total: 2379, dated: 728, undated: 1651, unplaced: 0, listed_year: '2026' }), 'National')).toBe(
      '2,379 data center sites on record across the country: 728 with a known start date, 1,651 listed by 2026 with no earlier date on record',
    )
    expect(timelineHeadline(res({ total: 70, dated: 10, undated: 61, unplaced: 1, listed_year: '2026' }), 'Florida')).toBe(
      '70 data center sites on record in Florida: 10 with a known start date, 60 listed by 2026 with no earlier date on record, 1 with no date on record',
    )
    expect(timelineHeadline(res({ total: 10, dated: 10 }), 'Florida')).toBe('10 data center sites on record in Florida, all with a known start date')
    expect(timelineHeadline(res({ total: 0, dated: 0 }), 'Wyoming')).toBe('No data center sites on record in Wyoming')
  })

  it('captions the undated sites without implying they did not exist earlier', () => {
    expect(undatedCaption(ALL_RES, 2026)).toBe('Plus 2 sites with no start date on record (squares): listed by 2026, they may be older.')
    expect(undatedCaption(ALL_RES, 2024)).toBe(
      '2 more sites have no start date on record and join the map at 2026, the year they were first listed; they may be older.',
    )
    expect(undatedCaption(res({ undated: 0 }), 2026)).toBeNull()
  })

  it('labels a listed-by date as such, never as an opening', () => {
    expect(appearText(ALL[4]!)).toBe('Start date not on record; listed by Jul 16, 2026')
    expect(appearText(ALL[5]!)).toBe('No date on record')
    expect(appearText(ALL[6]!)).toBe('Work first on record in 2024 (Epoch AI)')
  })

  it('uses the shared display rule: 1–5 sites are a list, not an animation', () => {
    expect(timelineDisplay(res({ total: 0 }))).toBe('empty')
    expect(timelineDisplay(res({ total: 4 }))).toBe('list')
    const mixed = [{ year: '2026', planned: 6, under_construction: 1, operating: 1, cancelled: 2, total: 10 }] as never
    expect(timelineDisplay(res({ total: 10, years: mixed }))).toBe('units')
    // one status and under 20 sites: the shared rule lists them
    expect(timelineDisplay(res({ total: 10, years: [{ year: '2026', operating: 10, total: 10 }] as never }))).toBe('list')
    expect(timelineDisplay(res({ total: 2379, years: [{ year: '2026', operating: 2379, total: 2379 }] as never }))).toBe('units')
  })

  it('labels capacity and Epoch’s operating year only when published', () => {
    expect(capacityText(site({ capacity_mw_operational: 48, it_power_mw: 239 }))).toBe('48 MW operating · 239 MW IT power')
    expect(capacityText(site({}))).toBeNull()
    expect(operatingText(site({ operating_year: '2028', operating_is_expected: true }))).toBe('Expected operating 2028 (Epoch AI projection)')
    expect(operatingText(site({}))).toBeNull()
  })
})

// #1698: the timeline waits for a press; Play at the end starts over.
describe('timeline rest year and Play start (#1698)', () => {
  const yrs = res({ years: [2020, 2021, 2022, 2023, 2024, 2025, 2026, 2027, 2028].map((y) => ({ year: String(y) })) as SitesTimelineResponse['years'] })
  it('rests on the latest real year, never a projected one', () => {
    expect(restYear(yrs)).toBe(2026)
    expect(restYear(res({ current_year: '2030', years: yrs.years }))).toBe(2028)
    expect(restYear(res({ current_year: '2010', years: yrs.years }))).toBe(2020)
    expect(restYear(res({ years: [] }))).toBe(0)
  })
  it('Play runs the whole history from the resting year, and continues from an earlier year the reader stopped on', () => {
    // first year 2020, resting (latest real) year 2026; projected years follow it
    expect(playStart(2026, 2020, 2026)).toBe(2020) // at rest: the first press plays everything, not just the projected years
    expect(playStart(2028, 2020, 2026)).toBe(2020) // at the end of the range: start over
    expect(playStart(2023, 2020, 2026)).toBe(2023) // paused or scrubbed to an earlier year: carry on from there
    expect(playStart(2020, 2020, 2026)).toBe(2020)
  })
  it('dots only make an entrance after the reader has moved the year', () => {
    expect(dotEnters({ isNew: true, reduced: false, moved: false })).toBe(false) // landing: nothing moves
    expect(dotEnters({ isNew: true, reduced: false, moved: true })).toBe(true)
    expect(dotEnters({ isNew: true, reduced: true, moved: true })).toBe(false)
    expect(dotEnters({ isNew: false, reduced: false, moved: true })).toBe(false)
  })
})

describe('at the resting year the served status wins (#1705)', () => {
  // Epoch dates this site operating since 2026, but the served status still says under construction.
  const epoch = site({ data_center_site_id: 'e9', source: 'epoch', status: 'under_construction', appear_year: '2024', first_report_year: '2024', operating_year: '2026' })
  const sites = [epoch, site({ data_center_site_id: 'r9', status: 'operating', appear_year: '2021' })]
  const tallyOf = (year: number, resting: number | null) => {
    const t: Record<string, number> = {}
    for (const s of sitesInYear(sites, year, 2026, resting)) t[s.phase] = (t[s.phase] ?? 0) + 1
    return t
  }
  it('counts equal the served status at the resting year, and no year shows the site further along than that', () => {
    expect(tallyOf(2026, 2026)).toEqual({ under_construction: 1, operating: 1 })
    expect(phaseInYear(epoch, 2026, 2026)).toBe('operating') // dates alone would flip it
    expect(tallyOf(2025, 2026)).toEqual({ under_construction: 1, operating: 1 })
    // Its dated opening (2026) is not ahead of today, so nothing moves it on in a projected year: it keeps today's status.
    expect(tallyOf(2027, 2026)).toEqual({ under_construction: 1, operating: 1 })
  })
  it('stripColumns uses the same phase at the resting year', () => {
    const res = {
      available: true, current_year: '2026', sites,
      years: [2025, 2026, 2027].map((y) => ({ year: String(y), total: 2, undated: 0, is_future: y > 2026 })),
    } as unknown as SitesTimelineResponse
    const col = stripColumns(res).find((c) => c.year === 2026)!
    expect(col.dated.under_construction).toBe(1)
    expect(col.dated.operating).toBe(1)
  })
})

// Review of #1716: using the served status only in the resting year made a site jump backwards for one year (operating by
// its dates, under construction at rest, operating again in the projection). The rule now: up to today a site is never
// shown further along than its status today; at rest it has its status; after today it only moves on at a dated future
// step. So a site's phase never goes backwards from one year to the next.
describe('a site never jumps backwards across the years (#1705)', () => {
  const REST = 2026
  const at = (x: TimelineSite, year: number) => phaseInYear(x, year, REST, REST)
  const order: Record<string, number> = { planned: 0, under_construction: 1, operating: 2 }
  it('dated operating in the past but under construction today: under construction throughout, no promotion without a future date', () => {
    const x = site({ source: 'epoch', status: 'under_construction', appear_year: '2020', first_report_year: '2020', operating_year: '2024' })
    expect([2023, 2024, 2025, 2026, 2027, 2028].map((y) => at(x, y))).toEqual(Array(6).fill('under_construction'))
  })
  it('operating today though its dated opening is later: under construction before today, operating from today on', () => {
    const x = site({ source: 'epoch', status: 'operating', appear_year: '2020', first_report_year: '2020', operating_year: '2028' })
    expect([2025, 2026, 2027, 2028].map((y) => at(x, y))).toEqual(['under_construction', 'operating', 'operating', 'operating'])
  })
  it('under construction today with an opening expected later: moves to operating in that projected year', () => {
    const x = site({ source: 'epoch', status: 'under_construction', appear_year: '2024', first_report_year: '2025', operating_year: '2028' })
    expect([2024, 2025, 2026, 2027, 2028].map((y) => at(x, y))).toEqual(['planned', 'under_construction', 'under_construction', 'under_construction', 'operating'])
  })
  it('a cancelled site is cancelled at rest and stays cancelled in the projection', () => {
    const x = site({ source: 'epoch', status: 'cancelled', appear_year: '2020', first_report_year: '2020', operating_year: '2028' })
    expect([2026, 2027, 2028].map((y) => at(x, y))).toEqual(['cancelled', 'cancelled', 'cancelled'])
  })
  it('never goes backwards for any mix of status and dates', () => {
    for (const status of ['planned', 'under_construction', 'operating'] as const)
      for (const first of [2019, 2024, 2027])
        for (const oper of [2021, 2026, 2029]) {
          const x = site({ source: 'epoch', status, appear_year: String(Math.min(first, 2020)), first_report_year: String(first), operating_year: String(oper) })
          const seq = [2020, 2021, 2022, 2023, 2024, 2025, 2026, 2027, 2028, 2029, 2030].map((y) => order[at(x, y) as string]!)
          for (let i = 1; i < seq.length; i++) expect(seq[i], `${status} first ${first} oper ${oper} year ${2020 + i}`).toBeGreaterThanOrEqual(seq[i - 1]!)
          expect(at(x, REST)).toBe(status)
        }
  })
  it('a status it does not know is not used: the dated phase stands, and the boxes count the same phase', () => {
    const odd = site({ source: 'epoch', status: 'weird' as never, appear_year: '2020', first_report_year: '2020', operating_year: '2024' })
    const none = site({ source: 'epoch', status: null as never, appear_year: '2020', first_report_year: '2020', operating_year: '2030' })
    expect(at(odd, REST)).toBe('operating')
    expect(at(none, REST)).toBe('under_construction')
    const counts = restingCounts(res({ sites: [odd, none], years: [{ year: '2026', total: 2 }] as never }))
    expect(counts).toEqual({ operating: 1, under_construction: 1 })
  })
})

describe('sitesNear (#1699)', () => {
  const pts = [
    { id: 'a', x: 100, y: 100 },
    { id: 'b', x: 104, y: 100 },
    { id: 'c', x: 300, y: 300 },
  ]
  it('one hit when only one site is within the radius', () => {
    expect(sitesNear(pts, 300, 301, 12, 1).map((p) => p.id)).toEqual(['c'])
  })
  it('several hits, nearest first', () => {
    expect(sitesNear(pts, 103, 100, 12, 1).map((p) => p.id)).toEqual(['b', 'a'])
  })
  it('none when nothing is close', () => {
    expect(sitesNear(pts, 200, 200, 12, 1)).toEqual([])
  })
  it('converts screen pixels to SVG units with the scale (screen px per SVG unit)', () => {
    // At 0.5 px per unit, 12px reaches 24 units: both a and b; at 4 px per unit it reaches 3 units: only a.
    expect(sitesNear(pts, 100, 110, 12, 0.5).map((p) => p.id)).toEqual(['a', 'b'])
    expect(sitesNear(pts, 100, 110, 12, 4)).toEqual([])
    expect(sitesNear(pts, 100, 102, 12, 4).map((p) => p.id)).toEqual(['a'])
  })
  it('finds nothing for a scale that is not positive', () => {
    expect(sitesNear(pts, 100, 100, 12, 0)).toEqual([])
  })
})

describe('sourceHost / sourceLinkText (#1699)', () => {
  it('names the host of a normal URL', () => {
    expect(sourceHost('https://epoch.ai/data/data-centers')).toBe('epoch.ai')
    expect(sourceLinkText('https://epoch.ai/data/data-centers')).toBe('Open on epoch.ai ↗')
    // #1700 (owner, 2026-12-11): the registry is named, never linked.
    expect(sourceLinkText('https://www.suedatacenters.org/facility/9')).toBeNull()
  })
  it('strips www.', () => {
    expect(sourceHost('https://www.suedatacenters.org/x')).toBe('suedatacenters.org')
  })
  it('is null for a URL that cannot be parsed', () => {
    expect(sourceHost('not a url')).toBeNull()
    expect(sourceLinkText('not a url')).toBeNull()
    expect(sourceLinkText(null)).toBeNull()
  })
  it('gives no link text for a host in the no-link set (#1700), with or without www.', () => {
    const noLink = new Set(['registry.example.org'])
    expect(sourceLinkText('https://www.registry.example.org/facility/9', noLink)).toBeNull()
    expect(sourceLinkText('https://epoch.ai/data', noLink)).toBe('Open on epoch.ai ↗')
  })
})

describe('tapOutcome: what a tap on the map opens (#1699)', () => {
  // Scale 2: one SVG unit is 2 screen px, so the 12px reach is 6 units.
  const pts = [
    { id: 'a', x: 10, y: 10 },
    { id: 'b', x: 11, y: 10 },
    { id: 'c', x: 12, y: 10 },
    { id: 'far', x: 100, y: 100 },
  ]
  const idOf = (p: { id: string }) => p.id
  const tap = (at: { x: number; y: number } | null, targetId: string | null = null, synthetic = false) => tapOutcome(pts, at, 12, 2, idOf, targetId, synthetic)

  it('opens the one site in reach', () => {
    expect(tap({ x: 103, y: 100 })).toEqual({ kind: 'one', site: pts[3] })
  })
  it('asks which when several sites are in reach, nearest first, and never picks the top one', () => {
    // The pointer is on c, the last drawn (so the top dot). All three are within 6 units.
    expect(tap({ x: 12, y: 10 }, 'c')).toEqual({ kind: 'many', sites: [pts[2], pts[1], pts[0]] })
  })
  it('gives each site a 24px target: 11.9px away opens it, 12.1px away does not', () => {
    expect(tap({ x: 100 + 11.9 / 2, y: 100 })).toEqual({ kind: 'one', site: pts[3] })
    expect(tap({ x: 100 + 12.1 / 2, y: 100 })).toEqual({ kind: 'none' })
  })
  it('opens nothing when no site is in reach', () => {
    expect(tap({ x: 50, y: 50 })).toEqual({ kind: 'none' })
  })
  it('opens the dot the event landed on when the pointer cannot be placed', () => {
    expect(tap(null, 'b')).toEqual({ kind: 'one', site: pts[1] })
  })
  it("opens the dot itself on a screen reader's click, whatever its coordinates say", () => {
    // A click with no pointer behind it reports a position that means nothing (often the window's corner).
    expect(tap({ x: 10, y: 10 }, 'far', true)).toEqual({ kind: 'one', site: pts[3] })
    expect(tap({ x: 10, y: 10 }, null, true)).toEqual({ kind: 'none' })
  })
})

describe('pointerInViewBox: a pointer in the map’s own units (#1699)', () => {
  it('maps the box onto the viewBox when their shapes match', () => {
    const vb = [10, 20, 100, 50] as const
    const box = { left: 0, top: 0, width: 200, height: 100 }
    expect(pointerInViewBox(0, 0, box, vb)).toEqual({ x: 10, y: 20, scale: 2 })
    expect(pointerInViewBox(200, 100, box, vb)).toEqual({ x: 110, y: 70, scale: 2 })
  })
  it('centres the drawing in a box of another shape, as the browser does', () => {
    // A box twice as wide as the drawing needs: 100 units at 2px each sit in the middle 200px of 400.
    const at = pointerInViewBox(100, 0, { left: 0, top: 0, width: 400, height: 100 }, [0, 0, 100, 50])
    expect(at).toEqual({ x: 0, y: 0, scale: 2 })
  })
  it('agrees with where a phone browser drew a site under the fit zoom', () => {
    // Measured in Firefox at 390 x 844 with the figure zoomed to 0.8: the site at (56.09, 158.99) was drawn at
    // (154.4, 592.8). getScreenCTM() put the same pointer at (44.5, 126.4), a fifth of the map away.
    const at = pointerInViewBox(154.4, 592.8, { left: 36, top: 510.3, width: 318, height: 114.8 }, [25.28, 62.93, 156.16, 133.58])!
    expect(at.x).toBeCloseTo(56.09, 0)
    expect(at.y).toBeCloseTo(158.99, 0)
    expect(at.scale).toBeCloseTo(0.859, 2)
  })
  it('gives nothing for a box or viewBox with no size', () => {
    expect(pointerInViewBox(5, 5, { left: 0, top: 0, width: 0, height: 10 }, [0, 0, 10, 10])).toBeNull()
    expect(pointerInViewBox(5, 5, { left: 0, top: 0, width: 10, height: 10 }, [0, 0, 0, 10])).toBeNull()
  })
})

describe('dotRadius: a site is never drawn under a set size on screen (#1724)', () => {
  // Oregon's box, roughly: 500 units wide and 370 tall.
  const vb = { vbWidth: 500, vbHeight: 370 }

  it('is a share of the map on a wide screen, where that is already large enough', () => {
    // 900px wide: 1.8px a unit, so width / 70 = 7.1 units is 12.9px across. No floor is asked for.
    expect(dotRadius({ ...vb, drawnWidth: 900, drawnHeight: 666, state: true, minPx: 0 })).toBeCloseTo(500 / 70, 6)
    expect(dotRadius({ ...vb, drawnWidth: 900, drawnHeight: 666, state: false, minPx: 0 })).toBeCloseTo(500 / 150, 6)
  })

  it('grows on a phone until the dot is the floor wide on screen', () => {
    // 150px wide: 0.3px a unit. A 6px dot is 20 units across, so the radius is 10, not 500 / 70 = 7.1.
    const r = dotRadius({ ...vb, drawnWidth: 150, drawnHeight: 111, state: true, minPx: 6 })
    expect(r).toBeCloseTo(10, 6)
    expect(2 * r * (150 / 500)).toBeCloseTo(6, 6)
  })

  it('measures by the side that limits the drawing, since the map is fitted whole into its box', () => {
    // A short box: 318 wide but only 62 tall. The drawing is fitted to the height (62 / 370 px a unit), not the width.
    const r = dotRadius({ ...vb, drawnWidth: 318, drawnHeight: 62, state: true, minPx: 6 })
    expect(2 * r * (62 / 370)).toBeCloseTo(6, 6)
  })

  it('keeps the larger of the two, so a floor never shrinks a dot', () => {
    expect(dotRadius({ ...vb, drawnWidth: 900, drawnHeight: 666, state: true, minPx: 6 })).toBeCloseTo(500 / 70, 6)
  })

  it('falls back to the share of the map when the drawn size is not known yet', () => {
    expect(dotRadius({ ...vb, drawnWidth: 0, drawnHeight: 0, state: true, minPx: 6 })).toBeCloseTo(500 / 70, 6)
    expect(dotRadius({ ...vb, drawnWidth: null, drawnHeight: null, state: true, minPx: 6 })).toBeCloseTo(500 / 70, 6)
  })
})

describe('squareSide: the square for a site with no start date keeps the same floor (#1724)', () => {
  const vb = { vbWidth: 500, vbHeight: 370 }

  it('is 1.3 of the radius where that is wide enough: a square a little smaller than a dot', () => {
    expect(squareSide(7, { ...vb, drawnWidth: 900, drawnHeight: 666, minPx: 0 })).toBeCloseTo(9.1, 6)
    // 1.8px a unit: 9.1 units is 16px, over the floor.
    expect(squareSide(7, { ...vb, drawnWidth: 900, drawnHeight: 666, minPx: 6 })).toBeCloseTo(9.1, 6)
  })

  it('is never under the floor on screen, so on a phone a square is as wide as a dot', () => {
    // 0.3px a unit: 1.3 x 10 = 13 units is 3.9px; the floor asks for 6px, which is 20 units.
    const side = squareSide(10, { ...vb, drawnWidth: 150, drawnHeight: 111, minPx: 6 })
    expect(side).toBeCloseTo(20, 6)
    expect(side * (150 / 500)).toBeCloseTo(6, 6)
  })

  it('is 1.3 of the radius when the drawn size is not known', () => {
    expect(squareSide(10, { ...vb, drawnWidth: null, drawnHeight: null, minPx: 6 })).toBeCloseTo(13, 6)
  })
})

describe('nextSiteInDirection (#1726)', () => {
  const pts = [
    { id: 'a', x: 0, y: 0 },
    { id: 'b', x: 10, y: 1 },
    { id: 'c', x: 10, y: 30 },
    { id: 'd', x: 40, y: 0 },
  ]
  it('moves to the nearest site in the arrow direction', () => {
    expect(nextSiteInDirection(pts, 'a', 'ArrowRight')).toBe('b')
    expect(nextSiteInDirection(pts, 'b', 'ArrowDown')).toBe('c')
    expect(nextSiteInDirection(pts, 'c', 'ArrowUp')).toBe('b')
    expect(nextSiteInDirection(pts, 'd', 'ArrowLeft')).toBe('b')
  })
  it('stays put when nothing lies that way, and ignores other keys', () => {
    expect(nextSiteInDirection(pts, 'a', 'ArrowLeft')).toBe('a')
    expect(nextSiteInDirection(pts, 'a', 'x')).toBeNull()
    expect(nextSiteInDirection([], null, 'ArrowRight')).toBeNull()
  })
  it('starts at the westmost and has Home and End', () => {
    expect(nextSiteInDirection(pts, null, 'ArrowDown')).toBe('a')
    expect(nextSiteInDirection(pts, 'b', 'Home')).toBe('a')
    expect(nextSiteInDirection(pts, 'b', 'End')).toBe('d')
  })
})

describe('siteMapAttrs (#1726)', () => {
  it('makes the national map one tab stop naming the current site', () => {
    const a = siteMapAttrs(true, 'dc-site-x', 'hint')
    expect(a.tabIndex).toBe(0)
    expect(a['aria-activedescendant']).toBe('dc-site-x')
  })
  it('leaves a state or city map as it was', () => {
    expect(siteMapAttrs(false, null, 'hint')).toEqual({ role: 'img' })
  })
})
