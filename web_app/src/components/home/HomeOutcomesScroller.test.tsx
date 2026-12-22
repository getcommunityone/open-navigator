import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import HomeOutcomesScroller, { HomeKpiRows } from './HomeOutcomesScroller'
import { setHoverPlace } from './homePlaceHover'

// #2484: the strip's ballot measure, news and location cards. Each read is seeded in the query cache (or put in its error
// state, or left unseeded for "Loading..."), so the markup is exactly what that state draws.
const upcomingData = vi.hoisted(() => ({ current: { available: true, total: 1, pending_bills: { total: 2 }, state: 'Alabama' } as Record<string, unknown> }))
vi.mock('../../hooks/useTopicUpcoming', () => ({ useTopicUpcoming: () => ({ isPending: false, isError: false, data: upcomingData.current, refetch: vi.fn() }) }))
const outcomesData = vi.hoisted(() => ({ current: { steps: { actions: { available: true, count: 4 } } } as Record<string, unknown> }))
vi.mock('../../hooks/useTopicOutcomes', () => ({ useTopicOutcomes: () => ({ isPending: false, isError: false, data: outcomesData.current, refetch: vi.fn() }) }))
vi.mock('../../utils/topicUpcoming', () => ({ upcomingCardLine: () => 'upcoming line' }))

const FAIL = Symbol('fail')

interface P { topic: string; stateCode: string | null; city?: string | null; label: string; dc?: boolean; seed?: { news?: unknown; ballot?: unknown; cameras?: unknown; sites?: unknown } }

