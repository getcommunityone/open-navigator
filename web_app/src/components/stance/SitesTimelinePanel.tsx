import ChartFrame, { type LegendItem } from '../chart/ChartFrame'
import { useEffect, useId, useMemo, useRef, useState, type KeyboardEvent, type MouseEvent } from 'react'
import { useScreenActive } from './ActiveScreen'
import { useMediaQuery } from '../../hooks/useMediaQuery'
import { useQuery } from '@tanstack/react-query'
import type { SitesTimelineResponse, TimelineSite } from '../../api/sitesTimeline'
import { STATES_ALBERS_TOPO, NATIONAL_BBOX, albersPoint, bboxOf, fetchTopo, toFeats } from '../../lib/dotMatrix'
import { featPath } from '../home/StoryStatesMap'
import { pickCardCorner } from './countyCardCorner'
import RecordOverlay, { type OverlayContent } from './RecordOverlay'
import { STATE_FIPS_TO_CODE } from '../../utils/stateFips'
import { HOUSE_THEME } from '../../utils/houseTheme'
import { SITE_STATUS_COLORS } from '../../utils/screenBoxes'
import {
  PHASES,
  PHASE_LABEL,
  appearText,
  capacityText,
  frameLegend,
  dotEnters,
  playStart,
  restYear as restYearOf,
  operatingText,
  sitesInYear,
  nextSiteInDirection,
  siteMapAttrs,
  siteDomId,
  pointerInViewBox,
  tapOutcome,
  stripColumns,
  timelineDisplay,
  timelineYears,
  undatedCaption,
  yearRow,
  type Phase,
  dotRadius,
  squareSide,
} from '../../utils/siteTimeline'
import './SitesTimelinePanel.css'

const FIPS_OF_CODE: Record<string, string> = Object.fromEntries(Object.entries(STATE_FIPS_TO_CODE).map(([f, c]) => [c, f]))
const NEUTRAL = HOUSE_THEME.neutral ?? '#8a8f93'

/** One colour per phase, from the palette the status strip uses; "planned" is drawn outlined in its colour, never filled. */
const PHASE_COLOR: Record<Phase, string> = Object.fromEntries(PHASES.map((p) => [p, SITE_STATUS_COLORS[PHASE_LABEL[p]]!])) as Record<Phase, string>

interface Props {
  res: SitesTimelineResponse | undefined
  /** The scope the sites really show (a city's state), for labels. */
  scopeLabel: string
  stateCode?: string
  /** Only for a story without ActiveScreenContext. Leaving the screen stops playback; arriving never starts it (#1698). */
  active?: boolean
  /** The screen's id: the panel plays when that screen is the one in view. */
  screenId?: string
  reduced: boolean
  /** A static render shows this site's record (a test seam; the app never passes it, and on mount the effects clear it). */
  initialPicked?: TimelineSite | null
}

/** A tap counts every site whose centre is within this many screen pixels (a 24px target, #1699). */
const HIT_RADIUS_PX = 12
/** On a phone a site's dot is at least this wide on screen (#1724); it was 1 to 3px. */
const MIN_DOT_PX = 6
/** The least height the phone fit may give the map before it zooms the whole figure instead (#1724). */
const MAP_MIN_PX = 140

const fmt = (n: number) => n.toLocaleString('en-US')

/**
 * The "Over time" screen's figure (#1348, #1428): a map of every data center site with coordinates. A site with a start
 * date appears in that year as a dot; a site with no start date appears in the year a source first listed it as a small
 * outlined square ("start date not on record"); a site with no date at all fades in at today. A year slider (opens paused on the
 * latest real year; Play runs from there, or from the first year at the end, to the last projected one; step-through only
 * under reduced motion), a legend that sums to the mapped sites
 * in the frame plus a "not mapped" line, a stacked strip of the API's per-year totals (undated sites as an outlined block,
 * never as growth), and a record for the site tapped (a tap on several sites asks which). 1–5 sites are listed instead (utils/displayFit, the shared rule).
 */
