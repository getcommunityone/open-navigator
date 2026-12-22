import { useMemo } from 'react'
import { useQuery, type QueryClient } from '@tanstack/react-query'
import { fetchTopicCaptionFacts, fetchTopicDefaultProposition, fetchTopicPlaces } from '../api/topics'
import { DEFAULT_SIDE } from '../components/home/readingKey'
import { fetchDataCenterMeetingMentions } from '../api/dataCenters'
import { fetchChartData } from '../api/stance'
import { resolveStoryScope, scopeForLevel, type ResolvedScope } from '../utils/resolveStoryScope'
import { STATE_CODE_TO_NAME } from '../utils/stateMapping'
import { STATE_FIPS_TO_CODE } from '../utils/stateFips'
import { COUNTIES_ALBERS_TOPO, albersPoint, fetchTopo, toFeats } from '../lib/dotMatrix'
import { countyMeetings, countyOfPlace, type CountyPlace } from '../utils/countyStep'
import { useLocation as useSavedLocation } from '../contexts/LocationContext'

type ByPlaceRow = CountyPlace & { latitude?: number | null; longitude?: number | null }
const FIPS_OF_CODE: Record<string, string> = Object.fromEntries(Object.entries(STATE_FIPS_TO_CODE).map(([f, code]) => [code, f]))
const project = (p: ByPlaceRow): [number, number] | null =>
  p.latitude != null && p.longitude != null ? albersPoint(p.longitude, p.latitude) : null

export interface StoryPin {
  name: string
  lat: number
  lon: number
}

export interface StoryScopeState {
  /** The level the story speaks for, and why it stepped up (#1285). */
  resolved: ResolvedScope
  /** The scope the story's queries, label and map use. */
  effective: { stateCode?: string; stateName: string | null; city: string | null; countyGeoid: string | null; county: string | null }
  /** The asked city's real coordinates on record, for the map pin; null when none is on record (or no city asked). */
  pin: StoryPin | null
  /** True once the pin lookup has an answer (found or not). */
  pinKnown: boolean
  /**
   * True once the level is known (#1564): the place's caption facts (and, for a city, its county) have loaded. Until then
   * `effective` is the place asked, which may step up; a page that starts its data queries before this fetches the asked
   * place's data and then the level's again.
   */
  settled: boolean
}

const norm = (s: string | null | undefined) => (s ?? '').trim().toLowerCase().replace(/\s+(city|town|village|borough|cdp)$/, '')

/**
 * The scope a story speaks for (#1285), shared by the home hero and the story pages. Counts come from the topic's caption
 * facts for the place asked (`meetings` for a city, `states[]` for the state). Data centers have a county grain (#1321): the
 * city's county (from its coordinates on record, else the saved location's county) and that county's meetings (its
 * government plus the places inside it) come from the place counts and the county shapes. Other topics skip the county step
 * and the reason says so. The city's pin is the coordinate the meeting record holds for it (the
 * data-center place counts carry each government's latitude and longitude); none on record → no pin.
 */
