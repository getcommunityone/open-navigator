// Live data for the openai design-lab concepts (#2115). Every figure shown comes from one of these public endpoints.
import { useQuery } from '@tanstack/react-query'
import api from '../../../lib/api'
import { fetchTopicMeetings, fetchTopicStates, type TopicMeeting } from '../../../api/topics'
import { nominatimUsStateCode } from '../../../utils/stateMapping'
import { broader, makeScope, type Scope } from './scope'
import { bestQuote, cleanQuote, wholeWordMarks, type CleanQuote } from './text'

/** Fewer records than this for a city and a section counts the whole state instead, and says so. */
export const MIN_CITY_RECORDS = 3

export type StoryKey =
  | 'data-centers'
  | 'flock'
  | 'taxes'
  | 'healthcare'
  | 'short-term-rentals'
  | 'guns'
  | 'water-fluoridation'
  | 'pickleball'

export interface StoryDef {
  key: StoryKey
  title: string
  /** The noun phrase in a count's label: "meetings that discussed {noun}". */
  noun: string
  kind: 'topic' | 'decisions'
  topicId?: number
  /** The `/api/topics/{slug}/upcoming` slug, and the production story route. */
  slug?: string
  query?: string
}

export const STORY_DEFS: StoryDef[] = [
  { key: 'data-centers', title: 'Data centers', noun: 'data centers', kind: 'topic', topicId: 100001, slug: 'data-centers' },
  { key: 'flock', title: 'Flock cameras', noun: 'Flock and license plate cameras', kind: 'topic', topicId: 100004, slug: 'license-plate-readers' },
  { key: 'taxes', title: 'Property taxes', noun: 'property tax', kind: 'decisions', query: 'property tax' },
  { key: 'healthcare', title: 'Healthcare', noun: 'healthcare', kind: 'decisions', query: 'healthcare' },
]
/** The other curated topics behind the "more" pills: same shape, not part of the four headline stories. */
export const MORE_DEFS: StoryDef[] = [
  { key: 'short-term-rentals', title: 'Short-term rentals', noun: 'short-term rentals', kind: 'topic', topicId: 100003, slug: 'short-term-rentals' },
  { key: 'guns', title: 'Gun control', noun: 'gun control', kind: 'topic', topicId: 100005, slug: 'guns' },
  { key: 'water-fluoridation', title: 'Water fluoridation', noun: 'water fluoridation', kind: 'topic', topicId: 100002, slug: 'water-fluoridation' },
  { key: 'pickleball', title: 'Pickleball', noun: 'pickleball', kind: 'topic', topicId: 100006, slug: 'pickleball' },
]
export const storyDef = (k: string | null | undefined) => [...STORY_DEFS, ...MORE_DEFS].find((d) => d.key === k) ?? null

/** A topic's matched meetings for a scope, each with its clean verbatim passage (the match evidence). */
export function useTopicRecords(def: StoryDef | null, s: Scope) {
  return useQuery({
    queryKey: ['lab-openai', 'topic-meetings', def?.topicId, s.stateCode ?? '', s.city ?? '', 'records'],
    queryFn: () => fetchTopicMeetings(def!.topicId!, { state: s.stateCode ?? undefined, city: s.city ?? undefined, limit: 12 }),
    enabled: Boolean(def && def.kind === 'topic'),
    staleTime: minutes,
    retry: 1,
    select: (d) =>
      d.items.flatMap((m) => {
        const q = cleanQuote(m.excerpt)
        return q
          ? [{ id: `${m.video_id}-${m.date}`, quote: q, place: [m.jurisdiction_name ?? m.city, m.state_code].filter(Boolean).join(', '), date: m.date, title: m.title, speaker: m.speaker_display_name ?? null, href: m.video_url ?? `https://www.youtube.com/watch?v=${m.video_id}` }]
          : []
      }),
  })
}

export interface StoryEvidence {
  quote: CleanQuote
  place: string
  date: string | null
  /** Who said it, as the record names them ("First L." for a resident), or null. */
  speaker: string | null
  /** The source: the recording (at the passage where known) or the decision record. */
  href: string
  sourceLabel: string
  /** The app's page for the record, when there is one. */
  recordHref?: string | null
}

export interface StoryFigure {
  def: StoryDef
  /** The scope the figure was counted for (the asked city may widen to its state). */
  shown: Scope
  asked: Scope
  count: number | null
  /** The asked city's own count when the section widened to the state. */
  askedCount: number | null
  /** National only: how many states have any. */
  states: number | null
  evidence: StoryEvidence | null
  status: 'loading' | 'error' | 'ready'
}

const minutes = 5 * 60_000

function topicEvidence(items: TopicMeeting[]): StoryEvidence | null {
  const hit = bestQuote(items, (m) => m.excerpt)
  if (!hit) return null
  const m = hit.row
  return {
    quote: hit.quote,
    place: [m.jurisdiction_name ?? m.city, m.state_code].filter(Boolean).join(', '),
    date: m.date,
    speaker: m.speaker_display_name ?? null,
    href: m.video_url ?? `https://www.youtube.com/watch?v=${m.video_id}`,
    sourceLabel: 'Meeting recording',
    recordHref: m.meeting_url ?? null,
  }
}

