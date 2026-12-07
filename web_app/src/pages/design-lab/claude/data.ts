import { useQuery } from '@tanstack/react-query'
import api from '../../../lib/api'
import { fetchTopicStates, type TopicMeeting } from '../../../api/topics'
import { useStoryScope } from '../../../hooks/useStoryScope'
import { nominatimUsStateCode } from '../../../utils/stateMapping'
import { cleanQuote, decisionBody, firstClean, placeName } from './text'
import { scopeOf, type LabScope } from './scope'

/** One story the lab tells. `meetings` topics read the topic APIs; `decisions` stories read decision search. */
export type LabStoryDef =
  | { id: string; kind: 'meetings'; label: string; noun: string; topicId: number; storyHref: string }
  | { id: string; kind: 'decisions'; label: string; noun: string; q: string }

export const CORE_STORIES: LabStoryDef[] = [
  { id: 'data-centers', kind: 'meetings', label: 'Data centers', noun: 'data centers', topicId: 100001, storyHref: '/stories/data-centers' },
  { id: 'license-plate-readers', kind: 'meetings', label: 'Flock cameras', noun: 'Flock and license plate cameras', topicId: 100004, storyHref: '/stories/license-plate-readers' },
  { id: 'taxes', kind: 'decisions', label: 'Local taxes', noun: 'property tax', q: 'property tax' },
  { id: 'healthcare', kind: 'decisions', label: 'Healthcare', noun: 'healthcare', q: 'healthcare' },
]

export interface LabQuote {
  /** Verbatim, cleaned, with `<mark>` around the matched words (render with `Marked`). */
  html: string
  place: string
  stateCode: string | null
  date: string | null
  speaker: string | null
  role: string | null
  /** The record: a recording, a decision page. */
  href: string | null
  hrefLabel: string
  internal: boolean
}

export interface LabStory {
  def: LabStoryDef
  status: 'loading' | 'ready' | 'error'
  count: number | null
  /** "local meetings mentioned data centers" — reads after the number. */
  countLabel: string
  /** The count is a floor: the source matched more records than it returned. */
  atLeast: boolean
  /** The scope the count and quote are for. */
  shown: LabScope
  /** Why `shown` is wider than the page's scope, or null. */
  widened: string | null
  quote: LabQuote | null
  /** Where the story continues. */
  href: string
}

const STALE = 5 * 60_000