function strip(p: P): Record<string, { num: string; line: string; tag: string; href: string | null }> {
  const qc = new QueryClient({ defaultOptions: { queries: { retryOnMount: false } } })
  const st = p.stateCode ?? ''
  const city = p.dc === false ? '' : (p.stateCode && p.city) || ''
  const put = (key: unknown[], v: unknown) => {
    if (v === undefined) return
    if (v === FAIL) qc.getQueryCache().build(qc, { queryKey: key }).setState({ status: 'error', error: new Error('x'), fetchStatus: 'idle', data: undefined })
    else qc.setQueryData(key, v)
  }
  const s = p.seed ?? {}
  put(['news', p.topic, st, city, 5], s.news)
  put(['topic-ballot-measures', p.topic, st], s.ballot)
  put(['alpr-camera-states'], s.cameras)
  put(['data-center-sites-count', st], s.sites)
  const html = renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <HomeOutcomesScroller topic={p.topic} subject="data centers" stateCode={p.stateCode} city={p.city ?? null} label={p.label} dataCenterStory={p.dc ?? true} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
  const out: Record<string, { num: string; line: string; tag: string; href: string | null }> = {}
  for (const m of html.matchAll(/<(a|button|div) ([^>]*)><span class="home-outcome-eyebrow">([^<]*)<\/span><span class="home-outcome-num"[^>]*>([^<]*)<\/span><span class="home-outcome-line">([^<]*)<\/span>/g)) {
    out[m[3]] = { num: m[4], line: m[5].replace(/&#x27;/g, "'"), tag: m[1], href: /href="([^"]*)"/.exec(m[2])?.[1]?.replace(/&amp;/g, '&') ?? null }
  }
  return out
}

const LOAD_ERR = 'Could not be loaded right now. Try again below.'

const counts = { passed: 2, failed: 0, upcoming: 1, result_not_loaded: 0 }
const ballot = (total: number, c = counts) => ({ available: true, total, counts: c, state: 'Alabama', states_with_measures: 1, measures: [] })
const AL = { topic: 'data-centers', stateCode: 'AL', label: 'Alabama' }

describe('the strip order', () => {
  it('lists the cards in order, with Locations only for a topic with a location source', () => {
    // #3134 (owner): no Meetings row; what happens next is what's coming, and the meeting count is at the top of the panel.
    expect(Object.keys(strip({ ...AL }))).toEqual(['Coming up', 'State bills pending', 'Ballot measures ahead', 'Votes', 'State bills passed \u00b7 failed', 'Past ballot measures', 'News', 'Data center sites'])
    expect(Object.keys(strip({ topic: 'fluoride', stateCode: 'AL', label: 'Alabama', dc: false }))).toEqual(['Coming up', 'State bills pending', 'Ballot measures ahead', 'Votes', 'State bills passed \u00b7 failed', 'Past ballot measures', 'News'])
    expect(Object.keys(strip({ topic: 'license-plate-readers', stateCode: 'AL', label: 'Alabama', dc: false })).pop()).toBe('Cameras')
  })
})

describe('Ballot measures card', () => {
  it('shows the real total and the status line', () => {
    const c = strip({ ...AL, seed: { ballot: ballot(3) } })['Ballot measures ahead']
    expect(c.num).toBe('1')
    expect(c.line).toBe('1 on the ballot next.')
  })
  it('says so when there are none', () => {
    const c = strip({ ...AL, seed: { ballot: ballot(0, { passed: 0, failed: 0, upcoming: 0, result_not_loaded: 0 }) } })['Ballot measures ahead']
    expect(c.num).toBe('0')
    expect(c.line).toBe('No statewide measures on data centers in Alabama.')
  })
  it('says it could not load; before it answers it says nothing, and never "—" (#3687)', () => {
    expect(strip({ ...AL, seed: { ballot: FAIL } })['Ballot measures ahead'].line).toBe(LOAD_ERR)
    expect(strip({ ...AL })['Ballot measures ahead']).toMatchObject({ num: '', line: '' })
  })
  it('at national scope says measures are by state, with no dash (release review 2026-12-18)', () => {
    const s = strip({ topic: 'data-centers', stateCode: null, label: 'National' })
    for (const k of ['Ballot measures ahead', 'Past ballot measures']) {
      expect(s[k].num).toBe('')
      expect(s[k].line).toMatch(/^Statewide measures are by state/)
    }
  })
  it('a state where ballot measures are not published yet says they are not tracked', () => {
    const s = strip({ ...AL, seed: { ballot: { available: false, total: 0, state: 'Alabama', states_with_measures: 0, measures: [] } } })
    expect(s['Ballot measures ahead'].line).toBe('Not tracked for this topic yet.')
    expect(s['Past ballot measures'].line).toBe('Not tracked for this topic yet.')
  })
})

describe('News card', () => {
  const items = [
    { news_story_id: 'a', news_item_id: 'a', title: 't', title_marked: 't', url: 'u', publisher: 'Old Paper', story_at: '2026-11-01T00:00:00Z', state_code: 'AL' },
    { news_story_id: 'b', news_item_id: 'b', title: 't', title_marked: 't', url: 'u', publisher: 'New Paper', story_at: '2026-12-03T00:00:00Z', state_code: 'AL' },
  ]
  it('shows the API total, not the list length, and the newest story', () => {
    const c = strip({ ...AL, seed: { news: { total: 12, items, checked_through: null } } }).News
    expect(c.num).toBe('12')
    expect(c.line).toBe('Newest: New Paper · Dec 3, 2026')
  })
  it('marks a pasted story\'s counted-back date as about (#3199)', () => {
    const pasted = [{ ...items[1], news_item_id: null, url_kind: 'search', story_at_precision: 'about' }]
    const c = strip({ ...AL, seed: { news: { total: 1, items: pasted, checked_through: null } } }).News
    expect(c.line).toBe('Newest: New Paper · about Dec 3, 2026')
  })
  it('says so when there are none', () => {
    const c = strip({ ...AL, seed: { news: { total: 0, items: [], checked_through: null } } }).News
    expect(c.num).toBe('0')
    expect(c.line).toBe('No news stories on data centers for Alabama yet.')
  })
  it('says a topic news is not tagged for is not tracked yet, with no 0 (#2674)', () => {
    const c = strip({ ...AL, seed: { news: { total: 0, items: [], checked_through: null, topic_tracked: false } } }).News
    expect(c.num).toBe('\u2014')
    expect(c.line).toBe('Not tracked for this topic yet.')
  })
  it('keeps the 0 when the topic is tracked but this place has no story (#2674)', () => {
    const c = strip({ ...AL, seed: { news: { total: 0, items: [], checked_through: null, topic_tracked: true } } }).News
    expect(c.num).toBe('0')
    expect(c.line).toBe('No news stories on data centers for Alabama yet.')
  })
  it('says it could not load', () => {
    expect(strip({ ...AL, seed: { news: FAIL } }).News.line).toBe(LOAD_ERR)
  })
})

describe('Locations card: data center sites', () => {
  const site = (scope: object, c: object) => ({ scope, counts: c, items: [] })
  it('counts the nation without cancelled or dropped sites', () => {
    const c = strip({ topic: 'data-centers', stateCode: null, label: 'National', seed: { sites: site({ level: 'national' }, { planned: 10, under_construction: 5, operating: 100, cancelled: 7, no_longer_listed: 9 }) } })['Data center sites']
    expect(c.num).toBe('115')
    expect(c.line).toBe('Listed data center sites across the country.')
  })
  it('names the state when a city is in scope and gives no city number', () => {
    const c = strip({ ...AL, city: 'Tuscaloosa', label: 'Tuscaloosa, AL', seed: { sites: site({ level: 'state', state: 'Alabama', state_code: 'AL' }, { operating: 4 }) } })['Data center sites']
    expect(c.num).toBe('4')
    expect(c.line).toBe('Listed data center sites in Alabama. No count by city yet.')
  })
  it('says so when the state has none', () => {
    const c = strip({ ...AL, seed: { sites: site({ level: 'state', state: 'Alabama', state_code: 'AL' }, {}) } })['Data center sites']
    expect(c.num).toBe('0')
    expect(c.line).toBe('No listed data center sites in Alabama.')
  })
  it('says it could not load', () => {
    expect(strip({ ...AL, seed: { sites: FAIL } })['Data center sites'].line).toBe(LOAD_ERR)
  })
})

describe('Locations card: cameras', () => {
  const states = { available: true, total: 900, states: [{ state_code: 'AL', state: 'Alabama', cameras: 120 }] }
  const LPR = { topic: 'license-plate-readers', label: 'Alabama', dc: false }
  it('counts the nation', () => {
    expect(strip({ ...LPR, stateCode: null, label: 'National', seed: { cameras: states } }).Cameras.num).toBe('900')
  })
  it('falls back to the state count for a city and names the state', () => {
    const c = strip({ ...LPR, stateCode: 'AL', city: 'Tuscaloosa', dc: true, seed: { cameras: states } }).Cameras
    expect(c.num).toBe('120')
    expect(c.line).toBe('Listed cameras in Alabama. No count by city yet.')
  })
  it('says so for a state with none', () => {
    const c = strip({ ...LPR, stateCode: 'AL', seed: { cameras: { ...states, states: [] } } }).Cameras
    expect(c.num).toBe('0')
    expect(c.line).toBe('No listed cameras in Alabama.')
  })
  it('says not available when the source is off, and could not load when it fails', () => {
    expect(strip({ ...LPR, stateCode: null, seed: { cameras: { available: false, total: 0, states: [] } } }).Cameras.line).toBe('Not available yet.')
    expect(strip({ ...LPR, stateCode: null, seed: { cameras: FAIL } }).Cameras.line).toBe(LOAD_ERR)
  })
})

describe('HomeKpiRows (the drilled map card)', () => {
  it('draws the same cards as rows, each linking to its screen', () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retryOnMount: false } } })
    qc.setQueryData(['news', 'data-centers', 'AL', '', 5], { total: 12, items: [], checked_through: null })
    const html = renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <HomeKpiRows topic="data-centers" subject="data centers" stateCode="AL" city={null} label="Alabama" dataCenterStory />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    expect(html).toContain('home-kpi-rows')
    expect(html).toMatch(/home-kpi-num[^>]*>12</)
    expect(html).toContain('href="/stories/data-centers?state=AL&amp;screen=overview#news"')
    for (const e of ['Votes', 'State bills', 'Ballot measures', 'News', 'Data center sites']) expect(html).toContain(e)
  })

  it('a row still loading is the kit\'s bar, marked busy; one with no number is "—" and is not (#3687)', () => {
    const html = renderToStaticMarkup(
      <QueryClientProvider client={new QueryClient()}>
        <MemoryRouter>
          <HomeKpiRows topic="data-centers" subject="data centers" stateCode={null} city={null} label="National" dataCenterStory />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    const num = (row: string) => new RegExp(`data-kpi-eyebrow="${row}".*?<span class="home-kpi-num"([^>]*)>([^<]*)</span>`).exec(html)
    expect(num('News')?.[1]).toContain('data-ld-inline')
    expect(num('News')?.[1]).toContain('aria-busy="true"')
    expect(num('News')?.[2]).toBe('')
    // National ballot measures are by state: there is nothing on its way, and the row asks for a state (no dash).
    expect(num('Ballot measures ahead')?.[1]).not.toContain('data-ld-inline')
    expect(num('Ballot measures ahead')?.[2]).toBe('')
    expect(html).toContain('Ballot measures ahead: pick a state')
    expect(html).toContain('Past ballot measures: pick a state')
  })

  it('the home text column draws every row as a grid; the drilled card keeps plain rows (#3089, #2630)', () => {
    const draw = (layout?: 'grid') =>
      renderToStaticMarkup(
        <QueryClientProvider client={new QueryClient()}>
          <MemoryRouter>
            <HomeKpiRows topic="data-centers" subject="data centers" stateCode="AL" city={null} label="Alabama" dataCenterStory layout={layout} />
          </MemoryRouter>
        </QueryClientProvider>,
      )
    const grid = draw('grid')
    expect(grid).toContain('class="home-kpi-rows is-grid"')
    for (const e of ['Coming up', 'Votes', 'State bills', 'Ballot measures', 'News', 'Data center sites']) expect(grid).toContain(e)
    expect(draw()).toContain('class="home-kpi-rows"')
    // #3497: So far and What happens next are two columns, each under its own heading with the scope.
    const past = grid.indexOf('data-kpi-group-col="past"')
    const next = grid.indexOf('data-kpi-group-col="next"')
    expect(past).toBeGreaterThan(-1)
    expect(next).toBeGreaterThan(past)
    expect(grid.slice(past, next)).toContain('So far · Alabama')
    expect(grid.slice(next)).toContain('What happens next · Alabama')
    expect(grid.slice(next)).toContain('data-kpi-eyebrow="Coming up"')
    expect(grid.slice(past, next)).not.toContain('data-kpi-eyebrow="Coming up"')
  })
})

