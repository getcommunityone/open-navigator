// Which story screens earn a step (#1509). A screen with nothing on record, or whose only populated
// category is the clear outcome (all green: every speaker for it, every site operating, every decision
// taken up without debate), is not a progress tab. The reason is listed on the story quality report.
// A screen that is still loading, or whose request failed, stays. Overview, Recap and Your answer stay.
import type { TopicOrganizationsResponse } from '../api/topicOrganizations'
import type { TopicOutcomesResponse } from '../api/topicOutcomes'
import type { TopicLegislationResponse, TopicLocalActionsResponse, BillStatus } from '../api/topicPolicy'
import type { TopicUpcomingResponse } from '../api/topicUpcoming'
import type {
  AreaConcernsResponse,
  DataCenterDecisionsResponse,
  DataCenterPositionsResponse,
  DataCenterProjectsResponse,
  DataCenterSitesResponse,
} from '../api/dataCenters'
import { siteTotal } from '../lib/dataCenterJobs'
import { DECISIONS_NOT_LOADED, POSITIONS_NOT_LOADED, type StoryData, type StoryScreen, type StoryStatus } from './dataStory'
import { concernList, speakerCounts, statusLabel } from './stanceGame'

export type OmitKind = 'missing' | 'uniform'

export interface LeftOut {
  id: string
  eyebrow: string
  kind: OmitKind
  why: string
}

export type LoadState = 'loading' | 'error' | 'ready'

export interface Loaded<T> {
  load: LoadState
  data?: T
}

const fmt = (n: number) => n.toLocaleString('en-US')

/** The four AI-reading counts a topic's Who spoke screen is built from. */
export interface PositionSplit {
  for: number
  against: number
  split: number
  silent: number
}

const BILL_STATUSES: BillStatus[] = ['enacted', 'passed_chamber', 'pending', 'failed']

/** Status totals for the place: the chosen state's rows, otherwise the response's own national totals. */
export function billStatusTotals(
  res: Pick<TopicLegislationResponse, 'status_counts' | 'summary'> | null | undefined,
  stateCode?: string | null,
): Record<BillStatus, number> {
  const zero = (): Record<BillStatus, number> => ({ enacted: 0, passed_chamber: 0, pending: 0, failed: 0 })
  if (!res) return zero()
  if (stateCode) {
    const out = zero()
    for (const row of res.summary ?? []) {
      if (row.state_code !== stateCode) continue
      out[row.status] += row.bills ?? 0
    }
    return out
  }
  const out = zero()
  for (const status of BILL_STATUSES) out[status] = res.status_counts?.[status] ?? 0
  return out
}

export function upcomingAvailability(load: LoadState, data?: TopicUpcomingResponse | null): 'loading' | 'error' | 'ready' | 'empty' {
  if (load === 'loading') return 'loading'
  if (load === 'error') return 'error'
  if (!data || data.available === false) return 'empty'
  if ((data.total ?? 0) + (data.watching ?? 0) <= 0 && (data.pending_bills?.total ?? 0) <= 0) return 'empty'
  return 'ready'
}

export function nonprofitsAvailability(load: LoadState, data?: TopicOrganizationsResponse | null): 'loading' | 'error' | 'ready' | 'empty' {
  if (load === 'loading') return 'loading'
  if (load === 'error') return 'error'
  if (!data || data.available === false || (data.total ?? 0) <= 0) return 'empty'
  return 'ready'
}

type Bucket = 'none' | 'clear' | 'other' | 'unknown'

/** How a step's breakdown sits: only its clear label, something else, or not fully classified. */
function bucket(count: number, parts: Record<string, number | undefined> | null | undefined, clear: string): Bucket {
  if (count <= 0) return 'none'
  const entries = Object.entries(parts ?? {}).filter(([, n]) => (n ?? 0) > 0)
  const summed = entries.reduce((sum, [, n]) => sum + (n ?? 0), 0)
  if (summed < count) return 'unknown'
  if (entries.length === 1 && entries[0]![0] === clear) return 'clear'
  return 'other'
}

