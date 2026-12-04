import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import MapSkeleton, { useStateAspect } from './MapSkeleton'
import { useQuery } from '@tanstack/react-query'
import { useMapCardSlot } from './MapCardSlot'
import { tabBetweenMapAndCard } from './mapCardKeys'
import { COUNTIES_ALBERS_TOPO, albersPoint, bboxOf, dotsFor, featAt, fetchTopo, meetingColor, toFeats } from '../../lib/dotMatrix'
import { STATE_FIPS_TO_CODE } from '../../utils/stateFips'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { HOUSE_THEME } from '../../utils/houseTheme'
import { dotSides, speakersOf, sumStances, type StanceCounts } from '../../utils/boxSplit'
import { BOX_COLORS, LEGEND_LABEL, MEETING_GREYS, featPath, positionLine, stanceLine, stanceMapKey } from '../home/StoryStatesMap'
import type { TopicPositions } from '../../utils/topicPositions'
import {
  hasDisagreement,
  leanFill,
  leanLine,
  type LeanCounts,
} from '../home/storyColors'
import { excerptAroundMark } from '../../lib/highlight'
import QuoteCard from './QuoteCard'
import { dataCenterQuoteNote } from '../../utils/topicPositions'
import { resolveVideoId, startFromUrl } from './quoteCardUtils'
import type { MapPassage } from './StoryDotMap'
import { isTouchOnly, prefersStillMedia } from '../../utils/touchOnly'
import { useMapKeyboard, westToEast } from '../../hooks/useMapKeyboard'
import { useChartWidth } from './useChartWidth'
import { pickInsight, type InsightInput } from '../../utils/chartInsight'
import MapBox from './MapBox'
import { drillThen } from '../../utils/heroZoom'
import { useFlightProgressiveCount } from './useProgressiveCount'
import ChartFrame, { type LegendItem } from '../chart/ChartFrame'
import { MAP_MIN_COUNTY_PX, MAP_MIN_LABEL_PX, TALL_ASPECT, labelUnits, mapAspect } from '../../utils/mapFit'

/** Meetings for one government in the scoped state (meeting-mentions `counts.by_place`, #1039). */
export interface PlaceCount extends LeanCounts {
  jurisdiction_id: string
  jurisdiction_name?: string | null
  jurisdiction_type?: string | null
  geoid?: string | null
  latitude?: number | null
  longitude?: number | null
  meetings: number
  /** Real speaker sums for this government's meetings (#1106); 0 or missing when none are on record. */
  speakers_for?: number
  speakers_against?: number
  speakers_question?: number
  speakers_neutral?: number
  caption_comments?: number
  caption_for_cues?: number
  caption_against_cues?: number
  official_for_meetings?: number
  official_against_meetings?: number
  official_divided_meetings?: number
  /** Topic stories (#1349): meetings the AI read where the public didn't speak on the topic (missing, never split). */
  silent_meetings?: number
}

const CAPTION_COLORS = { for: '#388f82', against: '#bc615b', neutral: '#aeb7b8' }
const OFFICIAL_POSITION_COLOR = '#817097'

function commentBands(places: PlaceCount[]): StanceCounts {
  const total = places.reduce((n, p) => n + (p.caption_comments ?? 0), 0)
  const forCues = places.reduce((n, p) => n + (p.caption_for_cues ?? 0), 0)
  const againstCues = places.reduce((n, p) => n + (p.caption_against_cues ?? 0), 0)
  return {
    speakers_for: forCues,
    speakers_against: againstCues,
    speakers_question: 0,
    speakers_neutral: Math.max(0, total - forCues - againstCues),
  }
}

function placeEvidence(place: PlaceCount): string {
  const publicComments = place.caption_comments
    ? `Public captions: ${fmt(place.caption_for_cues ?? 0)} for-cue, ${fmt(place.caption_against_cues ?? 0)} against-cue, ${fmt((place.caption_comments ?? 0) - (place.caption_for_cues ?? 0) - (place.caption_against_cues ?? 0))} other of ${fmt(place.caption_comments)} comments.`
    : ''
  const officialFor = place.official_for_meetings ?? 0
  const officialAgainst = place.official_against_meetings ?? 0
  const officialDivided = place.official_divided_meetings ?? 0
  const officials = officialFor || officialAgainst || officialDivided
    ? `Officials (meeting readings): ${fmt(officialFor)} supportive, ${fmt(officialAgainst)} opposed, ${fmt(officialDivided)} divided or uncertain.`
    : publicComments ? 'Officials: no classified position available.' : ''
  return [publicComments, officials].filter(Boolean).join(' ')
}