describe('row links (#2594)', () => {
  const news = { total: 12, items: [], checked_through: null }
  const site = { scope: { level: 'state', state: 'Alabama', state_code: 'AL' }, counts: { operating: 28 }, items: [] }
  it('each row with a count links to the list it counts', () => {
    const s = strip({ topic: 'fluoride', stateCode: 'AL', label: 'Alabama', dc: false, seed: { news, ballot: ballot(3) } })
    expect(s['Coming up'].href).toBe('/stories/fluoride?state=AL&screen=upcoming')
    expect(s.Votes.href).toBe('/stories/fluoride?state=AL&screen=outcomes')
    expect(s['State bills pending'].href).toBe('/stories/fluoride?state=AL&screen=bills')
    expect(s['Ballot measures ahead'].href).toBe('/stories/fluoride?state=AL&screen=ballot')
    expect(s.News.href).toBe('/stories/fluoride?state=AL&screen=overview#news')
  })
  it('a row whose count is 0 or "—" is not a link', () => {
    const s = strip({ ...AL, seed: { news: { total: 0, items: [], checked_through: null }, ballot: ballot(0, { passed: 0, failed: 0, upcoming: 0, result_not_loaded: 0 }) } })
    expect(s.News).toMatchObject({ tag: 'div', href: null })
    expect(s['Ballot measures ahead']).toMatchObject({ tag: 'div', href: null })
    // Still loading: no number and no "—" (#3687), not a link.
    expect(strip({ ...AL })['Data center sites']).toMatchObject({ num: '', tag: 'div' })
  })
  it('the Data Center Story has no ballot list: its ballot row is never a link', () => {
    expect(strip({ ...AL, seed: { ballot: ballot(3) } })['Ballot measures ahead']).toMatchObject({ num: '1', tag: 'div' })
  })
  it('Data center sites switches the map to its locations layer: a button, no page link', () => {
    expect(strip({ ...AL, seed: { sites: site } })['Data center sites']).toMatchObject({ num: '28', tag: 'button', href: null })
  })
})