/**
 * What happened next. No meetings, or meetings with nothing after them, is missing (the meetings screen
 * already covers the meetings). All green only when every follow-up that exists is the clear outcome.
 * A meeting that named a bill is a link worth a step, so it stays.
 */
export function outcomesAvailability(load: LoadState, data?: TopicOutcomesResponse | null): 'loading' | 'error' | 'ready' | 'empty' | 'uniform' {
  if (load === 'loading') return 'loading'
  if (load === 'error') return 'error'
  if (!data || data.steps.meetings.available === false || data.steps.meetings.count <= 0) return 'empty'
  const s = data.steps
  if (s.public.count + s.actions.count + s.bills.count + s.linked_bills.count <= 0) return 'empty'
  if (s.linked_bills.count > 0) return 'ready'
  const publicB = bucket(s.public.count, s.public.by_lean, 'supportive')
  const actionB = bucket(s.actions.count, s.actions.by_outcome, 'advanced')
  const billB = bucket(s.bills.count, s.bills.by_status, 'enacted')
  const parts = [publicB, actionB, billB]
  if (parts.some((b) => b === 'other' || b === 'unknown')) return 'ready'
  if (parts.some((b) => b === 'clear')) return 'uniform'
  return 'ready'
}

/** Who spoke. Only "for", with no against, split or silence, is all green. Silence alone is no position. */
export function positionsAvailability(load: LoadState, counts: PositionSplit | null): 'loading' | 'error' | 'ready' | 'empty' | 'uniform' {
  if (load === 'loading') return 'loading'
  if (load === 'error') return 'error'
  if (!counts) return 'empty'
  if (counts.for > 0 && counts.against === 0 && counts.split === 0 && counts.silent === 0) return 'uniform'
  if (counts.against === 0 && counts.for === 0 && counts.split === 0) return 'empty'
  return 'ready'
}

export function billsAvailability(
  load: LoadState,
  data: TopicLegislationResponse | null | undefined,
  stateCode?: string | null,
): 'loading' | 'error' | 'ready' | 'empty' | 'uniform' {
  if (load === 'loading') return 'loading'
  if (load === 'error') return 'error'
  if (!data || data.available === false) return 'empty'
  const counts = billStatusTotals(data, stateCode)
  const total = BILL_STATUSES.reduce((sum, status) => sum + counts[status], 0)
  if (total <= 0) return 'empty'
  if (counts.enacted === total) return 'uniform'
  return 'ready'
}

export function actionsAvailability(
  load: LoadState,
  data: TopicLocalActionsResponse | null | undefined,
): 'loading' | 'error' | 'ready' | 'empty' | 'uniform' {
  if (load === 'loading') return 'loading'
  if (load === 'error') return 'error'
  if (!data || data.available === false || (data.total ?? 0) <= 0) return 'empty'
  const t = data.totals
  if (!t) return 'ready'
  if (t.advanced > 0 && t.advanced === data.total && t.blocked === 0 && t.tabled_or_deferred === 0) return 'uniform'
  return 'ready'
}

const CHART_MISSING: Record<string, string> = {
  positions: 'who spoke (no speaker or recorded vote on record)',
  sites: 'sites (none on record)',
  projects: 'proposals (none on record)',
  'job-claims': 'job claims (none on record)',
  concerns: 'concerns (none on record)',
  'meeting-mentions': 'meetings (none on record)',
  'agenda-items': 'agendas (none on record)',
  decisions: 'decisions (none on record)',
  'community-events': 'gatherings (none on record)',
}

function left(screen: StoryScreen, kind: OmitKind, why: string): LeftOut {
  return { id: screen.id, eyebrow: screen.eyebrow, kind, why }
}

