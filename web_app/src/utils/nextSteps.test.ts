import { describe, expect, it } from 'vitest'
import { allGovernmentsLabel, governmentMeetingsHref, governmentsHref, governmentsList, governmentsLine, nextStepsPlan, noMeetingsLine } from './nextSteps'
import { DATA_CENTER_STORY } from './dataStory'
import { TOPIC_STORY_SCREENS, planTopicScreens } from './topicStoryScreens'
import { dataCenterStoryPlan } from './storyScreenOmit'

const up = (n: number) => ({ load: 'ready' as const, data: { available: true, total: n, items: Array.from({ length: n }, () => ({})) } as never })
const np = (n: number) => ({ load: 'ready' as const, data: { available: true, total: n, items: Array.from({ length: n }, () => ({})) } as never })
const cov = (g: number | null, available = true) => ({ load: 'ready' as const, data: { available, governments: g, meetings: g == null ? null : g * 10, states: 1, scope: {} } as never })

describe('nextStepsPlan (#1692)', () => {
  it('upcoming present: lists them and hides the governments section', () => {
    const p = nextStepsPlan({ upcoming: up(2), nonprofits: np(1), coverage: cov(5) })
    expect(p).toEqual({ meetings: 'list', governments: 'hidden', nonprofits: 'list' })
  })
  it('none upcoming but recorded governments: the governments count shows', () => {
    const p = nextStepsPlan({ upcoming: up(0), nonprofits: np(0), coverage: cov(29) })
    expect(p).toEqual({ meetings: 'none', governments: 'count', nonprofits: 'none' })
    expect(governmentsLine(p.governments, cov(29).data, 'Texas')).toContain('29 Texas local governments')
  })
  it('no recordings at all: says so and that many governments are not in yet', () => {
    const p = nextStepsPlan({ upcoming: up(0), nonprofits: np(0), coverage: cov(0) })
    expect(p.governments).toBe('none')
    const line = governmentsLine(p.governments, cov(0).data, 'Texas')!
    expect(line).toContain('No Texas local government')
    expect(line).toContain("aren't in our recordings yet")
  })
  it('an unreadable coverage invents no count', () => {
    expect(nextStepsPlan({ upcoming: up(0), nonprofits: np(0), coverage: cov(null, false) }).governments).toBe('unavailable')
    expect(nextStepsPlan({ upcoming: up(0), nonprofits: np(0), coverage: { load: 'error' } }).governments).toBe('unavailable')
    expect(governmentsLine('unavailable', null, 'Texas')).toBeNull()
  })
  it('loading holds the sections', () => {
    const p = nextStepsPlan({ upcoming: { load: 'loading' }, nonprofits: { load: 'loading' }, coverage: { load: 'loading' } })
    expect(p).toEqual({ meetings: 'loading', governments: 'loading', nonprofits: 'loading' })
  })
  it('words and links', () => {
    expect(noMeetingsLine('National')).not.toContain('National')
    expect(governmentsHref('TX', 'Austin')).toBe('/jurisdictions?state=TX&city=Austin')
    expect(governmentsHref()).toBe('/jurisdictions')
  })
})

describe('the next-steps screen is in both story lists and never dropped (#1692)', () => {
  it('data center story: before verdict', () => {
    const ids = DATA_CENTER_STORY.map((s) => s.id)
    expect(ids.indexOf('next-steps')).toBeGreaterThan(-1)
    expect(ids.indexOf('next-steps')).toBe(ids.indexOf('verdict') - 1)
    const empty = { load: 'ready' as const, data: { available: false, total: 0 } as never }
    const plan = dataCenterStoryPlan({
      screens: DATA_CENTER_STORY,
      texts: DATA_CENTER_STORY.map(() => ({ headline: '', context: '', empty: true, failed: false })),
      data: {} as never,
      status: {} as never,
      place: 'Texas',
      upcoming: empty,
      nonprofits: empty,
      outcomes: { load: 'ready' as const },
      timeline: empty,
    })
    expect(plan.keep[ids.indexOf('next-steps')]).toBe(true)
  })
  it('topic stories: before the recap, kept with every other screen empty', () => {
    const ids = TOPIC_STORY_SCREENS.map((s) => s.id)
    expect(ids.indexOf('next-steps')).toBe(ids.indexOf('recap') - 1)
    const all = Object.fromEntries(ids.map((id) => [id, 'empty' as const]))
    expect(planTopicScreens(all).screens.map((s) => s.id)).toContain('next-steps')
  })
})

describe('governments list (#1916)', () => {
  const data = { available: true, governments: 97, meetings: 4909, states: 1, scope: {}, governments_top: [{ jurisdiction_id: 'j 1', name: 'Austin', meetings: 40, last_meeting_year: '2026' }, { jurisdiction_id: 'j2', name: 'Waco', meetings: 1, last_meeting_year: null }] } as never
  it('links each government to its meetings page and keeps the API order', () => {
    const l = governmentsList(data)
    expect(l.map((g) => g.name)).toEqual(['Austin', 'Waco'])
    expect(l[0].href).toBe('/jurisdiction/j%201/meetings')
    expect(governmentMeetingsHref('j2')).toBe('/jurisdiction/j2/meetings')
    expect(l[1].last).toBeNull()
  })
  it('invents nothing when the list is missing', () => {
    expect(governmentsList(null)).toEqual([])
    expect(governmentsList({ available: true, governments: 3 } as never)).toEqual([])
  })
  it('labels the all-governments link with the real count', () => {
    expect(allGovernmentsLabel(data)).toBe('All 97 governments →')
    expect(allGovernmentsLabel(null)).toBe('Find the governments we record →')
  })
})