export function useStoryScope(
  topicSlug: string,
  topicNoun: string,
  stateCode: string | null | undefined,
  city: string | null | undefined,
  /** #3479: false skips the caption / pin / county reads when this topic's card is not shown. */
  enabled = true,
  askedCountyGeoid: string | null | undefined = null,
): StoryScopeState {
  const st = stateCode ?? undefined
  const askedCounty = st && askedCountyGeoid && /^\d{5}$/.test(askedCountyGeoid) ? askedCountyGeoid : null
  const c = st && !askedCounty ? (city ?? '').trim() || null : null
  const facts = useQuery({
    queryKey: askedCounty
      ? ['caption-facts', topicSlug, st ?? '', '', askedCounty]
      : ['caption-facts', topicSlug, st ?? '', c ?? ''],
    queryFn: () => fetchTopicCaptionFacts(topicSlug, st, c, { countyGeoid: askedCounty }),
    enabled: enabled && Boolean(st),
    staleTime: 5 * 60_000,
    retry: 1,
  })
  const { location: saved } = useSavedLocation()
  const countyGrain = topicSlug === 'data-centers'
  const topo = useQuery({
    queryKey: ['us-atlas-counties-albers'],
    queryFn: () => fetchTopo(COUNTIES_ALBERS_TOPO),
    enabled: enabled && Boolean(countyGrain && st && c),
    staleTime: 1000 * 60 * 60,
  })
  const places = useQuery({
    queryKey: ['story-scope', 'place-coords', st ?? ''],
    queryFn: () => fetchDataCenterMeetingMentions({ state: st, limit: 1 }),
    enabled: enabled && Boolean(st && c),
    staleTime: 30 * 60_000,
    retry: 1,
  })
  return useMemo(() => {
    const stateName = st ? (STATE_CODE_TO_NAME[st] ?? st) : null
    const f = facts.data
    const rows = ((places.data?.counts as { by_place?: ByPlaceRow[] } | undefined)?.by_place ?? []) as ByPlaceRow[]
    // The county step (#1321): only for a topic with a county grain; while its inputs load, the city is kept (no jump).
    let county: { name: string; meetings: number; geoid?: string | null } | 'unavailable' | 'unplaced' | null = 'unavailable'
    let countyPending = false
    if (countyGrain && st && c) {
      if (places.isPending || topo.isPending) countyPending = true
      else if (topo.isError || places.isError || !topo.data) county = 'unplaced'
      else {
        const fips = FIPS_OF_CODE[st]
        const feats = toFeats(topo.data, 'counties').filter((x) => fips && x.id.startsWith(fips))
        const sameCity = saved && (saved.state ?? '').toUpperCase() === st && norm(saved.city) === norm(c)
        const feat = countyOfPlace({ city: c, savedCounty: sameCity ? saved?.county : null, byPlace: rows, feats, project })
        county = feat ? countyMeetings(feat, rows, feats, project) : 'unplaced'
      }
    }
    const resolved = askedCounty
      ? {
          asked: 'county' as const,
          level: 'county' as const,
          stateCode: st ?? null,
          stateName,
          city: null,
          county: f?.scope.county ?? f?.place ?? askedCounty,
          countyGeoid: askedCounty,
          askedName: f?.scope.county ?? askedCounty,
          askedMeetings: f?.meetings ?? null,
          meetings: f?.meetings ?? null,
          reason: null,
          short: null,
          heroLine: null,
        }
      : resolveStoryScope({
          topic: topicNoun,
          stateCode: st,
          stateName,
          city: c,
          cityMeetings: c && f && !countyPending ? (f.meetings ?? 0) : null,
          county,
          stateMeetings: st && f ? (f.states.find((s) => s.state_code === st)?.meetings ?? 0) : null,
        })
    const byPlace = (places.data?.counts as { by_place?: { jurisdiction_name?: string | null; latitude?: number | null; longitude?: number | null }[] } | undefined)?.by_place
    const hit = c ? byPlace?.find((p) => norm(p.jurisdiction_name) === norm(c) && p.latitude != null && p.longitude != null) : undefined
    const pin = hit && c ? { name: c, lat: hit.latitude!, lon: hit.longitude! } : null
    // #3479: an idle topic is settled at once — nothing is waiting on its caption or county reads.
    const settled = !enabled || !st || (!facts.isPending && (askedCounty ? true : !countyPending))
    return { resolved, effective: scopeForLevel(resolved), pin, pinKnown: !enabled || !c || !places.isPending, settled }
  }, [enabled, facts.data, facts.isPending, places.data, places.isPending, places.isError, topo.data, topo.isPending, topo.isError, countyGrain, saved, st, c, topicNoun, askedCounty])
}

/**
 * Warm the queries `useStoryScope` waits on for a place (#1564), with the same keys, so a page opened there (a county or town
 * drilled from the home map) knows its level at once instead of after a round trip.
 */
export function prefetchStoryScope(qc: QueryClient, topicSlug: string, stateCode: string, city: string | null, topicId = 0): void {
  void qc.prefetchQuery({
    queryKey: ['caption-facts', topicSlug, stateCode, city ?? ''],
    queryFn: () => fetchTopicCaptionFacts(topicSlug, stateCode, city),
    staleTime: 5 * 60_000,
  })
  // #2125: the story page's Overview waits on the county shapes (a state's map) and, for the data-center story, on the state's
  // meeting counts (the headline and the map's boxes). Warm both with the keys the page reads (`useStoryData`, the Overview's
  // shapes query), so the drill lands on a page that already has them instead of waiting on a round trip after it opens.
  void qc.prefetchQuery({ queryKey: ['us-atlas-counties-albers'], queryFn: () => fetchTopo(COUNTIES_ALBERS_TOPO), staleTime: 1000 * 60 * 60 })
  if (topicSlug === 'data-centers') {
    void qc.prefetchQuery({
      queryKey: ['stance', 'chart', 'meeting-mentions', stateCode, city ?? ''],
      queryFn: () => fetchChartData('meeting-mentions', stateCode, city ?? undefined),
      staleTime: 5 * 60_000,
    })
  }
  // The state's county map reads the topic's places for the question the page opens on (`useTopicReading`, `TopicCountyMap`):
  // ask which question that is, then warm the places for it, the two requests the map otherwise makes one after the other.
  if (topicId > 0 && !city) {
    const key = ['topic-story', topicId, 'default-proposition', stateCode, '']
    void qc
      .fetchQuery({ queryKey: key, queryFn: () => fetchTopicDefaultProposition(topicId, { state: stateCode }), staleTime: 5 * 60_000 })
      .then((d) => {
        const proposition = d?.proposition ?? undefined
        return qc.prefetchQuery({
          queryKey: ['topic-story', topicId, 'places', stateCode, DEFAULT_SIDE, proposition ?? ''],
          queryFn: () => fetchTopicPlaces(topicId, stateCode, { side: DEFAULT_SIDE, ...(proposition ? { proposition } : {}) }),
          staleTime: 5 * 60_000,
        })
      })
      .catch(() => {})
  }
  if (!city) return
  void qc.prefetchQuery({
    queryKey: ['story-scope', 'place-coords', stateCode],
    queryFn: () => fetchDataCenterMeetingMentions({ state: stateCode, limit: 1 }),
    staleTime: 30 * 60_000,
  })
}