/** All-green speaker or vote tally, or null when the screen still has a split (or nothing to judge). */
export function positionsUniform(res: DataCenterPositionsResponse | null | undefined): string | null {
  if (!res || res.available !== true || !res.totals) return null
  const c = speakerCounts(res)
  const tallies = res.totals.decisions_with_tally ?? 0
  const votesFor = res.totals.votes_for ?? 0
  const votesAgainst = res.totals.votes_against ?? 0
  const speakersClear = Boolean(c && c.for > 0 && c.against === 0 && c.question === 0 && c.neutral === 0)
  const votesClear = tallies > 0 && votesFor > 0 && votesAgainst === 0
  const votesSplit = tallies > 0 && votesAgainst > 0
  if (votesSplit || (c && !speakersClear)) return null
  if (speakersClear && votesClear) return `All green: every counted speaker spoke for it (${fmt(c!.for)}), and every recorded vote was for it (${fmt(votesFor)}).`
  if (speakersClear) return `All green: every counted speaker spoke for it (${fmt(c!.for)}).`
  if (!c && votesClear) return `All green: every recorded vote was for it (${fmt(votesFor)}).`
  return null
}

export function sitesUniform(res: DataCenterSitesResponse | null | undefined): string | null {
  const k = res?.counts
  if (!k || siteTotal(k) <= 0) return null
  const others = k.planned + k.under_construction + (k.cancelled ?? 0) + k.no_longer_listed + k.status_not_published
  if (k.operating > 0 && others === 0) return `All green: every site on record is operating (${fmt(k.operating)}).`
  return null
}

export function projectsUniform(res: DataCenterProjectsResponse | null | undefined): string | null {
  const items = res?.items ?? []
  const total = Math.max(res?.total ?? 0, items.length)
  if (total <= 0 || items.length < total) return null
  const labels = new Set(items.map((item) => statusLabel(item.status)))
  if (labels.size === 1 && labels.has('Operating')) return `All green: every project on record is operating (${fmt(total)}).`
  return null
}

function concernsEmpty(res: AreaConcernsResponse | null | undefined, place: string | null): boolean {
  if (!res) return true
  const rows = concernList(res, place) ?? []
  return rows.length === 0 || rows.every((row) => !(row.mention_count > 0))
}

interface PlanInput {
  screens: StoryScreen[]
  texts: { empty: boolean; failed: boolean }[]
  data: StoryData
  status: StoryStatus
  /** Place name for the concerns list, or null for the national list. */
  place: string | null
  upcoming: Loaded<TopicUpcomingResponse>
  nonprofits: Loaded<TopicOrganizationsResponse>
  outcomes: Loaded<TopicOutcomesResponse>
  timeline: Loaded<{ available: boolean; total?: number | null }>
}

export interface StoryPlan {
  keep: boolean[]
  left: LeftOut[]
  /** False while a screen that could still be left out is loading. */
  ready: boolean
}

const FRAME = new Set(['overview', 'question', 'verdict', 'next-steps'])

function panelOmit<T>(screen: StoryScreen, loaded: Loaded<T>, judge: (data: T | undefined) => OmitKind | null, why: (kind: OmitKind, data: T | undefined) => string): LeftOut | 'keep' | 'wait' {
  if (loaded.load === 'loading') return 'wait'
  if (loaded.load === 'error') return 'keep'
  const kind = judge(loaded.data)
  if (!kind) return 'keep'
  return left(screen, kind, why(kind, loaded.data))
}

/**
 * The Data Center Story's keep mask and the rows for the quality report. One decision for both,
 * so a tab the reader doesn't see is the same row the report lists.
 */
export function dataCenterStoryPlan(input: PlanInput): StoryPlan {
  const keep: boolean[] = []
  const left: LeftOut[] = []
  let ready = true
  input.screens.forEach((screen, i) => {
    const text = input.texts[i] ?? { empty: false, failed: false }
    const decision = decide(screen, text, input)
    if (decision === 'wait') {
      ready = false
      keep.push(true)
      return
    }
    if (decision === 'keep') {
      keep.push(true)
      return
    }
    keep.push(false)
    left.push(decision)
  })
  return { keep, left, ready }
}

