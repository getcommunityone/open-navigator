// Live data for the three homepage concepts (#2034). Every figure comes from an existing public API:
//   /api/topics/{id}/states      meetings per state on a curated topic, plus the newest verbatim passage
//   /api/search/?q=&types=decisions   decisions whose text matches, with a ts_headline snippet
//   /api/topics/{slug}/upcoming  upcoming meetings whose agenda or history matches the topic
// When a request fails or returns nothing, the concept falls back to sampleData.ts, and every card that does says so.
import { useCallback, useMemo } from 'react'
import { useQueries, useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import api from '../../lib/api'
import { STATE_CODES } from '../../lib/usStates'
import { stateName } from '../../utils/routeMeta'
import { SAMPLE_MEETINGS, SAMPLE_STATE_COUNTS, SAMPLE_STORIES } from './sampleData'

export type TopicKey = 'data-centers' | 'surveillance' | 'taxes' | 'healthcare'

export interface PreviewQuote {
  /** Verbatim passage; matched words in <mark>. */
  text: string
  place: string | null
  date: string | null
  url: string | null
  /** Where the passage comes from ("Meeting recording", "Decision record"). */
  source: string
  /** The meeting recording's YouTube id, when the passage has one (drives the card's thumbnail). */
  videoId?: string | null
}

export interface PreviewStory {
  key: TopicKey
  eyebrow: string
  headline: string
  dek: string
  /** The headline count, or null when unknown. */
  stat: number | null
  /** What the count counts, including its scope. */
  statLabel: string
  quote: PreviewQuote | null
  href: string
  sample: boolean
  /** Set when the card can't be counted at the page's scope and shows a wider one instead; the card prints it. */
  scopeNote?: string | null
}

export interface PreviewMeeting {
  id: string
  date: string | null
  time: string | null
  place: string | null
  stateCode: string | null
  body: string | null
  title: string | null
  sourceUrl: string | null
  sourceLabel: string
  matched: string | null
  topic: TopicKey
  sample: boolean
}

export interface StateCount {
  state_code: string
  state: string | null
  meetings: number
}

// --- scope (?state=&city=) -------------------------------------------------------------------------------------------

export interface PreviewScope {
  state: string | null
  city: string | null
  stateLabel: string | null
  /** "National", "Alabama" or "Tuscaloosa, AL": the label the page shows, always the filter in effect. */
  label: string
  /** The same scope as a phrase: "nationwide", "in Alabama", "in Tuscaloosa, AL". */
  where: string
  /** `?sample=1` forces sample content, `?sample=0` never shows it. */
  sampleMode: 'auto' | 'force' | 'off'
  setPlace: (state: string | null, city?: string | null) => void
  /** Carry the scope into another route's query string. */
  query: (extra?: Record<string, string>) => string
}

export function usePreviewScope(): PreviewScope {
  const [params, setParams] = useSearchParams()
  const rawState = (params.get('state') ?? '').trim().toUpperCase()
  const state = STATE_CODES.includes(rawState) ? rawState : null
  const city = state ? (params.get('city') ?? '').trim() || null : null
  const stateLabel = stateName(state)
  const label = city && state ? `${city}, ${state}` : stateLabel ?? 'National'
  const where = label === 'National' ? 'nationwide' : `in ${label}`
  const s = params.get('sample')
  const sampleMode = s === '1' ? 'force' : s === '0' ? 'off' : 'auto'

  const setPlace = useCallback(
    (st: string | null, c?: string | null) => {
      setParams(
        (prev) => {
          const next = new URLSearchParams(prev)
          next.delete('state')
          next.delete('city')
          if (st) next.set('state', st)
          if (st && c) next.set('city', c)
          return next
        },
        { replace: false },
      )
    },
    [setParams],
  )

  const query = useCallback(
    (extra: Record<string, string> = {}) => {
      const q = new URLSearchParams(extra)
      if (state) q.set('state', state)
      if (city) q.set('city', city)
      const str = q.toString()
      return str ? `?${str}` : ''
    },
    [state, city],
  )

  return { state, city, stateLabel, label, where, sampleMode, setPlace, query }
}

// --- topics ----------------------------------------------------------------------------------------------------------

interface TopicDef {
  key: TopicKey
  pill: string
  eyebrow: string
  headline: string
  dek: string
  /** Curated topic id with per-state counts, when there is one. */
  topicId?: number
  /** Slug for /api/topics/{slug}/upcoming and /stories/{slug}. */
  slug?: string
  /** Free-text decision search, for topics without a curated story. */
  search?: string
}

// Interface copy only: no figures live here.
export const TOPICS: TopicDef[] = [
  {
    key: 'data-centers',
    pill: 'Data centers',
    eyebrow: 'Land, water and power',
    headline: 'Is a data center coming near you?',
    dek: 'Where councils are weighing new data centers, and what residents said about water, power and noise.',
    topicId: 100001,
    slug: 'data-centers',
  },
  {
    key: 'surveillance',
    pill: 'Flock cameras',
    eyebrow: 'Surveillance',
    headline: "Who's watching your roads?",
    dek: 'License plate readers and police cameras: where they are approved, debated or turned down.',
    topicId: 100004,
    slug: 'license-plate-readers',
  },
  {
    key: 'taxes',
    pill: 'Taxes',
    eyebrow: 'Your money',
    headline: 'What will you pay in local taxes?',
    dek: 'Property tax rates, millage hearings and levies, straight from the decisions your local boards made.',
    search: 'property tax',
  },
  {
    key: 'healthcare',
    pill: 'Healthcare',
    eyebrow: 'Health',
    headline: 'Who decides about your local hospital?',
    dek: 'Hospitals, clinics and ambulance service: the votes that keep care close to home.',
    search: 'hospital',
  },
]

export const topicDef = (k: TopicKey) => TOPICS.find((t) => t.key === k)!

interface StatesResp {
  total_meetings: number
  states: StateCount[]
  newest: { excerpt?: string | null; video_id?: string | null; date?: string | null; city?: string | null; jurisdiction_name?: string | null; state_code?: string | null; video_url?: string | null; meeting_url?: string | null }[]
}

interface SearchResp {
  total_results: number
  results: { decisions?: { title: string; subtitle?: string; description?: string | null; url: string; metadata?: { meeting_date?: string | null } }[] }
}

const STALE = 10 * 60_000

function useTopicStatesQueries(state: string | null) {
  return useQueries({
    queries: TOPICS.filter((t) => t.topicId).map((t) => ({
      queryKey: ['design-preview', 'states', t.topicId, state],
      queryFn: () =>
        api
          .get<StatesResp>(`/topics/${t.topicId}/states`, { params: { state: state ?? undefined, quotes_per_state: 1 } })
          .then((r) => r.data),
      staleTime: STALE,
      retry: 1,
    })),
  })
}

function useSearchQueries(state: string | null, city: string | null, enabled = true) {
  return useQueries({
    queries: TOPICS.filter((t) => t.search).map((t) => ({
      queryKey: ['design-preview', 'search', t.search, state, city],
      queryFn: () =>
        api
          .get<SearchResp>('/search/', {
            params: { q: t.search, types: 'decisions', limit: 10, state: state ?? undefined, city: city ?? undefined },
          })
          .then((r) => r.data),
      enabled,
      staleTime: STALE,
      retry: 1,
    })),
  })
}

function placeOf(n: { city?: string | null; jurisdiction_name?: string | null; state_code?: string | null }): string | null {
  const p = n.jurisdiction_name || n.city
  if (!p) return n.state_code ?? null
  return n.state_code ? `${p}, ${n.state_code}` : p
}

/** Light "clean verbatim" for display: drops fillers (um, uh), speaker markers (>>) and stammered repeats, and starts
 *  at a sentence edge when the passage begins mid-sentence. Words are never added or reworded; cuts show as "…". */
export function cleanExcerpt(text: string): string {
  let t = text
    .replace(/>>\s*/g, '')
    .replace(/\b(?:um+|uh+|erm)\b[,.]?\s*/gi, '')
    .replace(/\b(\w+)(\s+\1\b)+/gi, '$1')
    .replace(/\s{2,}/g, ' ')
    .replace(/(?:…|\.\.\.)(?:\s*(?:…|\.\.\.))+/g, '…')
    .trim()
  const plain = t.replace(/<\/?mark>/g, '')
  if (/^[a-z]/.test(plain)) {
    const m = t.slice(0, 120).match(/[.?!]\s+(?=[A-Z<])/)
    const firstMark = t.indexOf('<mark>')
    if (m && m.index !== undefined && (firstMark < 0 || m.index + m[0].length <= firstMark)) t = t.slice(m.index + m[0].length)
    else t = `…${t}`
  }
  return t
}

/** Meeting titles often repeat the date the date block already shows ("December 7, 2026 Board of Supervisors Meeting"). */
export function stripTitleDate(title: string | null): string | null {
  if (!title) return title
  const months = '(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)'
  const out = title
    .replace(new RegExp(`\\b${months}\\.?\\s+\\d{1,2},?\\s+\\d{4}\\b`, 'gi'), '')
    .replace(/\b\d{1,2}[/-]\d{1,2}[/-]\d{2,4}\b/g, '')
    .replace(/\b\d{4}-\d{1,2}-\d{1,2}\b/g, '')
    .replace(/\s*[|:–-]\s*$/g, '')
    .replace(/^\s*[|:–-]\s*/g, '')
    .replace(/\s{2,}/g, ' ')
    .trim()
  return out.length >= 6 ? out : title
}

/** True when every highlighted word is the query word itself (or its plural): "Hospitality" is not "hospital". */
export function marksAreWholeWords(desc: string, query: string): boolean {
  const words = query.toLowerCase().split(/\s+/)
  const marked = [...desc.matchAll(/<mark>([^<]+)<\/mark>/g)].map((m) => m[1]!.toLowerCase())
  return marked.length > 0 && marked.every((w) => words.some((q) => w === q || w === `${q}s` || w === `${q}es`))
}

/** The four featured stories for the scope, live where the API answers, sample (and labelled) where it doesn't. */
export function usePreviewStories(scope: PreviewScope): { stories: PreviewStory[]; loading: boolean } {
  const statesQ = useTopicStatesQueries(scope.state)
  const searchQ = useSearchQueries(scope.state, scope.city)
  // A city with no matching decisions widens to its state, and the card says so.
  const stateSearchQ = useSearchQueries(scope.state, null, Boolean(scope.city))

  return useMemo(() => {
    const curated = TOPICS.filter((t) => t.topicId)
    const searched = TOPICS.filter((t) => t.search)
    const loading = [...statesQ, ...searchQ].some((q) => q.isPending)
    const stateScope = scope.stateLabel ? `in ${scope.stateLabel}` : 'nationwide'

    const stories: PreviewStory[] = TOPICS.map((t) => {
      const base = { key: t.key, eyebrow: t.eyebrow, headline: t.headline, dek: t.dek }
      const sample = SAMPLE_STORIES[t.key]
      let live: PreviewStory | null = null
      if (t.topicId) {
        const q = statesQ[curated.indexOf(t)]
        const d = q?.data
        const count = scope.state ? (d?.states.find((s) => s.state_code === scope.state)?.meetings ?? 0) : (d?.total_meetings ?? 0)
        const n = d?.newest.find((x) => !scope.state || x.state_code === scope.state)
        if (d && count > 0) {
          live = {
            ...base,
            stat: count,
            statLabel: `${count === 1 ? 'meeting' : 'meetings'} ${stateScope} discussed this`,
            quote: n?.excerpt
              ? { text: cleanExcerpt(n.excerpt), place: placeOf(n), date: n.date ?? null, url: n.meeting_url || n.video_url || null, source: 'Meeting recording', videoId: n.video_id ?? null }
              : null,
            href: `/stories/${t.slug}${scope.query()}`,
            sample: false,
            // These topics are counted state by state, so a city scope shows its state and says so.
            scopeNote: scope.city ? `Counted for all of ${scope.stateLabel}` : null,
          }
        }
      } else if (t.search) {
        const i = searched.indexOf(t)
        const pickFrom = (d: SearchResp | undefined) => {
          const rows = d?.results.decisions ?? []
          return rows.find((r) => r.description && marksAreWholeWords(r.description, t.search!)) ?? null
        }
        let d = searchQ[i]?.data
        let top = pickFrom(d)
        let where = scope.city && scope.state ? `in ${scope.city}, ${scope.state}` : stateScope
        let scopeNote: string | null = null
        if ((!d || d.total_results === 0 || !top) && scope.city) {
          const wide = stateSearchQ[i]?.data
          const wideTop = pickFrom(wide)
          if (wide && wide.total_results > 0 && wideTop) {
            d = wide
            top = wideTop
            where = stateScope
            scopeNote = `Counted for all of ${scope.stateLabel}`
          }
        }
        if (d && d.total_results > 0 && top) {
          const parts = (top.subtitle ?? '').split(' • ')
          live = {
            ...base,
            stat: d.total_results,
            statLabel: d.total_results === 1 ? `decision ${where} matches “${t.search}”` : `decisions ${where} match “${t.search}”`,
            quote: {
              text: cleanExcerpt(top.description!),
              place: parts.length >= 3 ? parts[2]! : null,
              date: (top.subtitle ?? '').match(/\((\d{4}-\d{2}-\d{2})\)\s*$/)?.[1] ?? null,
              url: top.url,
              source: 'Decision record',
            },
            href: `/search${scope.query({ q: t.search, type: 'decisions' })}`,
            sample: false,
            scopeNote,
          }
        }
      }
      const failedOrEmpty = !live && !loading
      if (scope.sampleMode === 'force' || (scope.sampleMode === 'auto' && failedOrEmpty)) {
        return {
          ...base,
          ...sample,
          statLabel: `sample count, not real data`,
          href: t.slug ? `/stories/${t.slug}${scope.query()}` : `/search${scope.query({ q: t.search ?? '' })}`,
        }
      }
      return (
        live ?? {
          ...base,
          stat: null,
          statLabel: loading ? 'Loading…' : `No records ${scope.where} yet`,
          quote: null,
          href: t.slug ? `/stories/${t.slug}${scope.query()}` : `/search${scope.query({ q: t.search ?? '' })}`,
          sample: false,
        }
      )
    })
    return { stories, loading }
  }, [statesQ, searchQ, stateSearchQ, scope])
}

/** Meetings per state for a curated topic (map concept). */
export function usePreviewStateCounts(key: TopicKey, scope: PreviewScope): { rows: StateCount[]; total: number | null; sample: boolean; loading: boolean; available: boolean } {
  const t = topicDef(key)
  const q = useQuery({
    queryKey: ['design-preview', 'states', t.topicId, null],
    queryFn: () => api.get<StatesResp>(`/topics/${t.topicId}/states`, { params: { quotes_per_state: 1 } }).then((r) => r.data),
    enabled: Boolean(t.topicId),
    staleTime: STALE,
    retry: 1,
  })
  if (!t.topicId) return { rows: [], total: null, sample: false, loading: false, available: false }
  const rows = q.data?.states ?? []
  const useSample = scope.sampleMode === 'force' || (scope.sampleMode === 'auto' && !q.isPending && rows.length === 0)
  if (useSample) return { rows: SAMPLE_STATE_COUNTS, total: null, sample: true, loading: false, available: true }
  return { rows, total: q.data?.total_meetings ?? null, sample: false, loading: q.isPending, available: true }
}

interface UpcomingResp {
  available: boolean
  as_of?: string | null
  items: {
    upcoming_id: string
    date: string
    time?: string | null
    jurisdiction_name?: string | null
    state_code: string
    body_name?: string | null
    title?: string | null
    source_url: string
    source_label: string
    matched_text: string
  }[]
}

const withUpcoming = TOPICS.filter((t) => t.slug)

/** Upcoming meetings on the two topics that publish them, merged by date, for the scope. */
function useUpcomingQueries(state: string | null, city: string | null, enabled = true) {
  return useQueries({
    queries: withUpcoming.map((t) => ({
      queryKey: ['design-preview', 'upcoming', t.slug, state, city],
      queryFn: () =>
        api
          .get<UpcomingResp>(`/topics/${t.slug}/upcoming`, { params: { state: state ?? undefined, city: city ?? undefined, limit: 12 } })
          .then((r) => r.data),
      enabled,
      staleTime: STALE,
      retry: 1,
    })),
  })
}

function toMeetings(qs: { data?: UpcomingResp }[], limit: number): PreviewMeeting[] {
  return qs
    .flatMap((q, i) =>
      (q.data?.items ?? []).map(
        (it): PreviewMeeting => ({
          id: it.upcoming_id,
          date: it.date,
          time: it.time ?? null,
          place: it.jurisdiction_name ? `${it.jurisdiction_name}, ${it.state_code}` : it.state_code,
          stateCode: it.state_code,
          body: it.body_name ?? null,
          title: stripTitleDate(it.title ?? null),
          sourceUrl: it.source_url,
          sourceLabel: it.source_label,
          matched: it.matched_text ? cleanExcerpt(it.matched_text) : null,
          topic: withUpcoming[i]!.key,
          sample: false,
        }),
      ),
    )
    // One meeting can match both topics: list it once.
    .filter((m, i, all) => all.findIndex((o) => o.date === m.date && o.title === m.title && o.place === m.place) === i)
    .sort((a, b) => (a.date ?? '').localeCompare(b.date ?? ''))
    .slice(0, limit)
}

/** Upcoming meetings on the two topics that publish them, merged by date. A city with none widens to its state (and
 *  says so in `widened`) before the preview falls back to labelled samples. */
export function usePreviewUpcoming(
  scope: PreviewScope,
  limit = 6,
): { meetings: PreviewMeeting[]; loading: boolean; sample: boolean; asOf: string | null; widened: string | null } {
  const qs = useUpcomingQueries(scope.state, scope.city)
  const wideQs = useUpcomingQueries(scope.state, null, Boolean(scope.city))
  return useMemo(() => {
    const loading = qs.some((q) => q.isPending)
    let meetings = toMeetings(qs, limit)
    let widened: string | null = null
    if (!loading && meetings.length === 0 && scope.city) {
      const wide = toMeetings(wideQs, limit)
      if (wide.length) {
        meetings = wide
        widened = `Nothing scheduled in ${scope.city} on these topics yet, so this shows ${scope.stateLabel}.`
      }
    }
    const asOf = qs.map((q) => q.data?.as_of).find(Boolean) ?? null
    if (scope.sampleMode === 'force' || (scope.sampleMode === 'auto' && !loading && meetings.length === 0 && !wideQs.some((q) => q.isPending))) {
      return { meetings: SAMPLE_MEETINGS, loading: false, sample: true, asOf: null, widened: null }
    }
    return { meetings, loading, sample: false, asOf, widened }
  }, [qs, wideQs, scope.sampleMode, scope.city, scope.stateLabel, limit])
}

/** Resolve free text (address, city, ZIP) to a state and city through the existing geocoder proxy. The text is sent
 *  once to resolve a place and is not stored (AGENTS.md privacy: a looked-up address is used, not kept). */
export async function geocodePlace(text: string): Promise<{ state: string; city: string | null } | null> {
  const res = await fetch(`/api/geocode/search?q=${encodeURIComponent(text)}&limit=1`)
  if (!res.ok) return null
  const rows = (await res.json()) as { address?: Record<string, string> }[]
  const a = rows?.[0]?.address
  if (!a) return null
  const iso = a['ISO3166-2-lvl4'] ?? ''
  const st = iso.startsWith('US-') ? iso.slice(3) : ''
  if (!STATE_CODES.includes(st)) return null
  const city = a.city || a.town || a.village || a.hamlet || null
  return { state: st, city }
}