describe('unavailable upcoming data (#2659)', () => {
  it('shows no number, not 0, when the topic is not in the upcoming data', () => {
    upcomingData.current = { available: false, total: 0, pending_bills: { total: 0 }, state: null }
    try {
      const s = strip({ topic: 'access-to-health-care', stateCode: null, label: 'National', dc: false })
      expect(s['Coming up'].line).toBe('Not tracked for this topic yet.')
      expect(s['Coming up'].num).not.toBe('0')
      expect(s['State bills pending'].line).toBe('Not tracked for this topic yet.')
      expect(s['State bills pending'].num).not.toBe('0')
    } finally {
      upcomingData.current = { available: true, total: 1, pending_bills: { total: 2 }, state: 'Alabama' }
    }
  })
})

describe('topics a source was never built for (#2633)', () => {
  const FULL = { steps: { actions: { available: true, count: 4 } } }
  const withOutcomes = (o: Record<string, unknown>, up: Record<string, unknown> | null, run: () => void) => {
    const prevUp = upcomingData.current
    outcomesData.current = o
    if (up) upcomingData.current = up
    try {
      run()
    } finally {
      outcomesData.current = FULL
      upcomingData.current = prevUp
    }
  }
  const JOBS = { topic: 'jobs-and-workforce', stateCode: null, label: 'National', dc: false }

  it('Votes and State bills show "—" and "Not tracked", never 0, when the topic has no rows in those marts', () => {
    withOutcomes({ steps: { actions: { available: false, count: 0 }, bills: { available: false, count: 0 } } }, { available: false, total: 0, pending_bills: { total: 0 }, state: null }, () => {
      const s = strip(JOBS)
      for (const k of ['Coming up', 'Votes', 'State bills pending']) {
        expect(s[k].num).toBe('—')
        expect(s[k].line).toBe('Not tracked for this topic yet.')
        expect(s[k].tag).toBe('div')
      }
    })
  })
  it('a covered topic with a true 0 still shows 0', () => {
    withOutcomes({ steps: { actions: { available: true, count: 0 }, bills: { available: true, count: 0 } } }, { available: true, total: 0, pending_bills: { total: 0 }, state: 'Alabama' }, () => {
      const s = strip({ topic: 'fluoride', stateCode: 'AL', label: 'Alabama', dc: false })
      expect(s.Votes.num).toBe('0')
      expect(s.Votes.line).toBe('No recorded votes or delays yet.')
      expect(s['State bills pending'].num).toBe('0')
      expect(s['Coming up'].num).toBe('0')
    })
  })
  it('bills the topic does have are shown even where its upcoming list was never built', () => {
    withOutcomes({ steps: { actions: { available: true, count: 4 }, bills: { available: true, count: 9 } } }, { available: false, total: 0, pending_bills: { total: 3 }, state: null }, () => {
      const s = strip(JOBS)
      expect(s['Coming up'].num).toBe('—')
      expect(s['State bills pending'].num).toBe('3')
    })
  })
})