function decide(screen: StoryScreen, text: { empty: boolean; failed: boolean }, input: PlanInput): LeftOut | 'keep' | 'wait' {
  if (FRAME.has(screen.kind)) return 'keep'
  if (screen.kind === 'upcoming') {
    return panelOmit(
      screen,
      input.upcoming,
      (data) => (upcomingAvailability('ready', data) === 'empty' ? 'missing' : null),
      () => 'Coming up (nothing on the calendar, and no open state bill).',
    )
  }
  if (screen.kind === 'nonprofits') {
    return panelOmit(
      screen,
      input.nonprofits,
      (data) => (nonprofitsAvailability('ready', data) === 'empty' ? 'missing' : null),
      () => 'Nonprofits (none tied to this topic on record).',
    )
  }
  if (screen.kind === 'outcomes') {
    return panelOmit(
      screen,
      input.outcomes,
      (data) => {
        const a = outcomesAvailability('ready', data)
        return a === 'empty' ? 'missing' : a === 'uniform' ? 'uniform' : null
      },
      (kind, data) => (kind === 'uniform' ? outcomesUniformWhy(data) : outcomesMissingWhy(data)),
    )
  }
  if (screen.kind === 'timeline') {
    if (input.timeline.load === 'loading') return 'wait'
    if (input.timeline.load === 'error') return 'keep'
    const data = input.timeline.data
    if (!data || data.available === false) return left(screen, 'missing', 'Over time (sites over time are not loaded yet).')
    if ((data.total ?? 0) === 0) return left(screen, 'missing', 'Over time (no site on record).')
    return 'keep'
  }
  if (screen.kind !== 'chart' || !screen.chart) return 'keep'
  const key = screen.chart
  const st = input.status[key] ?? 'loading'
  if (st === 'loading') return 'wait'
  if (st === 'error' || text.failed) return 'keep'
  const payload = input.data[key]
  if (key === 'positions') {
    const res = payload as DataCenterPositionsResponse | null | undefined
    if (!res || res.available !== true || !res.totals) return left(screen, 'missing', POSITIONS_NOT_LOADED)
    const why = positionsUniform(res)
    if (why) return left(screen, 'uniform', why)
  }
  if (key === 'decisions') {
    const res = payload as DataCenterDecisionsResponse | null | undefined
    if (res && res.available === false) return left(screen, 'missing', DECISIONS_NOT_LOADED)
  }
  if (key === 'sites') {
    const why = sitesUniform(payload as DataCenterSitesResponse | null | undefined)
    if (why) return left(screen, 'uniform', why)
  }
  if (key === 'projects') {
    const why = projectsUniform(payload as DataCenterProjectsResponse | null | undefined)
    if (why) return left(screen, 'uniform', why)
  }
  if (key === 'concerns' && concernsEmpty(payload as AreaConcernsResponse | null | undefined, input.place)) {
    return left(screen, 'missing', CHART_MISSING.concerns!)
  }
  if (text.empty) return left(screen, 'missing', CHART_MISSING[key] ?? `${screen.eyebrow} (nothing on record).`)
  return 'keep'
}

function outcomesMissingWhy(data: TopicOutcomesResponse | undefined): string {
  if (!data || data.steps.meetings.count <= 0) return 'What happened next (no recorded meetings).'
  return 'What happened next (nothing followed the meetings on record).'
}

function outcomesUniformWhy(data: TopicOutcomesResponse | undefined): string {
  if (!data) return 'All green: what followed was only the clear outcome.'
  const s = data.steps
  const bits: string[] = []
  if (s.public.count > 0) bits.push(`${fmt(s.public.count)} ${s.public.count === 1 ? 'meeting' : 'meetings'} where the public was supportive`)
  if (s.actions.count > 0) bits.push(`${fmt(s.actions.count)} where the body advanced it`)
  if (s.bills.count > 0) bits.push(`${fmt(s.bills.count)} enacted ${s.bills.count === 1 ? 'bill' : 'bills'}`)
  if (bits.length === 0) return 'All green: what followed was only the clear outcome.'
  return `All green: ${bits.join('; ')}.`
}