interface SearchDecision {
  title: string
  description: string | null
  url: string
  metadata: { jurisdiction?: string | null; state_code?: string | null; meeting_date?: string | null; video_id?: string | null; meeting_name?: string | null }
}
interface SearchResponse {
  type_totals: { decisions: number }
  results: { decisions: SearchDecision[] }
}

async function fetchDecisions(query: string, s: Scope): Promise<SearchResponse> {
  const params: Record<string, string> = { q: query, types: 'decisions', limit: '12' }
  if (s.stateCode) params.state = s.stateCode
  if (s.city) params.city = s.city
  return (await api.get<SearchResponse>('/search/', { params })).data
}

export interface DecisionRow {
  title: string
  snippet: string
  place: string
  date: string | null
  href: string
  videoHref: string | null
}

export function decisionRows(res: SearchResponse | undefined, query: string): DecisionRow[] {
  const out: DecisionRow[] = []
  for (const d of res?.results.decisions ?? []) {
    const marked = wholeWordMarks(d.description, query)
    const q = marked ? cleanQuote(marked, 260) : null
    if (!q) continue
    out.push({
      title: d.title.trim(),
      snippet: q.text,
      place: [d.metadata.jurisdiction, d.metadata.state_code].filter(Boolean).join(', '),
      date: d.metadata.meeting_date ?? null,
      href: d.url,
      videoHref: d.metadata.video_id ? `https://www.youtube.com/watch?v=${d.metadata.video_id}` : null,
    })
  }
  return out
}

function decisionEvidence(rows: DecisionRow[]): StoryEvidence | null {
  const r = rows[0]
  if (!r) return null
  return {
    quote: { text: r.snippet, midStart: false },
    place: r.place,
    date: r.date,
    speaker: null,
    href: r.href,
    sourceLabel: 'Decision record',
    recordHref: r.href,
  }
}

/** One story's figure and evidence for the asked scope, widened to the state when a city has too few records. */
export function useStoryFigure(def: StoryDef, asked: Scope): StoryFigure {
  const wide = asked.city ? broader(asked) : null
  const topicQ = (s: Scope | null) => ({
    queryKey: ['lab-openai', 'topic-meetings', def.topicId, s?.stateCode ?? '', s?.city ?? ''],
    queryFn: () => fetchTopicMeetings(def.topicId!, { state: s?.stateCode ?? undefined, city: s?.city ?? undefined, limit: 10 }),
    enabled: def.kind === 'topic' && Boolean(s),
    staleTime: minutes,
    retry: 1,
  })
  const decQ = (s: Scope | null) => ({
    queryKey: ['lab-openai', 'decisions', def.query, s?.stateCode ?? '', s?.city ?? ''],
    queryFn: () => fetchDecisions(def.query!, s!),
    enabled: def.kind === 'decisions' && Boolean(s),
    staleTime: minutes,
    retry: 1,
  })
  const tAsked = useQuery(topicQ(asked))
  const dAsked = useQuery(decQ(asked))
  const askedTotal = def.kind === 'topic' ? (tAsked.data?.total ?? null) : (dAsked.data?.type_totals.decisions ?? null)
  const needWide = Boolean(wide && askedTotal != null && askedTotal < MIN_CITY_RECORDS)
  const tWide = useQuery({ ...topicQ(wide), enabled: def.kind === 'topic' && needWide })
  const dWide = useQuery({ ...decQ(wide), enabled: def.kind === 'decisions' && needWide })
  const states = useQuery({
    queryKey: ['lab-openai', 'topic-states', def.topicId],
    queryFn: () => fetchTopicStates(def.topicId!, { quotes_per_state: 1 }),
    enabled: def.kind === 'topic' && asked.level === 'national',
    staleTime: minutes,
    retry: 1,
  })
  const shown = needWide ? wide! : asked
  const q = def.kind === 'topic' ? (needWide ? tWide : tAsked) : needWide ? dWide : dAsked
  const pending = (def.kind === 'topic' ? tAsked.isPending : dAsked.isPending) || q.isPending
  const failed = q.isError || (def.kind === 'topic' ? tAsked.isError : dAsked.isError)
  let count: number | null = null
  let evidence: StoryEvidence | null = null
  if (def.kind === 'topic' && q.data && 'items' in q.data) {
    count = q.data.total
    evidence = topicEvidence(q.data.items)
  } else if (def.kind === 'decisions' && q.data && 'type_totals' in q.data) {
    count = q.data.type_totals.decisions
    evidence = decisionEvidence(decisionRows(q.data, def.query!))
  }
  return {
    def,
    shown,
    asked,
    count,
    askedCount: needWide ? askedTotal : null,
    states: asked.level === 'national' ? (states.data?.states.filter((s) => s.meetings > 0).length ?? null) : null,
    evidence,
    status: pending ? 'loading' : failed ? 'error' : 'ready',
  }
}