interface Props {
  stateCode: string
  /** The city the story is scoped to, if any: the county holding it stands out. */
  scopeCity?: string | null
  /** The scope label, for the figure's accessible name. */
  scopeLabel: string
  byPlace: PlaceCount[]
  /** Narrow the story to another state, or broaden it to the whole country (null). */
  onPickState: (stateCode: string | null) => void
  labelledBy?: string
  /** The scope's meeting passages, newest first. One is quoted while a county is hovered; nothing at rest (#1002). */
  passages?: MapPassage[] | null
  /** Where the desktop hover card goes (#1307, the home page's text column under Start). None → under the legend. */
  cardSlot?: HTMLElement | null
  /**
   * A click (or a tap on a phone) on a county or a town ring drills into the story (#1307, the home hero): `city` is the
   * ring's town, or the county's town with the most meetings on record, or null for the state. None → a click selects.
   */
  onDrill?: (city: string | null) => void
  /** Called at the click, before the drill's zoom (#1564): the page can warm what the next view needs meanwhile. */
  onDrillStart?: (city: string | null) => void
  /** What came up, for the title and captions ("water fluoridation", #1349); the data center story by default. */
  subject?: string
  /**
   * A topic story's own position words (#1349, utils/topicPositions): the `speakers_*` counts are then MEETINGS as the AI
   * read them, and the legend, hover line and note say so in the topic's words. None: speakers on record (data centers).
   */
  positions?: TopicPositions
  /** Meetings in the state the server couldn't place on any government (#1349): added to the "couldn't be placed" note. */
  unplacedMeetings?: number
  /**
   * Title, legend, notes and data table beside/under the map (#1374). Home passes false: the hero already names the place
   * and the panel crowded the map. Story Overview keeps the default (true).
   */
  chrome?: boolean
  /** Extra real findings for the title (#1409): the topic's timeline years, heat by year, the top concern in opposing turns. */
  insightExtras?: Pick<InsightInput, 'years' | 'heatByYear' | 'concern'>
}

const fmt = (n: number) => n.toLocaleString('en-US')
const plural = (n: number) => `${fmt(n)} ${n === 1 ? 'meeting' : 'meetings'}`
const FIPS_OF_CODE: Record<string, string> = Object.fromEntries(Object.entries(STATE_FIPS_TO_CODE).map(([f, c]) => [c, f]))
const norm = (s?: string | null) => (s ?? '').trim().toLowerCase()

/**
 * The Where? map at state scope (#1039), like the Census map's state drill-down: the state's counties as a grid of dots, in the
 * home box map's colours (#1106). Where its governments have speakers on record, a county's dots are split in bands by the real
 * counts of those who spoke against, for, asked a question or took no side; a county with meetings but no stance is grey, light
 * to dark by its real meeting count; a county with none stays the empty colour. A county government counts by its geoid; a
 * city, town or school district is placed in the county its coordinates fall in, and drawn as a ring. United States broadens
 * back to the national map.
 */
