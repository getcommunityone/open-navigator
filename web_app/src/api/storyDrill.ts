// The records behind each "Who spoke up" number on the data center story (#1288). Types are generated from the FastAPI
// schema (`npm run gen:api`), so the drill-down and the API can't drift apart.
import type { components } from '../lib/api.types'
import api from '../lib/api'
import { withSpan } from '../instrumentation'

type Schemas = components['schemas']

export type DrillSpeaker = Schemas['Speaker']
export type DrillSpeakersResponse = Schemas['SpeakersResponse']
export type DrillVoteDecision = Schemas['VoteDecision']
export type DrillVoteDecisionsResponse = Schemas['VoteDecisionsResponse']
export type DrillCaptionComment = Schemas['CaptionComment']
export type DrillCaptionCommentsResponse = Schemas['CaptionCommentsResponse']
export type DrillDisagreementMeeting = Schemas['DisagreementMeeting']
export type DrillDisagreementMeetingsResponse = Schemas['DisagreementMeetingsResponse']
// #1292: the Overview's record counts (agendas, jobs claims, sites, projects) open their lists too.
export type DrillAgendaItem = Schemas['DataCenterAgendaItem']
export type DrillJobClaim = Schemas['JobClaim']
export type DrillSite = Schemas['DataCenterSite']
export type DrillProject = Schemas['DataCenterProject']
/** #1292: one quoted meeting passage behind the Overview's "meeting passages" count. */
export type DrillPassage = Schemas['DataCenterMeetingMention']

/** #1292: one meeting behind a topic story's "Who spoke" bar (`GET /api/topics/{topic}/meetings-by-reading`). */
export type DrillReadingMeeting = Schemas['ReadingMeeting']
export type DrillReadingMeetingList = Schemas['ReadingMeetingList']
export type DrillCountedMeetingList = Schemas['CountedMeetingList']
/** The four "Who spoke" bars (`TopicPositionsBreakdown`). */
export type ReadingBar = 'against' | 'for' | 'split' | 'silent'

/** The Overview counts that open a list, by their `StoryStat` key (#1292). The meetings count waits: when readings are
 *  known (#2077) its tile is the read meetings, which the per-meeting mention list does not count. */
export type RecordDrillKind = 'passages' | 'agendas' | 'claims' | 'sites' | 'projects'
export const RECORD_DRILL_KINDS: readonly RecordDrillKind[] = ['passages', 'agendas', 'claims', 'sites', 'projects']
export const isRecordDrillKind = (k: string): k is RecordDrillKind => (RECORD_DRILL_KINDS as readonly string[]).includes(k)

/** Which number was tapped. Each kind has exactly one endpoint whose total is that number. */
export type DrillKind =
  | { kind: 'speakers'; side: 'for' | 'against' | 'question' }
  | { kind: 'votes'; side: 'for' | 'against' }
  | { kind: 'comments'; filter: 'all' }
  | { kind: 'comments'; filter: 'ai' }
  | { kind: 'comments'; filter: 'company'; company: string }
  /** #1330: the meetings where officials were for it and most public speakers against. */
  | { kind: 'disagreement' }
  /** #1292: an Overview count; its endpoint's `total` is the tile. */
  | { kind: RecordDrillKind }
  /** #1292: a topic story's "Who spoke" bar. `side` and `proposition` are the reading the bars were counted with, so the
   *  endpoint's `total` is the bar's number. */
  | { kind: 'readings'; topic: string; reading: ReadingBar; side: string; proposition?: string | null }
  /** #1292: the Overview's meetings count, the caption facts' meetings for the nation or a state. */
  | { kind: 'meetings'; topic: string }

export interface DrillScope {
  stateCode?: string
  city?: string | null
  year?: number
}

/** What a topic story's "Who spoke" bars were counted with (#1292), so each bar can open its own list. */
export interface BarDrill {
  topic: string
  side: string
  proposition?: string | null
  scope: DrillScope
}

/** The list a bar opens: its reading, read with the same side and proposition as the bars. */
export const barDrill = (d: BarDrill, reading: ReadingBar): DrillKind => ({
  kind: 'readings',
  topic: d.topic,
  reading,
  side: d.side,
  proposition: d.proposition ?? null,
})

export type DrillPage =
  | { kind: 'speakers'; total: number | null; items: DrillSpeaker[]; available: boolean }
  | { kind: 'votes'; total: number | null; totalDecisions: number | null; items: DrillVoteDecision[]; available: boolean }
  | { kind: 'comments'; total: number | null; items: DrillCaptionComment[]; available: boolean; note: string }
  | { kind: 'disagreement'; total: number | null; items: DrillDisagreementMeeting[]; available: boolean }
  | { kind: 'agendas'; total: number | null; items: DrillAgendaItem[]; available: boolean }
  | { kind: 'claims'; total: number | null; items: DrillJobClaim[]; available: boolean }
  | { kind: 'sites'; total: number | null; items: DrillSite[]; available: boolean }
  | { kind: 'projects'; total: number | null; items: DrillProject[]; available: boolean }
  | { kind: 'passages'; total: number | null; items: DrillPassage[]; available: boolean }
  | { kind: 'readings'; total: number | null; items: DrillReadingMeeting[]; available: boolean }

