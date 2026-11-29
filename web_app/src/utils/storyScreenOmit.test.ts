import { describe, expect, it } from 'vitest'
import type { TopicOutcomesResponse } from '../api/topicOutcomes'
import type { DataCenterPositionsResponse, DataCenterSitesResponse } from '../api/dataCenters'
import { DATA_CENTER_STORY } from './dataStory'
import {
  actionsAvailability,
  billsAvailability,
  dataCenterStoryPlan,
  positionsAvailability,
  type Loaded,
  type StoryPlan,
} from './storyScreenOmit'

const ready = <T>(data?: T): Loaded<T> => ({ load: 'ready', data })

function outcomes(steps: Partial<TopicOutcomesResponse['steps']>): TopicOutcomesResponse {
  const bare = (count: number) => ({ available: true, count, examples: [] })
  return {
    topic: 'data-centers',
    state_code: null,
    state: null,
    city: null,
    steps: {
      meetings: bare(4),
      public: { ...bare(0), read: 0, silent: 0, by_lean: {} },
      actions: { ...bare(0), by_outcome: {} },
      bills: { ...bare(0), by_status: {} },
      linked_bills: { ...bare(0), bills: 0, by_method: {} },
      next: { ...bare(0), upcoming: 0, pending_bills: 0 },
      ...steps,
    },
  }
}

function positions(partial: Partial<NonNullable<DataCenterPositionsResponse['totals']>> & { available?: boolean }): DataCenterPositionsResponse {
  return {
    available: partial.available ?? true,
    totals: {
      speakers_for: partial.speakers_for ?? null,
      speakers_against: partial.speakers_against ?? null,
      speakers_question: partial.speakers_question ?? null,
      speakers_neutral: partial.speakers_neutral ?? 0,
      votes_for: partial.votes_for ?? null,
      votes_against: partial.votes_against ?? null,
      decisions_with_tally: partial.decisions_with_tally ?? 0,
    },
  } as DataCenterPositionsResponse
}

function plan(over: {
  texts?: { empty: boolean; failed: boolean }[]
  data?: StoryPlan extends never ? never : Record<string, unknown>
  status?: Record<string, 'loading' | 'error' | 'ready'>
  upcoming?: Loaded<unknown>
  nonprofits?: Loaded<unknown>
  outcomes?: Loaded<TopicOutcomesResponse>
  timeline?: Loaded<{ available: boolean; total?: number | null }>
} = {}) {
  const screens = DATA_CENTER_STORY
  const texts = over.texts ?? screens.map(() => ({ empty: false, failed: false }))
  const status = Object.fromEntries(screens.flatMap((s) => (s.chart ? [[s.chart, 'ready']] : [])))
  return dataCenterStoryPlan({
    screens,
    texts,
    data: (over.data ?? {}) as never,
    status: { ...status, ...over.status },
    place: null,
    upcoming: (over.upcoming ?? ready({ available: true, total: 2, pending_bills: { total: 0 } })) as Loaded<never>,
    nonprofits: (over.nonprofits ?? ready({ available: true, total: 3 })) as Loaded<never>,
    outcomes: over.outcomes ?? ready(outcomes({ public: { available: true, count: 2, examples: [], read: 2, silent: 0, by_lean: { opposed: 2 } } })),
    timeline: over.timeline ?? ready({ available: true, total: 4 }),
  })
}

const ids = (result: { left: { id: string }[] }) => result.left.map((row) => row.id)