export default function StoryCountyMap({ stateCode, scopeCity = null, scopeLabel, byPlace, onPickState, labelledBy, passages, cardSlot = null, onDrill, onDrillStart, subject, positions, unplacedMeetings = 0, chrome = true, insightExtras }: Props) {
  // The card goes in the page's place for it: the home page's, else the story screen's text column (#1768).
  const slot = useMapCardSlot(cardSlot)
  const what = subject ?? 'a data center'
  const [hover, setHover] = useState<string | null>(null)
  const boxActs = useRef<{ enter: (id: string, i: number) => void; pick: (id: string) => void }>({ enter: () => {}, pick: () => {} })
  const boxEnter = useCallback((id: string, i: number) => boxActs.current.enter(id, i), [])
  const boxPick = useCallback((id: string) => boxActs.current.pick(id), [])
  // The map's drawn width (#1309): it is capped by the screen's height, so its labels are sized from what is really drawn.
  const { ref: fitRef, width: drawnWidth } = useChartWidth<HTMLDivElement>(0)
  // A county or town drill (#1552): the map zooms straight into the county, then the page opens it.
  const svgRef = useRef<SVGSVGElement>(null)
  const drillTo = (county: string, city: string | null) => {
    onDrillStart?.(city)
    drillThen(svgRef.current, { selector: `rect[data-group="${county}"]` }, () => onDrill?.(city))
  }
  // With the card outside the map (#1307), leaving the map hides it after a moment, so the mouse can reach its link.
  const hideTimer = useRef<ReturnType<typeof setTimeout> | null>(null)
  const keepCard = () => {
    if (hideTimer.current) clearTimeout(hideTimer.current)
    hideTimer.current = null
  }
  // A click or Enter on a county pins its card (#1706) where the page has no drill of its own: leaving the map or Escape then
  // returns to the pinned county, and only another pick or Escape changes it.
  // Only a story screen that doesn't drill keeps a card open on a click (#1706); a page that drills, or that gives the card its
  // own slot (the home page), keeps its own behaviour.
  const keepOpen = chrome && !cardSlot && !onDrill
  const pinned = useRef<string | null>(null)
  // The pinned county again as state, so the card's wrapper can say it is pinned (a ref alone doesn't re-render).
  const [pinnedId, setPinnedId] = useState<string | null>(null)
  const pin = (id: string | null) => {
    pinned.current = id
    setPinnedId(id)
  }
  const leaveMap = () => {
    keepCard()
    if (!slot) setHover(pinned.current)
    else hideTimer.current = setTimeout(() => setHover(pinned.current), 400)
  }
  // Close a card kept open (its Close button, or Escape with focus inside it, #1768): not kept, not shown, and focus back on the
  // map. The map takes focus first, while a county is still shown, so its focus handler does not start on another county.
  const closeCard = () => {
    pin(null)
    svgRef.current?.focus({ preventScroll: true })
    setHover(null)
  }
  const setShown = (id: string | null) => setHover(id ?? pinned.current)
  useEffect(() => keepCard, [])
  const stateFips = FIPS_OF_CODE[stateCode] ?? null
  const stateName = STATE_CODE_TO_NAME[stateCode] ?? stateCode
  const aspect = useStateAspect(stateCode)
  const { data: topo, isError, refetch } = useQuery({
    queryKey: ['us-atlas-counties-albers'],
    queryFn: () => fetchTopo(COUNTIES_ALBERS_TOPO),
    staleTime: 1000 * 60 * 60,
  })

  const grid = useMemo(() => {
    if (!topo || !stateFips) return null
    const feats = toFeats(topo, 'counties').filter((f) => f.id.startsWith(stateFips))
    if (!feats.length) return null
    const bbox = bboxOf(feats)
    return { feats, bbox, ...dotsFor(feats, bbox, 60) }
  }, [topo, stateFips])
  // The grid's boxes mount a slice per frame, not all in one task (#1458).
  const drawn = useFlightProgressiveCount(grid?.dots.length ?? 0)

  // Each government's county, and its ring position when it isn't a county itself.
  const placed = useMemo(() => {
    if (!grid) return null
    const ids = new Set(grid.feats.map((f) => f.id))
    const byCounty = new Map<string, PlaceCount[]>()
    const rings: { x: number; y: number; place: PlaceCount; county: string }[] = []
    const unplaced: PlaceCount[] = []
    for (const p of byPlace) {
      let county: string | null = null
      let pt: [number, number] | null = null
      if (p.jurisdiction_type === 'county' && p.geoid && ids.has(p.geoid)) county = p.geoid
      else if (p.latitude != null && p.longitude != null) {
        pt = albersPoint(p.longitude, p.latitude)
        county = pt ? featAt(pt[0], pt[1], grid.feats)?.id ?? null : null
      }
      if (!county) {
        unplaced.push(p)
        continue
      }
      byCounty.set(county, [...(byCounty.get(county) ?? []), p])
      if (pt) rings.push({ x: pt[0], y: pt[1], place: p, county })
    }
    const counts = new Map([...byCounty].map(([id, ps]) => [id, ps.reduce((a, p) => a + p.meetings, 0)]))
    const stances = new Map<string, StanceCounts>()
    const captions = new Map<string, StanceCounts>()
    for (const [id, ps] of byCounty) {
      const st = sumStances(ps)
      if (speakersOf(st) > 0) stances.set(id, st)
      const comments = commentBands(ps)
      if (comments.speakers_for + comments.speakers_against > 0) captions.set(id, comments)
    }
    // #1117: Jev's public-against / disagreement meetings summed over the county's governments.
    const leans = new Map<string, { public_against_meetings: number; disagreement_meetings: number }>()
    for (const [id, ps] of byCounty) {
      const l = ps.reduce(
        (a, p) => ({
          public_against_meetings: a.public_against_meetings + Math.max(0, p.public_against_meetings || 0),
          disagreement_meetings: a.disagreement_meetings + Math.max(0, p.disagreement_meetings || 0),
        }),
        { public_against_meetings: 0, disagreement_meetings: 0 },
      )
      if (l.public_against_meetings > 0 || l.disagreement_meetings > 0) leans.set(id, l)
    }
    return { byCounty, counts, stances, captions, leans, rings, unplaced }
  }, [grid, byPlace])

  // Each dot's side (grid order): a county with speakers on record is banded left to right by its real counts, as on the home map.
  const sides = useMemo(() => {
    if (!grid || !placed) return null
    const idx = new Map<string, number[]>()
    grid.dots.forEach((d, i) => idx.set(d.id, [...(idx.get(d.id) ?? []), i]))
    const out = new Array<ReturnType<typeof dotSides>[number]>(grid.dots.length).fill(null)
    for (const [id, st] of new Map([...placed.stances, ...placed.captions])) {
      const is = idx.get(id) ?? []
      dotSides(is.map((i) => grid.dots[i]!), st).forEach((side, k) => {
        out[is[k]!] = side
      })
    }
    return out
  }, [grid, placed])
  // Keyboard (#1146): one tab stop, the arrows move west to east between the counties with meetings (all, when none).
  const order = useMemo(() => {
    if (!grid || !placed) return []
    const withMeetings = westToEast(grid.dots, (i) => ((placed.counts.get(grid.dots[i]!.id) ?? 0) > 0 ? grid.dots[i]!.id : null))
    return withMeetings.length ? withMeetings : westToEast(grid.dots, (i) => grid.dots[i]!.id)
  }, [grid, placed])
  // A pin belongs to the state and the data it was made in (review of #1712): another state, or data without the pinned
  // county, clears it, so no card and no dimmed map is left behind.
  useEffect(() => {
    pinned.current = null
    setPinnedId(null)
    setHover(null)
  }, [stateCode])
  useEffect(() => {
    if (pinned.current && placed && !placed.byCounty.has(pinned.current)) {
      pinned.current = null
      setPinnedId(null)
      setHover(null)
    }
  }, [placed])
  const touch = isTouchOnly()
  const keyNav = useMapKeyboard<string>({
    keys: order,
    active: hover,
    setActive: setShown,
    noun: 'county',
    // Enter drills like a click (#1307), when the page drills.
    onActivate: !onDrill
      ? (id) => {
          if (!touch && keepOpen) pin(id)
          setHover(id)
        }
      : (id) => {
          const t = [...(placed?.byCounty.get(id) ?? [])].filter((p) => p.jurisdiction_type !== 'county').sort((a, b) => b.meetings - a.meetings)[0]
          drillTo(id, t ? (t.jurisdiction_name ?? '').trim().replace(/\s+(city|town|village|borough|CDP)$/, '') : null)
        },
    describe: (id) => {
      const name = grid?.feats.find((f) => f.id === id)?.name ?? id
      const n = placed?.counts.get(id) ?? 0
      return `${/county|parish|borough|city/i.test(name) ? name : `${name} County`}: ${n ? plural(n) : 'no meetings on record'}.`
    },
  })

  // Loading (#1328): the map's box and a quiet shimmer; a failure says so with Try again.
  if (isError) return <MapSkeleton aspect={aspect} error onRetry={() => void refetch()} />
  if (topo && !grid) {
    return (
      <p className="stance-note" role="status">
        No county shapes for {stateName}.
      </p>
    )
  }
  if (!grid || !placed || !sides) return <MapSkeleton aspect={aspect} />

  const { byCounty, counts, stances, captions, leans, rings, unplaced } = placed
  const max = Math.max(0, ...counts.values())
  const officialsOnly = new Set(
    [...byCounty].filter(([id, places]) =>
      !captions.has(id) && !stances.has(id) && !leans.get(id)?.public_against_meetings &&
      places.some((p) => p.official_for_meetings || p.official_against_meetings || p.official_divided_meetings)
    ).map(([id]) => id),
  )
  // Home map colours (#1106): a side's colour, else grey by real meetings, else the empty colour.
  const colorFor = (i: number, n: number | undefined): string => {
    const side = sides[i]
    const id = grid.dots[i]!.id
    if (captions.has(id) && side && side !== 'question') return CAPTION_COLORS[side]
    if (side) return BOX_COLORS[side]
    if (officialsOnly.has(id)) return OFFICIAL_POSITION_COLOR
    // #1117: no speakers on record but the AI reading found the public mostly opposed: the lighter red.
    return n && n > 0 ? leanFill(leans.get(id), meetingColor(n, max, MEETING_GREYS, BOX_COLORS.meetings)) : HOUSE_THEME.neutral
  }
  const leanCounties = [...leans].filter(([id, l]) => l.public_against_meetings > 0 && !stances.has(id) && !captions.has(id)).length
  const disagreeCounties = new Set([...leans].filter(([, l]) => hasDisagreement(l)).map(([id]) => id))
  const speakersTotal = [...stances.values()].reduce((a, st) => a + speakersOf(st), 0)
  const nameOf = (id: string) => grid.feats.find((f) => f.id === id)?.name ?? id
  const countyLabel = (id: string) => {
    const n = nameOf(id)
    return /county|parish|borough|city/i.test(n) ? n : `${n} County`
  }
  const cityCounties = scopeCity
    ? new Set([...byCounty].filter(([, ps]) => ps.some((p) => norm(p.jurisdiction_name).includes(norm(scopeCity)))).map(([id]) => id))
    : null
  const readout = (id: string) => {
    const n = counts.get(id) ?? 0
    if (!n) return `${countyLabel(id)}: no meetings on record`
    const parts = (byCounty.get(id) ?? []).map((p) => `${p.jurisdiction_name ?? p.jurisdiction_id} ${fmt(p.meetings)}`)
    const ps = byCounty.get(id) ?? []
    const st = positions
      ? positionLine({ state_code: id, ...sumStances(ps), silent_meetings: ps.reduce((a, p) => a + Math.max(0, p.silent_meetings ?? 0), 0) }, positions)
      : stanceLine(stances.get(id))
    const lean = leanLine(leans.get(id))
    const evidence = ps.map((p) => {
      const text = placeEvidence(p)
      return text ? `${p.jurisdiction_name ?? p.jurisdiction_id}. ${text}` : ''
    }).filter(Boolean).join(' ')
    return `${countyLabel(id)}: ${plural(n)} (${parts.join(', ')})${st ? `; ${st}` : ''}.${lean ? ` ${lean}` : ''}${evidence ? ` ${evidence}` : ''}`
  }

  // Only while a county is hovered, on a desktop: the newest passage from one of its governments, if the scope has one. A
  // phone has no card (#1277): a tap only selects the county (its outline and the line under the map).
  const hoverNames = new Set((hover ? byCounty.get(hover) ?? [] : []).map((p) => norm(p.jurisdiction_name)))
  const passage = hover && !touch ? (passages ?? []).find((m) => m.evidence && hoverNames.has(norm(m.jurisdiction_name))) : undefined
  const [bx0, by0, bx1, by1] = grid.bbox
  const hoverFeat = hover ? grid.feats.find((f) => f.id === hover) : undefined
  const inlineVideo = keyNav.keyed || prefersStillMedia() ? 'click' : 'autoplay'
  const hoverIn = (id: string) =>
    touch
      ? undefined
      : () => {
          keepCard()
          keyNav.pointed()
          setHover(id)
        }
  // The page's city (#1307): its ring and label are drawn bold, so the place asked stands out.
  const townName = (p: PlaceCount) => (p.jurisdiction_name ?? '').trim().replace(/\s+(city|town|village|borough|CDP)$/, '')
  const isScopeCity = (p: PlaceCount) => Boolean(scopeCity) && norm(townName(p)) === norm(scopeCity)
  // The town a county drills to: its town with the most meetings on record (a county government is not a town).
  const countyTown = (id: string) =>
    [...(byCounty.get(id) ?? [])].filter((p) => p.jurisdiction_type !== 'county').sort((a, b) => b.meetings - a.meetings)[0]
  const clickCounty = (id: string) => {
    if (!onDrill) {
      if (!touch && keepOpen) pin(id)
      return setHover(id)
    }
    const t = countyTown(id)
    drillTo(id, t ? townName(t) : null)
  }
  // Stable handlers for the boxes (MapBox): they call whatever this render's closures are.
  boxActs.current = {
    enter: (id) => {
      keepCard()
      keyNav.pointed()
      setHover(id)
    },
    pick: clickCounty,
  }

  const passagePlace = hover && passage
    ? (byCounty.get(hover) ?? []).find((p) => p.jurisdiction_id === passage.jurisdiction_id)
    : undefined
  const passageEvidence = passagePlace ? placeEvidence(passagePlace) : ''

  const card = passage ? (
        // Desktop only (#1277): under the legend, never over the map; one recording at a time.
        <QuoteCard
          className="map-hover-card"
          compact
          inlineVideo={inlineVideo}
          place={[passage.jurisdiction_name, passage.state_code].filter(Boolean).join(', ')}
          date={passage.meeting_date}
          quote={excerptAroundMark(passage.evidence ?? '')}
          meeting={passage.meeting_title}
          stanceNote={dataCenterQuoteNote(passage.ai_public_lean, passage.ai_official_action)}
          relatedBills={passage.related_bills ?? null}
          videoId={resolveVideoId(passage.video_id, passage.jump_url, passage.video_url)}
          startSeconds={passage.start_seconds ?? startFromUrl(passage.jump_url)}
          url={passage.jump_url ?? passage.video_url}
          speakerName={passage.speaker_display_name ?? null}
          role={passage.speaker_display_name ? passage.speaker_role ?? null : null}
        >
          {passageEvidence && <p className="stance-note">{passageEvidence}</p>}
          {onDrill && hover && (
            // The same action as a click on the county (#1307).
            <button type="button" className="map-hover-open" onClick={() => clickCounty(hover)}>
              Open the story for {countyTown(hover) ? townName(countyTown(hover)!) : stateName} <span aria-hidden="true">→</span>
            </button>
          )}
        </QuoteCard>
  ) : null
  const cardShown = card && (
    <div
      className="map-hover-wrap"
      // A county kept open by a click (the card stays once the pointer leaves).
      data-pinned={keepOpen && pinnedId != null && pinnedId === hover ? '' : undefined}
      // StoryClose leaves Escape alone while focus is inside an active map; the card is part of it.
      data-map-keys={keepOpen ? '' : undefined}
      data-map-active={keepOpen ? '' : undefined}
      onMouseEnter={keepCard}
      onMouseLeave={leaveMap}
    >
      {card}
      {keepOpen && pinnedId != null && pinnedId === hover && (
        <button type="button" className="map-hover-close" aria-label="Close this card" onClick={closeCard}>
          <span aria-hidden="true">×</span>
        </button>
      )}
    </div>
  )

  const r = grid.step * 0.38
  const pad = 4
  const vbW = bx1 - bx0 + pad * 2
  const vbH = by1 - by0 + pad * 2
  const vb = `${bx0 - pad} ${by0 - pad} ${vbW} ${vbH}`
  // Town labels (#1115), in the Data Explorer's label style: each ring's government named beside it, largest meetings first,
  // skipping any label whose box would overlap one already placed. County governments have no ring; one is named at its
  // county's centre only when that spot is free, after every town (#1117), in the cartographic county style: small,
  // uppercase, letter-spaced, lighter ("MARICOPA COUNTY"). Sizes follow the grid step so the labels scale with the map, but
  // never render under 12px (towns) or 10.5px (counties) however small the map is drawn (#1309); fewer then fit, and the
  // overlap rule below drops the rest.
  const labelSize = labelUnits(grid.step * 1.5, vbW, drawnWidth, MAP_MIN_LABEL_PX)
  const countySize = labelUnits(labelSize * 0.82, vbW, drawnWidth, MAP_MIN_COUNTY_PX)
  const labels = (() => {
    const x0 = bx0 - pad
    const x1 = bx1 + pad
    const boxes: [number, number, number, number][] = []
    const free = (b: [number, number, number, number]) =>
      b[0] >= x0 && b[2] <= x1 && !boxes.some((o) => b[0] < o[2] && b[2] > o[0] && b[1] < o[3] && b[3] > o[1])
    const out: { key: string; x: number; y: number; anchor: 'start' | 'middle' | 'end'; text: string; county: string; ring: boolean; mine: boolean }[] = []
    const cands = [
      ...rings.map((g) => ({ place: g.place, x: g.x, y: g.y, county: g.county, ring: true })),
      ...[...byCounty].flatMap(([county, ps]) => {
        const ds = grid.dots.filter((d) => d.id === county)
        if (!ds.length) return []
        const cx = ds.reduce((a, d) => a + d.x, 0) / ds.length
        const cy = ds.reduce((a, d) => a + d.y, 0) / ds.length
        return ps
          .filter((p) => p.jurisdiction_type === 'county' && p.geoid === county)
          .map((p) => ({ place: p, x: cx, y: cy, county, ring: false }))
      }),
    ].sort((a, b) => Number(isScopeCity(b.place)) - Number(isScopeCity(a.place)) || Number(b.ring) - Number(a.ring) || b.place.meetings - a.place.meetings)
    for (const c of cands) {
      // Shown as people say it (#1115): "Casa Grande", not "Casa Grande city" (the Data Explorer's rule). Only the Census's
      // lowercase suffix is dropped, so a name that ends in a capitalised word keeps it ("Garden City", #1117).
      const name = (c.place.jurisdiction_name ?? '').trim()
      const text = c.ring ? name.replace(/\s+(city|town|village|borough|CDP)$/, '') : name.toUpperCase()
      if (!text) continue
      // Uppercase with 0.08em letter-spacing runs wider per character than mixed-case town names.
      const w = c.ring ? text.length * labelSize * 0.55 : text.length * countySize * (0.68 + 0.08)
      const h = (c.ring ? labelSize : countySize) * 1.1
      const top = c.y - h / 2
      const gap = grid.step * 0.95
      const tries: { anchor: 'start' | 'middle' | 'end'; x: number; box: [number, number, number, number] }[] = c.ring
        ? [
            { anchor: 'start', x: c.x + gap, box: [c.x + gap, top, c.x + gap + w, top + h] },
            { anchor: 'end', x: c.x - gap, box: [c.x - gap - w, top, c.x - gap, top + h] },
          ]
        : [{ anchor: 'middle', x: c.x, box: [c.x - w / 2, top, c.x + w / 2, top + h] }]
      const hit = tries.find((t) => free(t.box))
      if (!hit) continue
      boxes.push(hit.box)
      out.push({ key: c.place.jurisdiction_id, x: hit.x, y: c.y, anchor: hit.anchor, text, county: c.county, ring: c.ring, mine: isScopeCity(c.place) })
    }
    return out
  })()

  const listed = [...counts]
    .filter(([, n]) => n > 0)
    .sort((a, b) => b[1] - a[1] || countyLabel(a[0]).localeCompare(countyLabel(b[0])))
  const states = Object.entries(STATE_CODE_TO_NAME)
    .filter(([c]) => FIPS_OF_CODE[c] && FIPS_OF_CODE[c] !== '72')
    .sort((a, b) => a[1].localeCompare(b[1]))
  const unplacedHere = unplaced.reduce((a, p) => a + p.meetings, 0)
  const unplacedAll = unplacedHere + Math.max(0, unplacedMeetings)

  // Title (#1409): the most impactful finding the real counts support (utils/chartInsight), the description as its caption.
  const subjectWords = subject ?? 'data centers'
  const subjectCap = subjectWords.charAt(0).toUpperCase() + subjectWords.slice(1)
  const stateMeetings = byPlace.reduce((a, p) => a + Math.max(0, p.meetings || 0), 0)
  const topCounties = listed.slice(0, 2).map(([id]) => nameOf(id).replace(/\s+(County|Parish)$/i, ''))
  const officialsMeetings = byPlace.reduce((a, p) => a + Math.max(0, p.disagreement_meetings || 0), 0)
  const leanSum = sumStances(byPlace)
  const insight = pickInsight({
    subject: subjectWords,
    place: stateName,
    totalMeetings: stateMeetings,
    topPlaces: topCounties.length > 1 ? topCounties.map((c) => `${c} County`) : [],
    years: insightExtras?.years,
    heatByYear: insightExtras?.heatByYear,
    concern: insightExtras?.concern,
    officials: officialsMeetings > 0 ? { meetings: officialsMeetings } : undefined,
    lean: speakersOf(leanSum) > 0 ? { unit: positions ? 'meetings' : 'speakers', against: leanSum.speakers_against, for: leanSum.speakers_for, other: leanSum.speakers_neutral + leanSum.speakers_question } : undefined,
  })
  const title = insight.kind === 'none' ? `${subjectCap} meetings by county · ${stateName}` : insight.title
  const caption = `${subjectCap} meetings by county · ${stateName}`
  // The key (#1409): every colour and shape drawn, from the same constants the dots use.
  const legend: LegendItem[] = [
    ...(scopeCity ? [{ key: 'focus', label: `${scopeCity}’s county`, color: '#0f172a', shape: 'hatch' as const }] : []),
    ...(stances.size > 0
      ? stanceMapKey.stances(positions ? { ...LEGEND_LABEL, against: positions.against, for: positions.for, neutral: positions.split } : LEGEND_LABEL)
      : []),
    ...(captions.size ? [
      { key: 'caption-for', label: 'Public captions: for wording', color: CAPTION_COLORS.for },
      { key: 'caption-against', label: 'Public captions: against wording', color: CAPTION_COLORS.against },
      { key: 'caption-other', label: 'Other public caption comments', color: CAPTION_COLORS.neutral },
    ] : []),
    ...(leanCounties > 0 ? [stanceMapKey.publicAgainst()] : []),
    ...(officialsOnly.size ? [{ key: 'official-position', label: 'Official position recorded (see data table)', color: OFFICIAL_POSITION_COLOR }] : []),
    stanceMapKey.meetingsRamp(stances.size > 0 || leanCounties > 0 || captions.size > 0 ? undefined : `Meetings on ${subjectWords} (darker = more meetings)`),
    ...(rings.length > 0 ? [{ key: 'ring', label: 'Ring: town on record', color: HOUSE_THEME.ramp[5] ?? '#0f766e', shape: 'ring' as const }] : []),
    stanceMapKey.empty(),
  ]

  return (
    // Leaving the figure (map, lines and card), not moving between them, hides the card (#1277).
    // The layout follows the state's shape (#1309, owner 27 Nov 2026): a tall state in a wide column puts the title, key and
    // notes beside the map so the map can use the screen's height; a wide state keeps them above and below.
    <figure
      className="stance-map stance-map--county map-fade-in"
      aria-labelledby={labelledBy}
      onMouseLeave={leaveMap}
      onMouseEnter={keepCard}
      onKeyDownCapture={(e) => {
        if (slot && tabBetweenMapAndCard(e, svgRef.current)) return
        // Escape unpins here; the map's own key handler (useMapKeyboard) then hides the card, clears what it announced and
        // stops the key. The story's Escape (StoryClose) has already stood aside: it runs first and sees the map is active.
        if (e.key === 'Escape' && (e.target as Element).closest?.('.map-hover-wrap')) {
          // Focus is inside the card itself (#1768): Escape closes it like its Close button, and the story stays open.
          e.preventDefault()
          e.stopPropagation()
          closeCard()
        } else if (e.key === 'Escape' && pinned.current) pin(null)
      }}
      {...keyNav.stageProps}
    >
      {/* The figure is the size container; this inner grid is what the container query lays out (a container can't
          query itself). */}
      <ChartFrame
        title={title}
        titleSupport={insight.support}
        caption={insight.kind === 'none' ? undefined : caption}
        legend={legend}
        className="stance-map-layout"
        headClassName="stance-map-head"
        titleClassName="stance-map-title"
        legendClassName="stance-map-key"
        rootProps={{ 'data-shape': mapAspect(vbW, vbH) < TALL_ASPECT ? 'tall' : 'wide', 'data-chrome': chrome ? undefined : 'off' }}
        controls={
          chrome ? (
            <span className="stance-map-controls">
              <button type="button" className="folio-link-btn" onClick={() => onPickState(null)}>
                United States
              </button>
              <select aria-label="Show one state" className="folio-select" value={stateCode} onChange={(e) => onPickState(e.target.value || null)}>
                <option value="">All states</option>
                {states.map(([c, n]) => (
                  <option key={c} value={c}>
                    {n}
                  </option>
                ))}
              </select>
            </span>
          ) : undefined
        }
      >
      <div className="stance-map-stage">
        {keyNav.sr}
        {/* Fits the screen (#1309): the height is capped by the visible screen and the width follows the state's shape. */}
        <div className="stance-map-fit" ref={fitRef} style={{ ['--map-ar' as string]: mapAspect(vbW, vbH).toFixed(4) }}>
        <svg
          ref={svgRef}
          viewBox={vb}
          className="stance-map-svg"
          data-map="county"
          data-grid-complete={drawn >= grid.dots.length ? '' : undefined}
          aria-label={`Dot map of ${stateName}'s counties, broken down by ${positions ? 'a reading of its meetings' : "speakers' stance"} where any are on record and otherwise shaded by meetings where ${what} came up (the story is scoped to ${scopeLabel}). ${listed.length} ${listed.length === 1 ? 'county has' : 'counties have'} at least one.${leanCounties ? ` ${leanCounties} ${leanCounties === 1 ? 'county is' : 'counties are'} tinted light red where a reading of the meetings found the public mostly opposed.` : ''}${disagreeCounties.size ? ` ${disagreeCounties.size} ${disagreeCounties.size === 1 ? 'county is' : 'counties are'} where a reading of the meetings found officials sided against the public (see the data table).` : ''}`}
          {...keyNav.svgProps}
        >
          {grid.dots.slice(0, drawn).map((d, i) => {
            const n = counts.get(d.id)
            const mine = !cityCounties || cityCounties.has(d.id)
            const s = (n ? r : r * 0.55) * 1.85
            return (
              <MapBox
                key={i}
                id={d.id}
                i={i}
                dataState={stateCode}
                x={d.x - s / 2}
                y={d.y - s / 2}
                size={s}
                fill={colorFor(i, n)}
                opacity={(hover && hover !== d.id) || !mine ? 0.3 : 1}
                active={hover === d.id}
                pointer
                hoverable={!touch}
                onEnter={boxEnter}
                onPick={boxPick}
              />
            )
          })}
          {rings.map((g) => (
            <circle
              key={g.place.jurisdiction_id}
              className="stance-map-place"
              cx={g.x}
              cy={g.y}
              r={grid.step * (isScopeCity(g.place) ? 1 : 0.7)}
              fill="none"
              stroke={isScopeCity(g.place) ? '#0f172a' : (HOUSE_THEME.ramp[5] ?? 'currentColor')}
              strokeWidth={grid.step * (isScopeCity(g.place) ? 0.34 : 0.18)}
              data-scope-city={isScopeCity(g.place) ? '' : undefined}
              opacity={hover && hover !== g.county ? 0.3 : 1}
              style={onDrill ? { cursor: 'pointer' } : undefined}
              onMouseEnter={hoverIn(g.county)}
              onClick={() => (onDrill ? drillTo(g.county, townName(g.place)) : clickCounty(g.county))}
            >
              <title>{`${g.place.jurisdiction_name ?? g.place.jurisdiction_id}: ${plural(g.place.meetings)}`}</title>
            </circle>
          ))}
          {/* County borders over the dots (#1117), like the home map's state outlines, so neighbouring counties read apart. */}
          <g fill="none" stroke="#57534e" strokeOpacity={0.45} strokeWidth={grid.step * 0.06} strokeLinejoin="round" pointerEvents="none">
            {grid.feats.map((f) => (
              <path key={f.id} d={featPath(f)} />
            ))}
          </g>
          {/* The hovered (tapped) county's outline, raised (#1277). */}
          {hoverFeat && (
            <path
              d={featPath(hoverFeat)}
              fill="none"
              stroke="#1c1917"
              strokeWidth={grid.step * 0.32}
              strokeLinejoin="round"
              pointerEvents="none"
              data-active-outline=""
            />
          )}
          <g className="stance-map-labels" pointerEvents="none" aria-hidden="true">
            {labels.map((l) => (
              <text
                key={l.key}
                x={l.x}
                y={l.y}
                textAnchor={l.anchor}
                dominantBaseline="central"
                opacity={hover && hover !== l.county ? 0.3 : 1}
                style={
                  l.ring
                    ? {
                        fontSize: l.mine ? labelSize * 1.15 : labelSize,
                        fontFamily: 'inherit',
                        fontWeight: l.mine ? 800 : 600,
                        fill: l.mine ? '#115e59' : '#0f172a',
                        stroke: '#ffffff',
                        strokeWidth: labelSize * 0.32,
                        strokeLinejoin: 'round',
                        paintOrder: 'stroke',
                      }
                    : {
                        fontSize: countySize,
                        fontFamily: 'inherit',
                        fontWeight: 500,
                        letterSpacing: '0.08em',
                        fill: '#78716c',
                        stroke: '#ffffff',
                        strokeWidth: countySize * 0.32,
                        strokeLinejoin: 'round',
                        paintOrder: 'stroke',
                      }
                }
              >
                {l.text}
              </text>
            ))}
          </g>
        </svg>
        </div>
      </div>
      {chrome ? (
      <div className="stance-map-side">
      <p className="stance-map-readout">
        {hover
          ? readout(hover)
          : onDrill
            ? `${touch ? 'Tap a county or a town to open its story.' : 'Hover a county to hear what was said; click it, or a town, to open its story.'} Rings mark the cities, towns and school districts on record.`
            : `${touch ? 'Tap' : 'Hover'} a county to see its count${touch ? '' : ' and hear what was said'}. Rings mark the cities, towns and school districts on record.`}
      </p>
      {max > 0 && (
        <>
          <p className="stance-note">
            {positions
              ? stances.size > 0
                ? `Broken down by a reading of ${plural(speakersTotal)} where the public spoke, in ${fmt(stances.size)} ${stances.size === 1 ? 'county' : 'counties'}; other counties show meetings only. Each meeting is read by a classifier from its transcript; these are not counted speakers.${positions.forMeans ? ` ${positions.forMeans}.` : ''}`
                : `No reading of ${stateName}'s meetings found the public taking a side yet; counties show meetings only.`
              : captions.size > 0
                ? 'Caption colors use keyword cues. The bands include all eligible public comments. A cue can refer to a project, a restriction, or another proposal.'
                : stances.size > 0
                ? `Broken down by ${fmt(speakersTotal)} ${speakersTotal === 1 ? 'speaker' : 'speakers'} on record in ${fmt(stances.size)} ${stances.size === 1 ? 'county' : 'counties'}; other counties show meetings only.`
                : `No analyzed speaker positions on record in ${stateName} yet.`}
            {leans.size > 0
              ? ' Each meeting is read by a classifier from its transcript; these are not counted speakers. Only “the public mostly opposed” and “officials sided against the public” are shown.'
              : ''}
          </p>
        </>
      )}
      {unplacedAll > 0 && (
        <p className="stance-note" data-unplaced={unplacedAll}>
          {unplacedHere > 0 && unplacedAll === unplacedHere
            ? `${plural(unplacedHere)} from ${unplaced.map((p) => p.jurisdiction_name ?? p.jurisdiction_id).join(', ')} could not be placed in a county and ${unplacedHere === 1 ? 'is' : 'are'} not shaded.`
            : `${plural(unplacedAll)} couldn't be placed on the map${unplacedHere > 0 ? ` (including ${unplaced.map((p) => p.jurisdiction_name ?? p.jurisdiction_id).join(', ')})` : ''} and ${unplacedAll === 1 ? 'is' : 'are'} not shaded.`}
        </p>
      )}
      {slot ? (cardShown ? createPortal(cardShown, slot) : null) : cardShown}
      <details className="stance-map-table">
        <summary>Show data table</summary>
        {listed.length === 0 ? (
          <p className="stance-note">No meetings on record.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th scope="col">County</th>
                <th scope="col">Meetings</th>
                <th scope="col">Governments</th>
                {leans.size > 0 && (
                  <>
                    <th scope="col">Public mostly opposed (meetings)</th>
                    <th scope="col">Officials sided against the public (meetings)</th>
                  </>
                )}
              </tr>
            </thead>
            <tbody>
              {listed.map(([id, n]) => (
                <tr key={id}>
                  <td>{countyLabel(id)}</td>
                  <td>{fmt(n)}</td>
                  <td>
                    {(byCounty.get(id) ?? []).map((p) => (
                      <div key={p.jurisdiction_id}>
                        <strong>{p.jurisdiction_name ?? p.jurisdiction_id}</strong> ({fmt(p.meetings)})
                        {placeEvidence(p) && <div>{placeEvidence(p)}</div>}
                      </div>
                    ))}
                  </td>
                  {leans.size > 0 && (
                    <>
                      <td>{fmt(leans.get(id)?.public_against_meetings ?? 0)}</td>
                      <td>{fmt(leans.get(id)?.disagreement_meetings ?? 0)}</td>
                    </>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </details>
      </div>
      ) : (
        // Home hero (#1374): no side panel; the hover card still goes in the text column under Start.
        slot ? (cardShown ? createPortal(cardShown, slot) : null) : cardShown
      )}
      </ChartFrame>
    </figure>
  )
}