const RECORD_PATH: Record<RecordDrillKind, string> = {
  // Ungrouped, its `total` is `counts.passages`: the same number the tile reads (#1292, #3939).
  passages: '/data-centers/meeting-mentions',
  agendas: '/data-centers/agenda-items',
  claims: '/data-centers/job-claims',
  sites: '/data-centers/sites',
  projects: '/data-centers/projects',
}

export const DRILL_PAGE_SIZE = 25

function scopeParams(scope: DrillScope): Record<string, string> {
  const q: Record<string, string> = {}
  if (scope.stateCode) q.state = scope.stateCode
  if (scope.city) q.city = scope.city
  return q
}

/** A stable key for react-query: the tapped number and the scope it is for. */
export function drillKey(d: DrillKind, scope: DrillScope): (string | number)[] {
  const what =
    d.kind === 'readings'
      ? `readings:${d.topic}:${d.reading}:${d.side}:${d.proposition ?? ''}`
      : d.kind === 'meetings'
      ? `meetings:${d.topic}`
      : d.kind === 'comments'
      ? `comments:${d.filter}:${d.filter === 'company' ? d.company : ''}`
      : 'side' in d
        ? `${d.kind}:${d.side}`
        : d.kind
  return ['story-drill', what, scope.stateCode ?? 'national', scope.city ?? '', scope.year ?? 2026]
}

/** One page of the records behind the number, newest first. */
export async function fetchDrillPage(d: DrillKind, scope: DrillScope, offset: number, limit = DRILL_PAGE_SIZE): Promise<DrillPage> {
  const q: Record<string, string> = { ...scopeParams(scope), limit: String(limit), offset: String(offset) }
  return withSpan(
    'story-drill.load',
    async (span) => {
      span.setAttribute('drill.kind', d.kind)
      span.setAttribute('drill.offset', offset)
      if (d.kind === 'speakers') {
        const res = await api.get<DrillSpeakersResponse>('/data-centers/speakers', { params: { ...q, side: d.side } })
        return { kind: 'speakers', total: res.data.total ?? null, items: res.data.items ?? [], available: res.data.available !== false }
      }
      if (d.kind === 'votes') {
        const res = await api.get<DrillVoteDecisionsResponse>('/data-centers/vote-decisions', { params: { ...q, side: d.side } })
        return {
          kind: 'votes',
          total: res.data.total_votes ?? null,
          totalDecisions: res.data.total_decisions ?? null,
          items: res.data.items ?? [],
          available: res.data.available !== false,
        }
      }
      if (d.kind === 'readings') {
        span.setAttribute('drill.reading', d.reading)
        const params: Record<string, string> = { ...q, reading: d.reading, side: d.side }
        if (d.proposition) params.proposition = d.proposition
        const res = await api.get<DrillReadingMeetingList>(`/topics/${encodeURIComponent(d.topic)}/meetings-by-reading`, { params })
        return { kind: 'readings', total: res.data.total ?? null, items: res.data.items ?? [], available: res.data.total != null }
      }
      if (d.kind === 'meetings') {
        // Listed for the nation or a state only: the tile drills nowhere under a city (#1292).
        const res = await api.get<DrillCountedMeetingList>(`/topics/${encodeURIComponent(d.topic)}/counted-meetings`, {
          params: { ...q, city: undefined },
        })
        return { kind: 'readings', total: res.data.total ?? null, items: res.data.items ?? [], available: res.data.available !== false && res.data.total != null }
      }
      if (d.kind === 'disagreement') {
        const res = await api.get<DrillDisagreementMeetingsResponse>('/data-centers/disagreement-meetings', { params: q })
        return { kind: 'disagreement', total: res.data.total ?? null, items: res.data.items ?? [], available: res.data.available !== false }
      }
      if (isRecordDrillKind(d.kind)) {
        // Sites are listed by state: the source has no city field, so the list is the state's, as the tile says (#1292).
        const params = d.kind === 'sites' ? { ...q, city: undefined } : q
        const res = await api.get<{ total?: number | null; items?: unknown[] }>(RECORD_PATH[d.kind], { params })
        // A missing table answers with a null total and no rows: shown as "not loaded", never as 0.
        return { kind: d.kind, total: res.data.total ?? null, items: res.data.items ?? [], available: res.data.total != null } as DrillPage
      }
      if (!('filter' in d)) throw new Error(`Unknown drill ${d.kind}`)
      const extra: Record<string, string> = { year: String(scope.year ?? 2026) }
      if (d.filter === 'ai') extra.ai = 'true'
      if (d.filter === 'company') extra.company = d.company
      const res = await api.get<DrillCaptionCommentsResponse>('/data-centers/comments', { params: { ...q, ...extra } })
      return {
        kind: 'comments',
        total: res.data.total ?? null,
        items: res.data.items ?? [],
        available: res.data.available !== false,
        note: res.data.note ?? '',
      }
    },
    { 'drill.scope_level': scope.city ? 'city' : scope.stateCode ? 'state' : 'national' },
  )
}

/** How many rows a page holds (the list length the sheet compares with the tile). */
export const pageRows = (p: DrillPage): number => p.items.length

/** Rows the sheet must list in all: a vote tile counts votes, so its list is decisions (totalDecisions). */
export function rowTotal(p: DrillPage): number | null {
  return p.kind === 'votes' ? p.totalDecisions : p.total
}