export default function SitesTimelinePanel({ res, scopeLabel, stateCode, active: activeProp, screenId, reduced, initialPicked }: Props) {
  const active = useScreenActive(screenId, activeProp ?? false)
  const years = useMemo(() => timelineYears(res), [res])
  const current = Number.parseInt(res?.current_year ?? '', 10)
  const lastYear = years[years.length - 1]
  const firstYear = years[0]
  // At rest the map shows this year (or the last year on record before it), never a projected one.
  const restYear = restYearOf(res)
  const [year, setYear] = useState(restYear)
  const [playing, setPlaying] = useState(false)
  /** True once the reader has moved the year (Play, a step, the slider, a strip column): dots animate only after that. */
  const [moved, setMoved] = useState(false)
  const [picked, setPicked] = useState<TimelineSite | null>(initialPicked ?? null)
  /** A tap that landed on several sites: the list to choose from (#1699). */
  const [choices, setChoices] = useState<TimelineSite[] | null>(null)
  /** Where the record's point is, in SVG units, so the overlay sits in the corner farthest from it. */
  const [anchor, setAnchor] = useState<{ x: number; y: number } | null>(null)
  const openerId = useRef<string | null>(null)
  const mapRef = useRef<HTMLDivElement>(null)
  // The map's size on screen (#1724), so a site's dot can be kept wide enough to see on a phone. Read from the <svg>'s own
  // box, which already has the phone fit's zoom in it. The observer only stores the size: it changes none.
  const phone = useMediaQuery('(max-width: 767px)')
  const [drawn, setDrawn] = useState<{ w: number; h: number } | null>(null)
  // The map's <svg> itself, held in state: it mounts after the outlines and the sites have both arrived, and the observer
  // has to start then, whichever came last.
  const [mapSvg, setMapSvg] = useState<SVGSVGElement | null>(null)
  const overlayHead = useRef<HTMLElement>(null)
  // New data (another place, a refetch) puts the timeline back at rest: the resting year, stopped, nothing animating.
  useEffect(() => {
    setYear(restYear)
    setPlaying(false)
    setMoved(false)
    setPicked(null)
    setChoices(null)
  }, [restYear, res])
  // A new year, or playing, closes the record and the chooser: the picked site may not be drawn in that year.
  useEffect(() => {
    setPicked(null)
    setChoices(null)
  }, [year, playing])
  // The record or chooser takes focus when it opens.
  useEffect(() => {
    if (picked || choices) overlayHead.current?.focus({ preventScroll: true })
  }, [picked, choices])

  // Never starts by itself (#1698): the reader presses Play. Leaving the screen stops it and puts it back at rest, so
  // coming back opens on the resting year again.
  useEffect(() => {
    if (!active) {
      setPlaying(false)
      setMoved(false)
      setYear(restYear)
    }
  }, [active, restYear])
  useEffect(() => {
    if (!playing) return
    const tick = Math.max(160, Math.min(650, 7000 / Math.max(1, years.length)))
    const t = window.setInterval(() => {
      setYear((y) => {
        if (y >= lastYear!) {
          setPlaying(false)
          return y
        }
        return y + 1
      })
    }, tick)
    return () => window.clearInterval(t)
  }, [playing, years.length, lastYear])

  const topo = useQuery({ queryKey: ['us-atlas-states-albers'], queryFn: () => fetchTopo(STATES_ALBERS_TOPO), staleTime: 60 * 60_000 })
  const geo = useMemo(() => {
    if (!topo.data) return null
    const all = toFeats(topo.data, 'states').filter((f) => f.id !== '72')
    const fips = stateCode ? FIPS_OF_CODE[stateCode] : null
    const feats = fips ? all.filter((f) => f.id === fips) : all
    if (!feats.length) return null
    const bbox = fips ? bboxOf(feats) : NATIONAL_BBOX
    const pad = (bbox[2] - bbox[0]) * 0.04
    // A band above the map holds the year (#1709): at a corner of the map itself it covered New England's sites.
    const band = (bbox[2] - bbox[0]) * 0.1
    return { feats, vb: [bbox[0] - pad, bbox[1] - pad - band, bbox[2] - bbox[0] + 2 * pad, bbox[3] - bbox[1] + 2 * pad + band] as const }
  }, [topo.data, stateCode])
  useEffect(() => {
    if (!mapSvg || !phone || typeof ResizeObserver === 'undefined') {
      setDrawn(null)
      return
    }
    const read = () => {
      const b = mapSvg.getBoundingClientRect()
      // To the half pixel, so a sub-pixel wobble is not a new size (and not a new render of every dot).
      const w = Math.round(b.width * 2) / 2
      const h = Math.round(b.height * 2) / 2
      setDrawn((d) => (d && d.w === w && d.h === h ? d : { w, h }))
    }
    read()
    const ro = new ResizeObserver(read)
    ro.observe(mapSvg)
    return () => ro.disconnect()
  }, [mapSvg, phone])

  const placed = useMemo(() => {
    const out: { site: TimelineSite; x: number; y: number }[] = []
    for (const s of res?.sites ?? []) {
      if (s.latitude == null || s.longitude == null) continue
      const p = albersPoint(s.longitude, s.latitude)
      if (p) out.push({ site: s, x: p[0], y: p[1] })
    }
    return out
  }, [res])
  const today = Number.isFinite(current) ? current : null
  const inYear = useMemo(() => sitesInYear(res?.sites ?? [], year, today, restYear || null), [res, year, today, restYear])
  const atYear = useMemo(() => {
    const byId = new Map(inYear.map((s) => [s.site.data_center_site_id, s]))
    return placed.flatMap((p) => {
      const s = byId.get(p.site.data_center_site_id)
      return s ? [{ ...p, phase: s.phase, isNew: s.isNew, undated: s.undated }] : []
    })
  }, [placed, inYear])
  // The legend counts what the map draws: a site with coordinates the map can't place (a territory) is "not mapped".
  const legend = useMemo(() => {
    const ids = new Set(placed.map((p) => p.site.data_center_site_id))
    return frameLegend(inYear, (s) => ids.has(s.data_center_site_id))
  }, [inYear, placed])
  const columns = useMemo(() => stripColumns(res), [res])

  // Nationally the map is one tab stop and the arrow keys move between sites (#1726); this is the site they are on.
  const national = !stateCode
  const hintId = useId()
  const [kbdId, setKbdId] = useState<string | null>(null)
  const [said, setSaid] = useState('')
  const kbdSite = kbdId ? atYear.find((d) => d.site.data_center_site_id === kbdId) ?? null : null
  const describeSite = (d: (typeof atYear)[number]) => `${d.site.site_name}: ${PHASE_LABEL[d.phase]}${d.undated ? ', start date not on record' : ''}`
  const moveKbd = (id: string | null) => {
    setKbdId(id)
    const d = id ? atYear.find((x) => x.site.data_center_site_id === id) : null
    setSaid(d ? describeSite(d) : '')
  }
  const onMapKeyDown = (e: KeyboardEvent<SVGSVGElement>) => {
    if (!national) return
    if (e.key === 'Escape') {
      if (picked || choices) {
        e.preventDefault()
        e.stopPropagation()
        closeOverlay()
      } else if (kbdId) {
        e.preventDefault()
        e.stopPropagation()
        moveKbd(null)
      }
      return
    }
    if ((e.key === 'Enter' || e.key === ' ') && kbdSite) {
      e.preventDefault()
      openSite(kbdSite.site, kbdSite.site.data_center_site_id)
      return
    }
    const next = nextSiteInDirection(atYear.map((d) => ({ id: d.site.data_center_site_id, x: d.x, y: d.y })), kbdId, e.key)
    if (next != null) {
      e.preventDefault()
      moveKbd(next)
    }
  }
  const openSite = (site: TimelineSite, from: string | null) => {
    const at = placed.find((p) => p.site.data_center_site_id === site.data_center_site_id)
    setAnchor(at ? { x: at.x, y: at.y } : null)
    openerId.current = from ?? site.data_center_site_id
    setChoices(null)
    setPicked(site)
  }
  /**
   * Close the record or chooser. From the record itself (Close, Escape) focus goes back to the dot that opened it, when
   * that dot is still drawn; a tap elsewhere on the map leaves focus alone. It never scrolls the page.
   */
  const closeOverlay = (returnFocus = true) => {
    setPicked(null)
    setChoices(null)
    const id = openerId.current
    if (returnFocus && id) {
      if (!stateCode) {
        mapRef.current?.querySelector<SVGElement>('svg[data-map-keys]')?.focus({ preventScroll: true })
        return
      }
      const dot = [...(mapRef.current?.querySelectorAll<SVGElement>('[data-site-id]') ?? [])].find((el) => el.getAttribute('data-site-id') === id && el.getAttribute('role') === 'button')
      dot?.focus({ preventScroll: true })
    }
  }
  /**
   * A tap or click anywhere on the map: `tapOutcome` decides (#1699). It listens on the whole map, not on the dots: a dot
   * is 2 to 4px on a phone and some are outlines only, so a finger rarely lands on one. A tap with no site in reach closes
   * an open record.
   */
  const onMapClick = (e: MouseEvent<SVGSVGElement>) => {
    const at = geo ? pointerInViewBox(e.clientX, e.clientY, e.currentTarget.getBoundingClientRect(), geo.vb) : null
    const targetId = (e.target as Element).closest?.('[data-site-id]')?.getAttribute('data-site-id') ?? null
    // `detail` is the click count: 0 means no pointer made this click (a screen reader's "activate").
    const out = tapOutcome(atYear, at, HIT_RADIUS_PX, at?.scale ?? 0, (d) => d.site.data_center_site_id, targetId, e.detail === 0)
    if (out.kind === 'none') {
      if (picked || choices) closeOverlay(false)
      return
    }
    if (out.kind === 'one') return openSite(out.site.site, out.site.site.data_center_site_id)
    openerId.current = out.sites[0]!.site.data_center_site_id
    setAnchor(at ? { x: at.x, y: at.y } : null)
    setPicked(null)
    setChoices(out.sites.map((d) => d.site))
  }

  const display = timelineDisplay(res)
  const note = undatedCaption(res, year)
  const source = (
    <p className="dc-tl-source">
      Sources:{' '}
      <a href="https://epoch.ai/data/data-centers" target="_blank" rel="noopener noreferrer">
        Epoch AI
      </a>{' '}
      and the{' '}
      <a href="https://suedatacenters.org/data-centers/data" target="_blank" rel="noopener noreferrer">
        US Data Center Registry
      </a>{' '}
      (CC BY 4.0).
    </p>
  )

  if (!res) return <p className="dc-tl-status">Loading data center sites…</p>
  if (!res.available) return <p className="dc-tl-status">Data center site dates aren't available right now.</p>
  if (display === 'empty') {
    return (
      <div className="dc-tl" data-display="empty">
        <p className="dc-tl-status">No data center site in {scopeLabel === 'National' ? 'the country' : scopeLabel} is on record.</p>
        {source}
      </div>
    )
  }
  if (display === 'list') {
    return (
      <div className="dc-tl" data-display="list">
        <ul className="stance-fit-list">
          {(res.sites ?? []).map((s) => (
            <li key={s.data_center_site_id}>
              {s.source_url ? (
                <a href={s.source_url} target="_blank" rel="noopener noreferrer">
                  {s.site_name}
                </a>
              ) : (
                <span>{s.site_name}</span>
              )}
              <span className="stance-fit-meta">{[PHASE_LABEL[(s.status as Phase) ?? 'status_not_published'], appearText(s), s.source_name].join(' · ')}</span>
            </li>
          ))}
        </ul>
        {source}
      </div>
    )
  }

  const row = yearRow(res, year)
  const isFuture = Boolean(row?.is_future)
  // What a mark's size is measured against: the map's own units and its size on screen, with the phone's floor.
  const sized = { vbWidth: geo?.vb[2] ?? 0, vbHeight: geo?.vb[3] ?? 0, drawnWidth: drawn?.w ?? null, drawnHeight: drawn?.h ?? null, minPx: phone ? MIN_DOT_PX : 0 }
  const r = geo ? dotRadius({ ...sized, state: Boolean(stateCode) }) : 3
  const maxTotal = Math.max(1, ...columns.map((c) => c.total))

  // Title and key (#1409): the real counts at the chosen year, and the phase colours the dots and bars are drawn with.
  const presentPhases = PHASES.filter((p) => (res.years ?? []).some((y) => ((y[p] as number | undefined) ?? 0) > 0))
  const keyItems: LegendItem[] = [
    ...(presentPhases.length ? presentPhases : PHASES).map((p) => ({
      key: p,
      label: PHASE_LABEL[p],
      color: PHASE_COLOR[p],
      shape: p === 'planned' ? ('hatch' as const) : ('dot' as const),
    })),
    ...(legend.undatedMapped > 0 || columns.some((c) => c.undated > 0) ? [{ key: 'undated', label: 'Start date not on record', color: NEUTRAL, shape: 'box' as const }] : []),
  ]
  const plannedNow = (row?.planned as number | undefined) ?? 0
  const where = scopeLabel === 'National' ? 'nationwide' : `in ${scopeLabel}`
  const mapTitle = `${fmt(legend.mapped)} mapped ${legend.mapped === 1 ? 'site' : 'sites'} ${where} by ${year}${plannedNow > 0 ? `, ${fmt(plannedNow)} planned` : ''}`
  const stripTitle = `${fmt(row?.total ?? 0)} dated sites by ${year}, ${firstYear} to ${lastYear}`

  return (
    <div className="dc-tl" data-display="animated" data-future={isFuture ? '' : undefined}>
      {/* The map and its year controls are one figure: on a phone the fit keeps a figure whole (useScreenFit, #1349), so the
          controls stay in view with the map (#1698). */}
      <figure className="dc-tl-stage" aria-label={`Data center sites by year, ${scopeLabel === 'National' ? 'nationwide' : scopeLabel}`}>
      <ChartFrame title={mapTitle} caption={`Mapped data center sites on record by ${year}, ${scopeLabel === 'National' ? 'nationwide' : scopeLabel}`} legend={keyItems}>
      <div className="dc-tl-map" ref={mapRef}>
        {geo ? (
          <svg ref={setMapSvg} viewBox={geo.vb.join(' ')} data-fit-flex={MAP_MIN_PX} {...siteMapAttrs(national, kbdSite ? siteDomId(kbdSite.site.data_center_site_id) : null, hintId)} data-map-keys={national ? '' : undefined} onKeyDown={onMapKeyDown} onFocus={() => { if (national && !kbdId && !picked) moveKbd(nextSiteInDirection(atYear.map((d) => ({ id: d.site.data_center_site_id, x: d.x, y: d.y })), null, 'Home')) }} onClick={onMapClick} aria-label={`Map of ${fmt(atYear.length)} mapped data center sites on record in ${scopeLabel === 'National' ? 'the country' : scopeLabel} by ${year}`}>
            {/* The year on the map itself, so the map and its year are one block: in a band above the states, where it covers
                no site (#1709). */}
            <text className="dc-tl-year" x={geo.vb[0] + geo.vb[2] * 0.02} y={geo.vb[1] + geo.vb[2] * 0.085} textAnchor="start" fontSize={geo.vb[2] * 0.07} aria-hidden="true">
              {year}
            </text>
            {isFuture && (
              <text className="dc-tl-projected" x={geo.vb[0] + geo.vb[2] * 0.19} y={geo.vb[1] + geo.vb[2] * 0.085} textAnchor="start" fontSize={geo.vb[2] * 0.035} aria-hidden="true">
                PROJECTED
              </text>
            )}
            <g className="dc-tl-land">
              {geo.feats.map((f) => (
                <path key={f.id} d={featPath(f)} />
              ))}
            </g>
            <g>
              {atYear.map((d) => {
                const proposed = d.phase === 'planned'
                const isPicked = picked?.data_center_site_id === d.site.data_center_site_id
                const pick = () => openSite(d.site, d.site.data_center_site_id)
                const onKey = (e: KeyboardEvent) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault()
                    pick()
                  }
                }
                // Each drawn site is one real record, so each mark is a box a particle flight can land on (#3188).
                if (d.undated) {
                  // Start date not on record: a small outlined square, so the site is on the map but not placed as an opening.
                  const side = squareSide(isPicked ? r * 1.6 : r, sized)
                  return (
                    <rect
                      key={d.site.data_center_site_id}
                      className={`dc-tl-dot dc-tl-sq${dotEnters({ isNew: d.isNew, reduced, moved }) ? ' is-fade' : ''}${isPicked ? ' is-picked' : ''}${kbdId === d.site.data_center_site_id ? ' is-kbd' : ''}`}
                      id={siteDomId(d.site.data_center_site_id)}
                      x={d.x - side / 2}
                      y={d.y - side / 2}
                      width={side}
                      height={side}
                      fill="none"
                      stroke={PHASE_COLOR[d.phase]}
                      strokeWidth={r * 0.32}
                      strokeDasharray={proposed ? `${r * 0.5} ${r * 0.35}` : undefined}
                      data-box=""
                      data-group={d.phase}
                      data-site-id={d.site.data_center_site_id}
                      tabIndex={stateCode ? 0 : -1}
                      role="button"
                      aria-label={`${d.site.site_name}: ${PHASE_LABEL[d.phase]}, start date not on record`}
                      onKeyDown={onKey}
                    />
                  )
                }
                return (
                  <circle
                    key={d.site.data_center_site_id}
                    className={`dc-tl-dot${dotEnters({ isNew: d.isNew, reduced, moved }) ? ' is-new' : ''}${isPicked ? ' is-picked' : ''}${kbdId === d.site.data_center_site_id ? ' is-kbd' : ''}`}
                    id={siteDomId(d.site.data_center_site_id)}
                    cx={d.x}
                    cy={d.y}
                    r={isPicked ? r * 1.6 : r}
                    fill={proposed ? 'var(--paper, #fff)' : PHASE_COLOR[d.phase]}
                    stroke={PHASE_COLOR[d.phase]}
                    strokeWidth={proposed ? r * 0.55 : r * 0.25}
                    strokeDasharray={proposed ? `${r * 0.7} ${r * 0.45}` : undefined}
                    data-box=""
                    data-group={d.phase}
                    data-site-id={d.site.data_center_site_id}
                    tabIndex={stateCode ? 0 : -1}
                    role="button"
                    aria-label={`${d.site.site_name}: ${PHASE_LABEL[d.phase]}`}
                    onKeyDown={onKey}
                  />
                )
              })}
            </g>
          </svg>
        ) : topo.isError ? (
          <p className="dc-tl-status">The map could not be loaded right now.</p>
        ) : (
          <div className="dc-tl-map-skeleton" data-fit-flex={MAP_MIN_PX} aria-label="Loading the map" />
        )}
        {national && (
          <>
            <span id={hintId} className="sr-only">
              Use the arrow keys to move between sites, Enter to open a site's record, Escape to leave.
            </span>
            <span className="sr-only" aria-live="polite" aria-atomic="true">
              {said}
            </span>
          </>
        )}
        {(picked || choices) && (() => {
          const fx = geo && anchor ? (anchor.x - geo.vb[0]) / geo.vb[2] : 0.5
          const fy = geo && anchor ? (anchor.y - geo.vb[1]) / geo.vb[3] : 0.5
          const status = (st: string | null | undefined) => PHASE_LABEL[(st as Phase) ?? 'status_not_published']
          const content: OverlayContent = picked
            ? {
                kind: 'record',
                name: picked.site_name,
                lines: [
                  [picked.operator ?? picked.owner, `Status today: ${status(picked.status)}`].filter(Boolean).join(' · '),
                  [appearText(picked), operatingText(picked), capacityText(picked)].filter(Boolean).join(' · '),
                ],
                source: { name: picked.source_name ?? null, url: picked.source_url ?? null },
              }
            : {
                kind: 'choices',
                heading: `${choices!.length} sites here`,
                rows: choices!.map((c) => ({ id: c.data_center_site_id, name: c.site_name, note: status(c.status) })),
              }
          return (
            <RecordOverlay
              content={content}
              corner={pickCardCorner(fx, fy)}
              headRef={overlayHead}
              onClose={() => closeOverlay()}
              onChoose={(id) => {
                const c = choices?.find((x) => x.data_center_site_id === id)
                if (c) openSite(c, openerId.current)
              }}
            />
          )
        })()}
      </div>
      </ChartFrame>
      <p className="dc-tl-yearlabel" aria-hidden="true">
        Year <strong>{year}</strong>
        {isFuture ? ' (projected)' : ''}
      </p>
      <div className="dc-tl-controls">
        {!reduced && (
          <button
            type="button"
            className="dc-tl-btn"
            onClick={() => {
              if (playing) setPlaying(false)
              else {
                setMoved(true)
                setYear(playStart(year, firstYear!, restYear))
                setPlaying(true)
              }
            }}
            aria-label={playing ? 'Pause' : 'Play the years'}
          >
            {playing ? '❚❚' : '▶'}
          </button>
        )}
        <button type="button" className="dc-tl-btn" onClick={() => (setMoved(true), setPlaying(false), setYear((y) => Math.max(firstYear!, y - 1)))} disabled={year <= firstYear!} aria-label="Earlier year" title="Earlier year">
          ‹
        </button>
        <input
          type="range"
          className="dc-tl-range"
          min={firstYear}
          max={lastYear}
          step={1}
          value={year}
          onChange={(e) => {
            setMoved(true)
            setPlaying(false)
            setYear(Number(e.target.value))
          }}
          aria-label="Year"
          aria-valuetext={`${year}${isFuture ? ', projected' : ''}`}
        />
        <button type="button" className="dc-tl-btn" onClick={() => (setMoved(true), setPlaying(false), setYear((y) => Math.min(lastYear!, y + 1)))} disabled={year >= lastYear!} aria-label="Later year" title="Later year">
          ›
        </button>
      </div>
      </figure>

      {/* The counts sit under the map and its controls. */}
      <div className="dc-tl-head">
        <span className="folio-sr-only" aria-live={playing ? 'off' : 'polite'}>
          {year}
          {isFuture ? ', projected' : ''}
        </span>
        <ul className="dc-tl-counts" aria-label={`Mapped sites on record by ${year}: ${fmt(legend.mapped)}`} data-mapped={legend.mapped}>
          {PHASES.filter((p) => legend.byPhase[p] > 0).map((p) => (
            <li key={p} data-phase={p} data-count={legend.byPhase[p]}>
              <span className="dc-tl-key" style={p === 'planned' ? { borderColor: PHASE_COLOR[p] } : { background: PHASE_COLOR[p] }} aria-hidden="true" />
              {PHASE_LABEL[p]} <strong>{fmt(legend.byPhase[p])}</strong>
            </li>
          ))}
          {legend.undatedMapped > 0 && (
            <li data-key="undated" data-count={legend.undatedMapped}>
              <span className="dc-tl-key dc-tl-key-sq" aria-hidden="true" />
              of these, start date not on record <strong>{fmt(legend.undatedMapped)}</strong>
            </li>
          )}
          {legend.notMapped > 0 && (
            <li data-key="not-mapped" data-count={legend.notMapped}>
              Not mapped (no location, or a territory off this map) <strong>{fmt(legend.notMapped)}</strong>
            </li>
          )}
        </ul>
      </div>

      <ChartFrame title={stripTitle} legend={keyItems}>
      <svg className="dc-tl-strip" viewBox={`0 0 ${years.length * 10} 36`} preserveAspectRatio="none" role="img" aria-label={`Running total of sites on record per year, ${firstYear} to ${lastYear}; sites with no start date drawn as an outlined block`}>
        <defs>
          <pattern id="dc-tl-hatch" width="3" height="3" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
            <rect width="3" height="3" fill="var(--paper, #fff)" />
            <line x1="0" y1="0" x2="0" y2="3" stroke={PHASE_COLOR.planned} strokeWidth="1.6" />
          </pattern>
        </defs>
        {columns.map((c, i) => {
          let top = 36
          const yv = c.year
          const uh = (34 * c.undated) / maxTotal
          return (
            <g key={yv} onClick={() => (setMoved(true), setPlaying(false), setYear(yv))} opacity={c.isFuture ? 0.6 : 1} className={yv === year ? 'is-year' : undefined}>
              <rect x={i * 10} y={0} width={10} height={36} fill="transparent" />
              {PHASES.map((p) => {
                const n = c.dated[p]
                if (!n) return null
                const h = (34 * n) / maxTotal
                top -= h
                return <rect key={p} x={i * 10 + 1} y={top} width={8} height={h} fill={p === 'planned' ? 'url(#dc-tl-hatch)' : PHASE_COLOR[p]} />
              })}
              {c.undated > 0 && (
                <rect className="dc-tl-strip-undated" x={i * 10 + 1.3} y={top - uh + 0.3} width={7.4} height={Math.max(0, uh - 0.6)} fill="none" stroke={NEUTRAL} strokeWidth="0.6" />
              )}
              {yv === year && <rect x={i * 10 + 0.3} y={0.3} width={9.4} height={35.4} fill="none" stroke="var(--ink, #222)" strokeWidth="0.6" />}
            </g>
          )
        })}
      </svg>
      </ChartFrame>
      <p className="dc-tl-axis">
        <span>{firstYear}</span>
        {Number.isFinite(current) && lastYear! > current && <span className="dc-tl-axis-future">after {current}: projected</span>}
        <span>{lastYear}</span>
      </p>

      <p className="dc-tl-note" data-undated={row?.undated ?? 0}>
        {[note, legend.notMapped > 0 ? `${fmt(legend.notMapped)} ${legend.notMapped === 1 ? 'site is' : 'sites are'} counted but not drawn (no location, or a territory off this map).` : null]
          .filter(Boolean)
          .join(' ')}{' '}
        Dashed outlines are planned. Tap a site for its record.
      </p>
      {source}
    </div>
  )
}