/** Decisions for a query, for the scope asked or its state when the city has too few, whole-word matches only. */
export function useDecisionList(query: string, asked: Scope) {
  const wide = asked.city ? broader(asked) : null
  const a = useQuery({
    queryKey: ['lab-openai', 'decisions', query, asked.stateCode ?? '', asked.city ?? ''],
    queryFn: () => fetchDecisions(query, asked),
    staleTime: minutes,
    retry: 1,
  })
  const needWide = Boolean(wide && a.data && a.data.type_totals.decisions < MIN_CITY_RECORDS)
  const w = useQuery({
    queryKey: ['lab-openai', 'decisions', query, wide?.stateCode ?? '', ''],
    queryFn: () => fetchDecisions(query, wide!),
    enabled: needWide,
    staleTime: minutes,
    retry: 1,
  })
  const res = needWide ? w : a
  return {
    shown: needWide ? wide! : asked,
    total: res.data?.type_totals.decisions ?? null,
    askedTotal: needWide ? (a.data?.type_totals.decisions ?? null) : null,
    rows: decisionRows(res.data, query),
    status: a.isPending || res.isPending ? 'loading' : res.isError ? 'error' : 'ready',
  } as const
}

// ── Upcoming meetings ───────────────────────────────────────────────────────

export interface UpcomingItem {
  upcoming_id: string
  kind: string
  date: string
  time: string | null
  jurisdiction_name: string | null
  state_code: string | null
  body_name: string | null
  title: string | null
  location: string | null
  source_url: string | null
  source_label: string | null
  matched_text: string | null
  prior_meeting_date: string | null
  prior_url: string | null
  tentative: boolean
}
interface UpcomingResponse {
  total: number
  items: UpcomingItem[]
  broader?: { state_code: string | null; label: string; total: number } | null
}

export const UPCOMING_TOPICS = [
  { slug: 'data-centers', label: 'Data centers' },
  { slug: 'license-plate-readers', label: 'Flock cameras' },
] as const

async function fetchUpcoming(slug: string, s: Scope): Promise<UpcomingResponse> {
  const params: Record<string, string> = {}
  if (s.stateCode) params.state = s.stateCode
  if (s.city) params.city = s.city
  return (await api.get<UpcomingResponse>(`/topics/${slug}/upcoming`, { params })).data
}

export interface UpcomingRow extends UpcomingItem {
  topic: string
  why: CleanQuote | null
}

async function upcomingAt(s: Scope): Promise<UpcomingRow[]> {
  const lists = await Promise.all(
    UPCOMING_TOPICS.map(async (t) => {
      const r = await fetchUpcoming(t.slug, s)
      return r.items.map((it) => {
        const why = cleanQuote(it.matched_text, 200)
        return { ...it, topic: t.label, why: why && !why.midStart ? why : null }
      })
    }),
  )
  const byMeeting = new Map<string, UpcomingRow>()
  for (const r of lists.flat()) {
    const key = [r.date, r.jurisdiction_name, r.state_code, r.body_name, r.title].join('|').toLowerCase()
    const had = byMeeting.get(key)
    if (!had) byMeeting.set(key, r)
    else if (!had.topic.includes(r.topic)) byMeeting.set(key, { ...had, topic: `${had.topic} · ${r.topic}`, why: had.why ?? r.why })
  }
  return [...byMeeting.values()].sort((a, b) => (a.date + (a.time ?? '')).localeCompare(b.date + (b.time ?? '')))
}

/** Upcoming meetings on the two topics with official sources, soonest first, widening city → state → national when empty. */
export function useUpcoming(asked: Scope) {
  return useQuery({
    queryKey: ['lab-openai', 'upcoming', asked.stateCode ?? '', asked.city ?? ''],
    queryFn: async () => {
      let s = asked
      for (;;) {
        const rows = await upcomingAt(s)
        if (rows.length > 0 || s.level === 'national') return { shown: s, rows }
        s = broader(s)
      }
    },
    staleTime: minutes,
    retry: 1,
  })
}

// ── Address search ──────────────────────────────────────────────────────────

interface NominatimHit {
  lat: string
  lon: string
  display_name: string
  address?: Record<string, string>
}

export interface FoundPlace {
  stateCode: string
  city: string | null
  county: string | null
  lat: number
  lon: number
}

/** Address or city → its state and city, from `/api/geocode/search`. The address is sent once and not kept. */
export async function geocode(q: string): Promise<FoundPlace | null> {
  const res = await api.get<NominatimHit[]>('/geocode/search', { params: { q, limit: 1 } })
  const hit = res.data?.[0]
  if (!hit?.address) return null
  const st = nominatimUsStateCode(hit.address)
  if (!st) return null
  const a = hit.address
  const city = a.city ?? a.town ?? a.village ?? a.hamlet ?? a.municipality ?? null
  return { stateCode: st, city: makeScope(st, city).city, county: a.county ?? null, lat: Number(hit.lat), lon: Number(hit.lon) }
}