// #3068: one card, one place. At rest the rows are the page's place; a county under the pointer swaps the heading and every
// row to that county: "—" for each figure it has none of (never the state's number).
describe('one place card (#3068)', () => {
  const rows = () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retryOnMount: false } } })
    const html = renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <HomeKpiRows topic="data-centers" subject="data centers" stateCode="AL" city={null} label="Alabama" dataCenterStory />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    const heading = /data-kpi-whose="">\s*What happens next · ([^<]*)</.exec(html)?.[1] ?? ''
    const out: Record<string, string> = {}
    // #3481: rows are keyed by their name (data-kpi-eyebrow); the visible label is the phrase after the number.
    for (const m of html.matchAll(/data-kpi-eyebrow="([^"]*)"[^>]*>.*?<span class="home-kpi-num"[^>]*>([^<]*)<\/span>/g)) out[m[1].replace(/&#x27;/g, "'")] = m[2]
    return { heading, out, html }
  }

  it('idle: the heading names the state and its rows are the state figures', () => {
    setHoverPlace(null)
    const r = rows()
    expect(r.heading).toBe('Alabama')
    expect(r.out['Coming up']).toBe('1')
    expect(r.out['State bills pending']).toBe('2')
    expect(r.out['Votes']).toBe('4')
  })

  it('a county under the pointer: its name and a dash for every figure it has none of (its meetings are the count above, #3134)', () => {
    setHoverPlace({ kind: 'county', name: 'Jefferson County, Alabama', meetings: 7 })
    const r = rows()
    setHoverPlace(null)
    expect(r.heading).toBe('Jefferson County, Alabama')
    expect(r.out['Meetings']).toBeUndefined()
    for (const k of ['Coming up', 'State bills pending', 'Ballot measures ahead', 'Votes', 'State bills passed \u00b7 failed', 'Past ballot measures', 'News', 'Data center sites']) expect(r.out[k]).toBe('—')
    expect(Object.keys(r.out)).toHaveLength(8)
    expect(r.html).not.toMatch(/public|opposed|backed|no one spoke/i)
  })

  it('a county never shows the state figures in its rows', () => {
    setHoverPlace({ kind: 'county', name: 'Jefferson County, Alabama', meetings: null })
    const r = rows()
    setHoverPlace(null)
    expect(r.out['Votes']).toBe('—')
    expect(r.out['State bills pending']).toBe('—')
  })
})