/** A speaker is named only in the "First L." form; a bare first name or anything else is left unnamed. */
const FIRST_L = /^[A-Z][a-zA-Z'’-]+ [A-Z]\.$/

function meetingQuote(m: TopicMeeting, html: string): LabQuote {
  const speaker = m.speaker_display_name && FIRST_L.test(m.speaker_display_name.trim()) ? m.speaker_display_name.trim() : null
  return {
    html,
    place: [placeName(m.jurisdiction_name ?? m.city), m.state_code].filter(Boolean).join(', '),
    stateCode: m.state_code,
    date: m.date,
    speaker,
    role: speaker ? (m.speaker_role ?? null) : null,
    href: m.video_url,
    hrefLabel: 'Watch the meeting',
    internal: false,
  }
}

/** Newest first, so the quote is the freshest clean one. */
const newestFirst = (a: TopicMeeting, b: TopicMeeting) => (b.date ?? '').localeCompare(a.date ?? '')

/** A topic story (data centers, Flock cameras, …): its meetings and a clean passage for the scope the record supports. */
export function useMeetingStory(def: Extract<LabStoryDef, { kind: 'meetings' }>, scope: LabScope): LabStory {
  // The live site's rule (#1285): a city with too few meetings steps up to its state, a state to the nation.
  const placeScope = useStoryScope(def.id, def.noun, scope.stateCode, scope.city)
  const eff = placeScope.effective
  const shown = scopeOf(eff.stateCode ?? null, eff.city ?? null)
  const states = useQuery({
    queryKey: ['lab-claude', 'topic-states', def.topicId, shown.stateCode ?? ''],
    // The API allows at most 6 quotes per state.
    queryFn: () => fetchTopicStates(def.topicId, shown.stateCode ? { state: shown.stateCode, quotes_per_state: 6 } : { quotes_per_state: 2 }),
    staleTime: STALE,
    retry: 1,
    enabled: placeScope.settled || !scope.stateCode,
  })
  const pending = (!placeScope.settled && Boolean(scope.stateCode)) || states.isPending
  let count: number | null = null
  if (shown.level === 'city') count = placeScope.resolved.meetings
  else if (states.data) count = shown.stateCode ? (states.data.states.find((s) => s.state_code === shown.stateCode)?.meetings ?? 0) : states.data.total_meetings
  let pool = [...(states.data?.newest ?? [])].sort(newestFirst)
  if (shown.level === 'city' && shown.city) {
    const c = shown.city.toLowerCase()
    pool = pool.filter((m) => placeName(m.jurisdiction_name ?? m.city).toLowerCase().startsWith(c))
  }
  const clean = firstClean(pool, (m) => m.excerpt)
  const q = new URLSearchParams()
  if (shown.stateCode) q.set('state', shown.stateCode)
  if (shown.city) q.set('city', shown.city)
  return {
    def,
    status: states.isError ? 'error' : pending ? 'loading' : 'ready',
    count,
    atLeast: false,
    countLabel: `local ${count === 1 ? 'meeting' : 'meetings'} mentioned ${def.noun.toLowerCase().startsWith('flock') ? 'Flock or license plate cameras' : def.noun}`,
    shown,
    widened: shown.level !== scope.level ? (placeScope.resolved.short ?? `Counted for ${shown.label === 'National' ? 'the whole country' : `all of ${shown.label}`}`) : null,
    quote: clean ? meetingQuote(clean.item, clean.quote) : null,
    href: `${def.storyHref}${q.toString() ? `?${q}` : ''}`,
  }
}

interface SearchDecision {
  title: string
  description: string | null
  url: string
  metadata: { jurisdiction?: string | null; state_code?: string | null; meeting_date?: string | null; meeting_name?: string | null; city?: string | null }
}
interface DecisionSearch {
  /** Decisions whose own words contain the phrase, among those the search returned. */
  total: number
  /** The search matched more decisions than it returned, so `total` is a floor. */
  atLeast: boolean
  items: SearchDecision[]
  shown: LabScope
}

const SEARCH_LIMIT = 100
const stripMarks = (s: string) => s.replace(/<\/?mark>/g, '')

/** The search matches the words anywhere ("Property Group … tax incentive"); keep decisions that say the phrase itself. */
function saysPhrase(d: SearchDecision, q: string): boolean {
  const words = q.trim().split(/\s+/).map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'))
  const re = new RegExp(`\\b${words.join('\\s+')}(?:e?s)?\\b`, 'i')
  return re.test(stripMarks(`${d.title} ${d.description ?? ''}`))
}

async function searchDecisions(q: string, scope: LabScope): Promise<DecisionSearch> {
  const tries: LabScope[] = [scope]
  if (scope.level === 'city') tries.push(scopeOf(scope.stateCode, null))
  if (scope.level !== 'national') tries.push(scopeOf(null, null))
  let last: DecisionSearch | null = null
  for (const s of tries) {
    const params: Record<string, string> = { q, types: 'decisions', limit: String(SEARCH_LIMIT) }
    if (s.stateCode) params.state = s.stateCode
    if (s.city) params.city = s.city
    const res = await api.get<{ type_totals: { decisions: number }; results: { decisions: SearchDecision[] } }>('/search/', { params })
    const all = res.data.results?.decisions ?? []
    const items = all.filter((d) => saysPhrase(d, q))
    last = { total: items.length, atLeast: (res.data.type_totals?.decisions ?? 0) > all.length, items, shown: s }
    if (last.total > 0) return last
  }
  return last!
}

/** A decisions story (taxes, healthcare): local decisions whose record matches the words, widened only when the place has none. */
export function useDecisionStory(def: Extract<LabStoryDef, { kind: 'decisions' }>, scope: LabScope): LabStory {
  const res = useQuery({
    queryKey: ['lab-claude', 'decisions', def.q, scope.stateCode ?? '', scope.city ?? ''],
    queryFn: () => searchDecisions(def.q, scope),
    staleTime: STALE,
    retry: 1,
  })
  const shown = res.data?.shown ?? scope
  const clean = firstClean(res.data?.items ?? [], (d) => decisionBody(d.title, d.description), { startsClean: true, allowGap: true, terms: [def.q] })
  const d = clean?.item
  const count = res.data?.total ?? null
  const q = new URLSearchParams({ q: def.q, types: 'decisions' })
  if (shown.stateCode) q.set('state', shown.stateCode)
  if (shown.city) q.set('city', shown.city)
  return {
    def,
    status: res.isError ? 'error' : res.isPending ? 'loading' : 'ready',
    count,
    atLeast: res.data?.atLeast ?? false,
    countLabel: `local ${count === 1 ? 'decision mentions' : 'decisions mention'} “${def.q}”`,
    shown,
    widened: res.data && shown.level !== scope.level ? `No ${scope.place} decisions mention “${def.q}” yet, so this counts ${shown.level === 'national' ? 'the whole country' : `all of ${shown.label}`}` : null,
    quote:
      clean && d
        ? {
            html: clean.quote,
            place: [placeName(d.metadata.jurisdiction ?? d.metadata.city), d.metadata.state_code].filter(Boolean).join(', '),
            stateCode: d.metadata.state_code ?? null,
            date: d.metadata.meeting_date ?? null,
            speaker: null,
            role: null,
            href: d.url,
            hrefLabel: 'Read the decision',
            internal: true,
          }
        : null,
    href: `/search?${q}`,
  }
}

export interface UpcomingItem {
  upcoming_id: string
  kind: string
  date: string
  time: string | null
  jurisdiction_name: string | null
  state_code: string | null
  body_name: string | null
  title: string | null
  source_url: string | null
  source_label: string | null
  matched_text: string | null
  tentative: boolean
  topics: string[]
}
interface UpcomingResponse {
  total: number
  items: Omit<UpcomingItem, 'topics'>[]
  broader?: { state_code: string | null; label: string; total: number } | null
}

export const UPCOMING_TOPICS: { slug: string; label: string }[] = [
  { slug: 'data-centers', label: 'Data centers' },
  { slug: 'license-plate-readers', label: 'Flock cameras' },
]

/** Upcoming meetings on the tracked topics, soonest first, for the scope asked or the nearest wider scope that has some. */
export function useUpcoming(scope: LabScope) {
  return useQuery({
    queryKey: ['lab-claude', 'upcoming', scope.stateCode ?? '', scope.city ?? ''],
    staleTime: STALE,
    retry: 1,
    queryFn: async () => {
      const tries: LabScope[] = [scope]
      if (scope.level === 'city') tries.push(scopeOf(scope.stateCode, null))
      if (scope.level !== 'national') tries.push(scopeOf(null, null))
      const today = new Date().toISOString().slice(0, 10)
      for (const s of tries) {
        const params: Record<string, string> = {}
        if (s.stateCode) params.state = s.stateCode
        if (s.city) params.city = s.city
        const all = await Promise.all(
          UPCOMING_TOPICS.map((t) =>
            api.get<UpcomingResponse>(`/topics/${t.slug}/upcoming`, { params }).then((r) => (r.data.items ?? []).map((i) => ({ ...i, topic: t.label }))),
          ),
        )
        // One meeting listed under both topics is one row with both tags.
        const byMeeting = new Map<string, UpcomingItem>()
        for (const i of all.flat()) {
          if (!i.date || i.date < today || !i.source_url) continue
          const key = [i.date, i.jurisdiction_name, i.state_code, i.title].join('|').toLowerCase()
          const seen = byMeeting.get(key)
          if (seen) {
            if (!seen.topics.includes(i.topic)) seen.topics.push(i.topic)
            seen.matched_text ??= i.matched_text
          } else byMeeting.set(key, { ...i, topics: [i.topic] })
        }
        const items = [...byMeeting.values()].sort((a, b) => a.date.localeCompare(b.date) || (a.jurisdiction_name ?? '').localeCompare(b.jurisdiction_name ?? ''))
        if (items.length) return { items, shown: s }
      }
      return { items: [] as UpcomingItem[], shown: scopeOf(null, null) }
    },
  })
}

/** The upcoming meeting's matched words, cleaned, or null. */
export const upcomingQuote = (i: UpcomingItem) => cleanQuote(i.matched_text, { maxChars: 200 })

export interface GeocodeHit {
  stateCode: string
  city: string | null
  county: string | null
  lat: number
  lon: number
}

/** Address or city → place, through the site's own geocode proxy. The text is sent once and kept nowhere. */
export async function geocode(q: string): Promise<GeocodeHit | null> {
  const res = await api.get<Array<{ lat: string; lon: string; address?: Record<string, string> }>>('/geocode/search', { params: { q, limit: 1 } })
  const hit = res.data?.[0]
  if (!hit) return null
  const code = nominatimUsStateCode(hit.address)
  if (!code) return null
  const a = hit.address ?? {}
  return {
    stateCode: code,
    city: a.city ?? a.town ?? a.village ?? a.hamlet ?? a.municipality ?? null,
    county: a.county ?? null,
    lat: Number(hit.lat),
    lon: Number(hit.lon),
  }
}