describe('dataCenterStoryPlan (#1509)', () => {
  it('leaves out an empty Coming up screen and keeps Overview', () => {
    const result = plan({ upcoming: ready({ available: true, total: 0, pending_bills: { total: 0 } }) })
    expect(ids(result)).toContain('upcoming')
    expect(result.left.find((row) => row.id === 'upcoming')?.kind).toBe('missing')
    expect(result.keep[0]).toBe(true)
    expect(result.ready).toBe(true)
  })

  it('leaves out all-operating sites and keeps a site that is still planned', () => {
    const counts = { planned: 0, under_construction: 0, operating: 12, cancelled: 0, no_longer_listed: 0, status_not_published: 0 }
    const allOperating = plan({ data: { sites: { counts } as DataCenterSitesResponse } })
    expect(allOperating.left.find((row) => row.id === 'sites')).toMatchObject({ kind: 'uniform' })
    expect(allOperating.left.find((row) => row.id === 'sites')?.why).toContain('12')

    const mixed = plan({ data: { sites: { counts: { ...counts, planned: 2 } } as DataCenterSitesResponse } })
    expect(ids(mixed)).not.toContain('sites')
  })

  it('leaves out speakers who were all for it, and keeps speakers who were against it', () => {
    const allFor = plan({
      data: { positions: positions({ speakers_for: 6, speakers_against: 0, speakers_question: 0, speakers_neutral: 0 }) },
    })
    expect(allFor.left.find((row) => row.id === 'voices')).toMatchObject({ kind: 'uniform' })

    const against = plan({
      data: { positions: positions({ speakers_for: 1, speakers_against: 5, speakers_question: 0 }) },
    })
    expect(ids(against)).not.toContain('voices')
  })

  it('leaves out decisions that are not loaded, and keeps decisions that were not debated', () => {
    const missing = plan({ data: { decisions: { available: false, counts: {}, items: [] } } })
    expect(missing.left.find((row) => row.id === 'decisions')?.kind).toBe('missing')

    // Taken up without debate includes denials, so that screen stays.
    const quiet = plan({ data: { decisions: { available: true, counts: { contested: 0, uncontested: 4 }, items: [] } } })
    expect(ids(quiet)).not.toContain('decisions')
  })

  it('keeps a screen while it loads, and a screen whose request failed', () => {
    const loading = plan({ status: { sites: 'loading' } })
    expect(loading.ready).toBe(false)
    expect(ids(loading)).not.toContain('sites')
    expect(loading.keep[DATA_CENTER_STORY.findIndex((s) => s.id === 'sites')]).toBe(true)

    const failed = plan({ texts: DATA_CENTER_STORY.map((s) => ({ empty: false, failed: s.id === 'jobs' })) })
    expect(ids(failed)).not.toContain('jobs')
    expect(failed.keep[DATA_CENTER_STORY.findIndex((s) => s.id === 'jobs')]).toBe(true)
  })

  it('leaves out a chain with nothing after the meetings, and an all-supportive one', () => {
    const none = plan({ outcomes: ready(outcomes({})) })
    expect(none.left.find((row) => row.id === 'outcomes')?.kind).toBe('missing')

    const clear = plan({
      outcomes: ready(outcomes({ public: { available: true, count: 3, examples: [], read: 3, silent: 0, by_lean: { supportive: 3 } } })),
    })
    expect(clear.left.find((row) => row.id === 'outcomes')).toMatchObject({ kind: 'uniform' })
    expect(clear.left.find((row) => row.id === 'outcomes')?.why).toContain('3')
  })
})

describe('topic screen signals (#1509)', () => {
  it('treats an all-for reading as all green and silence as missing', () => {
    expect(positionsAvailability('ready', { for: 4, against: 0, split: 0, silent: 0 })).toBe('uniform')
    expect(positionsAvailability('ready', { for: 0, against: 4, split: 0, silent: 0 })).toBe('ready')
    expect(positionsAvailability('ready', { for: 0, against: 0, split: 0, silent: 3 })).toBe('empty')
    expect(positionsAvailability('loading', null)).toBe('loading')
  })

  it('treats every bill enacted, and every vote advanced, as all green', () => {
    const bills = { available: true, total_bills: 2, status_counts: { enacted: 2 }, summary: [] } as never
    expect(billsAvailability('ready', bills, null)).toBe('uniform')
    const open = { available: true, total_bills: 2, status_counts: { enacted: 1, pending: 1 }, summary: [] } as never
    expect(billsAvailability('ready', open, null)).toBe('ready')
    const actions = { available: true, total: 3, totals: { advanced: 3, blocked: 0, tabled_or_deferred: 0 } } as never
    expect(actionsAvailability('ready', actions)).toBe('uniform')
    const blocked = { available: true, total: 3, totals: { advanced: 1, blocked: 2, tabled_or_deferred: 0 } } as never
    expect(actionsAvailability('ready', blocked)).toBe('ready')
  })
})