// #3316: "What happens next" lists only what is still ahead; what already happened sits in the "So far" group.
describe('upcoming vs past split (#3316)', () => {
  const withBills = (by_status: Record<string, number> | undefined, run: () => void) => {
    const prev = outcomesData.current
    outcomesData.current = { steps: { actions: { available: true, count: 4 }, bills: { available: true, count: 9, ...(by_status ? { by_status } : {}) } } }
    try {
      run()
    } finally {
      outcomesData.current = prev
    }
  }
  it('pending bills are the next group; passed and failed bills are the past group', () => {
    withBills({ enacted: 3, passed_chamber: 1, pending: 2, failed: 2 }, () => {
      const s = strip({ ...AL })
      expect(s['State bills pending'].num).toBe('2')
      expect(s['State bills passed · failed'].num).toBe('3 · 2')
      expect(s['State bills passed · failed'].href).toBe('/stories/data-centers?state=AL&screen=upcoming')
    })
  })
  it('missing bill status shows a dash, never a guess', () => {
    withBills(undefined, () => {
      const s = strip({ ...AL })
      expect(s['State bills passed · failed'].num).toBe('—')
      expect(s['State bills passed · failed'].tag).toBe('div')
    })
  })
  it('ballot measures: only those ahead are next; decided ones show their result in the past group', () => {
    const s = strip({ ...AL, seed: { ballot: ballot(3, { passed: 1, failed: 1, upcoming: 1, result_not_loaded: 0 }) } })
    expect(s['Ballot measures ahead'].num).toBe('1')
    expect(s['Past ballot measures'].num).toBe('1 · 1')
  })
  it('missing ballot counts show a dash in both groups', () => {
    const s = strip({ ...AL, seed: { ballot: { available: true, total: 3, state: 'Alabama', states_with_measures: 1, measures: [] } } })
    expect(s['Ballot measures ahead'].num).toBe('—')
    expect(s['Past ballot measures'].num).toBe('—')
  })
  it('the home card lists the past group above What happens next, and every row stays', () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retryOnMount: false } } })
    const html = renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <HomeKpiRows topic="data-centers" subject="data centers" stateCode="AL" city={null} label="Alabama" dataCenterStory />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    const next = html.indexOf('What happens next')
    expect(html.indexOf('So far')).toBeGreaterThan(-1)
    expect(html.indexOf('So far')).toBeLessThan(next)
    const after = html.slice(next)
    for (const e of ['Coming up', 'State bills pending', 'Ballot measures ahead']) expect(after).toContain(e)
    for (const e of ['Votes', 'State bills passed', 'Past ballot measures', 'News', 'Data center sites']) expect(html.slice(0, next)).toContain(e)
  })
})
