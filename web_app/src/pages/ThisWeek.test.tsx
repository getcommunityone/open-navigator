import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import ThisWeek, { comingUpTitle, countsLine, EditionView, editionTitle, groupArchive, groupByGovernment, noDecisionsText, otherWeekLabel, rangeLabel, weekLabel } from './ThisWeek'
import type { EditionDetail, EditionLine, EditionList } from '../api/editions'
import { NEUTRAL_LINE } from '../utils/neutralLine'

vi.mock('../contexts/AuthContext', () => ({ useAuth: () => ({ isAuthenticated: false, isLoading: false, login: () => {} }) }))
vi.mock('../lib/api', () => ({ default: { get: vi.fn() } }))

const SHERBORN = 'sherborn_2501761380'

function line(section: string, kind: EditionLine['source_kind'], rank: number, over: Partial<EditionLine> = {}): EditionLine {
  return {
    weekly_edition_item_id: `${section}-${rank}-${over.from_jurisdiction_id ?? SHERBORN}`,
    rank_in_section: rank,
    from_jurisdiction_id: SHERBORN,
    from_name: 'Sherborn, Massachusetts',
    title: `${kind} ${rank}`,
    summary: null,
    source_kind: kind,
    source_id: `${kind}-${rank}`,
    source_url: 'https://www.youtube.com/watch?v=abcdefghijk',
    start_seconds: null,
    occurred_on: '2026-12-01',
    body_name: null,
    outcome: null,
    votes_yes: null,
    votes_no: null,
    decision_count: null,
    meeting_count: null,
    start_time: null,
    location: null,
    ...over,
  }
}

function edition(over: Partial<EditionDetail> = {}): EditionDetail {
  return {
    jurisdiction_id: SHERBORN,
    display_name: 'Sherborn, Massachusetts',
    edition_kind: 'place',
    week_start: '2026-11-30',
    week_end: '2026-12-06',
    meeting_count: 2,
    decision_count: 1,
    pending_analysis_count: 1,
    upcoming_count: 0,
    topic_count: 0,
    is_quiet: false,
    is_live: false,
    published_at: '2026-12-07T12:00:00+00:00',
    previous_week_start: '2026-11-23',
    next_week_start: null,
    last_meeting_week_start: null,
    sections: { decisions: [], meetings: [], topics: [], next_week: [], analysed_since: [] },
    ...over,
  }
}

function list(editions: EditionDetail[], over: Partial<EditionList> = {}): EditionList {
  return {
    jurisdiction_id: editions[0]?.jurisdiction_id ?? SHERBORN,
    display_name: editions[0]?.display_name ?? null,
    edition_kind: editions[0]?.edition_kind ?? null,
    editions: editions.map((e) => ({
      week_start: e.week_start,
      week_end: e.week_end,
      meeting_count: e.meeting_count,
      decision_count: e.decision_count,
      pending_analysis_count: e.pending_analysis_count,
      upcoming_count: e.upcoming_count,
      topic_count: e.topic_count,
      is_quiet: e.is_quiet,
      is_live: e.is_live,
      published_at: e.published_at,
    })),
    reason: editions.length ? null : 'no editions yet for this place',
    ...over,
  }
}

function render(path: string, id: string, listData: EditionList, editions: EditionDetail[] = []) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  qc.setQueryData(['editions', 'list', id], listData)
  for (const e of editions) qc.setQueryData(['editions', 'edition', id, e.week_start], e)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/this-week" element={<ThisWeek />} />
          <Route path="/this-week/:jurisdictionId" element={<ThisWeek />} />
          <Route path="/this-week/:jurisdictionId/:weekStart" element={<ThisWeek />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('weekLabel (#3514)', () => {
  it('names the Monday-to-Sunday week', () => {
    expect(weekLabel('2026-12-07')).toBe('7–13 December 2026')
    expect(weekLabel('2026-11-30')).toBe('30 November – 6 December 2026')
    expect(weekLabel('2025-12-29')).toBe('29 December 2025 – 4 January 2026')
  })
  it('puts the place and the week in the title', () => {
    expect(editionTitle('Sherborn, Massachusetts', '2026-12-07')).toBe('Our Town Weekly · Sherborn, Massachusetts · 7–13 December 2026')
    expect(editionTitle(null, null)).toBe('Our Town Weekly')
  })
})

describe('This week page (#3514)', () => {
  it('shows a full week: counts, sections, previous link and archive', () => {
    const e = edition({
      sections: {
        decisions: [line('decisions', 'decision', 1, { title: 'Budget adopted', outcome: 'approved', votes_yes: 5, votes_no: 0 })],
        meetings: [
          line('meetings', 'meeting', 1, { title: 'Select Board', decision_count: 1 }),
          line('meetings', 'meeting', 2, { title: 'Planning Board', decision_count: null }),
        ],
        topics: [line('topics', 'topic', 1, { title: 'Housing', meeting_count: 2, summary: 'the <mark>housing</mark> plan' })],
        next_week: [],
        analysed_since: [],
      },
    })
    const html = render(`/this-week/${SHERBORN}/2026-11-30`, SHERBORN, list([e]), [e])
    expect(html).toContain('Our Town Weekly · Sherborn, Massachusetts</h1>')
    expect(html).toContain('30 November – 6 December 2026')
    expect(html).toContain('2 meetings recorded · 1 decision found')
    expect(html).toContain('1 meeting is still being analysed')
    expect(html).toContain('Budget adopted')
    expect(html).toContain('Yes 5 · No 0')
    expect(html).toContain('Still being analysed')
    expect(html).toContain('came up in 2 meetings')
    expect(html).toContain('<mark')
    expect(html).toContain('No agenda posted yet.')
    expect(html).toContain(`/this-week/${SHERBORN}/2026-11-23`)
    expect(html).toContain('← Previous week')
    expect(html).toContain('data-testid="archive"')
    expect(html).not.toContain('Next week →')
    expect(html).not.toContain('data-testid="topics-note"')
  })

  it('opens the latest edition at /this-week/<id>', () => {
    const latest = edition()
    const older = edition({ week_start: '2026-11-23', week_end: '2026-11-29' })
    const html = render(`/this-week/${SHERBORN}`, SHERBORN, list([latest, older]), [latest])
    expect(html).toContain('30 November – 6 December 2026')
  })

  it('shows a quiet week with next week and the last week that had meetings', () => {
    const e = edition({
      week_start: '2026-11-23',
      week_end: '2026-11-29',
      is_quiet: true,
      meeting_count: 0,
      decision_count: 0,
      pending_analysis_count: 0,
      last_meeting_week_start: '2026-11-09',
    })
    const html = render(`/this-week/${SHERBORN}/2026-11-23`, SHERBORN, list([e]), [e])
    expect(html).toContain('No meetings were recorded in Sherborn this week.')
    // Read after the following week has passed, the section has no dates left to name (release review 2026-12-18).
    expect(html).toMatch(/Coming up( 30 November – 6 December 2026)?</)
    expect(html).toContain('No agenda posted yet.')
    // A phone has no right column (#5552).
    expect(html).not.toContain('right column')
    expect(html).toContain(`/this-week/${SHERBORN}/2026-11-09`)
    expect(html).not.toContain('Meetings held')
  })

  it('groups a county roll-up by government and names each one', () => {
    const county = 'middlesex_25017'
    const e = edition({
      jurisdiction_id: county,
      display_name: 'Middlesex County, Massachusetts',
      edition_kind: 'county_rollup',
      sections: {
        decisions: [],
        meetings: [
          line('meetings', 'meeting', 1, { from_jurisdiction_id: county, from_name: 'Middlesex County, Massachusetts', title: 'County Commission' }),
          line('meetings', 'meeting', 2, {
            from_jurisdiction_id: 'north_reading_2501748955',
            from_name: 'North Reading, Massachusetts',
            title: 'Select Board',
          }),
        ],
        topics: [],
        next_week: [],
        analysed_since: [],
      },
    })
    const html = render(`/this-week/${county}/2026-11-30`, county, list([e]), [e])
    expect(html).toContain('County edition')
    expect(html.match(/data-testid="government"/g)?.length).toBe(2)
    expect(html.indexOf('Middlesex County, Massachusetts</h3>')).toBeLessThan(html.indexOf('North Reading, Massachusetts</h3>'))
  })

  it('shows the empty state with the reason when a place has no editions', () => {
    const html = render('/this-week/nowhere_1', 'nowhere_1', list([], { jurisdiction_id: 'nowhere_1' }))
    expect(html).toContain('data-testid="empty"')
    expect(html).toContain('no editions yet for this place')
  })

  it('keeps each roll-up line under its own government, in rank order', () => {
    const lines = [
      line('meetings', 'meeting', 2, { from_jurisdiction_id: 'b', from_name: 'B' }),
      line('meetings', 'meeting', 1, { from_jurisdiction_id: 'a', from_name: 'A' }),
      line('meetings', 'meeting', 3, { from_jurisdiction_id: 'b', from_name: 'B' }),
    ]
    expect(groupByGovernment(lines).map((g) => [g.name, g.lines.length])).toEqual([
      ['A', 1],
      ['B', 2],
    ])
  })

  it('names the week a previous or next link goes to when it skips weeks with no edition (#3518)', () => {
    expect(otherWeekLabel('2026-12-07', '2026-11-30', 'previous')).toBe('← Previous week')
    expect(otherWeekLabel('2026-12-07', '2026-12-14', 'next')).toBe('Next week →')
    expect(otherWeekLabel('2026-12-07', '2026-09-14', 'previous')).toBe('← Previous edition: 14–20 September 2026')
    expect(otherWeekLabel('2026-09-14', '2026-11-02', 'next')).toBe('Next edition: 2–8 November 2026 →')
    const e = edition({ week_start: '2026-11-02', week_end: '2026-11-08', previous_week_start: '2026-09-14', next_week_start: '2026-12-07' })
    const html = render(`/this-week/${SHERBORN}/2026-11-02`, SHERBORN, list([e]), [e])
    expect(html).toContain(`/this-week/${SHERBORN}/2026-09-14`)
    expect(html).toContain('← Previous edition: 14–20 September 2026')
    expect(html).toContain('Next edition: 7–13 December 2026 →')
    expect(html).not.toContain('Previous week')
  })

  it('says how many topics came up when it lists only the most-discussed (#3518)', () => {
    const topics = Array.from({ length: 10 }, (_, i) => line('topics', 'topic', i + 1, { title: `Topic ${i + 1}`, meeting_count: 1 }))
    const e = edition({ topic_count: 23, sections: { decisions: [], meetings: [], topics, next_week: [], analysed_since: [] } })
    const html = render(`/this-week/${SHERBORN}/2026-11-30`, SHERBORN, list([e]), [e])
    expect(html).toContain('data-testid="topics-note"')
    expect(html).toContain('The 10 most-discussed of 23 topics that came up.')
  })
})

describe('past newsletters (#4130)', () => {
  it('lists every week, newest first, each linking to its paper', () => {
    const html = render(`/this-week/${SHERBORN}/archive`, SHERBORN, list([edition(), edition({ week_start: '2026-11-23' })]))
    expect(html).toContain('Past newsletters · Sherborn, Massachusetts')
    expect(html.indexOf(`/this-week/${SHERBORN}/2026-11-30`)).toBeGreaterThan(-1)
    expect(html.indexOf(`/this-week/${SHERBORN}/2026-11-23`)).toBeGreaterThan(html.indexOf(`/this-week/${SHERBORN}/2026-11-30`))
    expect(html).toContain('Get Our Town Weekly · Sherborn every Monday') // #4251: asked for here, not through Settings
  })
  it('groups the weeks by month inside each year, newest first (#4412)', () => {
    const weeks = ['2026-12-07', '2026-11-30', '2026-11-23', '2025-12-29'].map((w) => edition({ week_start: w }))
    expect(groupArchive(weeks).map((y) => [y.year, y.months.map((m) => [m.month, m.weeks.map((w) => w.week_start)])])).toEqual([
      ['2026', [['December', ['2026-12-07']], ['November', ['2026-11-30', '2026-11-23']]]],
      ['2025', [['December', ['2025-12-29']]]],
    ])
    const html = render(`/this-week/${SHERBORN}/archive`, SHERBORN, list(weeks.slice(0, 3)))
    expect(html.indexOf('>December</h3>')).toBeGreaterThan(-1)
    expect(html.indexOf('>November</h3>')).toBeGreaterThan(html.indexOf(`/this-week/${SHERBORN}/2026-12-07`))
    expect(html.indexOf(`/this-week/${SHERBORN}/2026-11-30`)).toBeGreaterThan(html.indexOf('>November</h3>'))
  })
  it('says so when the place has none, and asks for a place when none is chosen', () => {
    expect(render(`/this-week/${SHERBORN}/archive`, SHERBORN, list([], { display_name: 'Sherborn, Massachusetts' }))).toContain(
      'No Our Town Weekly for Sherborn, Massachusetts yet.',
    )
    expect(render('/this-week?view=archive', SHERBORN, list([]))).toContain('Pick a place to see its past newsletters.')
  })
})

describe('Coming up names its dates and skips days that have passed (#4441)', () => {
  const view = (e: EditionDetail, today: string) =>
    renderToStaticMarkup(
      <QueryClientProvider client={new QueryClient()}>
        <MemoryRouter>
          <EditionView edition={e} archive={[]} today={today} />
        </MemoryRouter>
      </QueryClientProvider>,
    )
  const upcoming = (rank: number, occurred_on: string | null, title: string) =>
    line('next_week', 'upcoming', rank, { title, occurred_on, source_url: 'https://example.gov/agenda.pdf' })

  it('titles the section with the dates of the following week', () => {
    const html = view(edition({ week_start: '2026-12-07' }), '2026-12-10')
    expect(html).toContain('Coming up 14–20 December 2026')
    expect(html).not.toContain('next week')
  })
  it('names a week that crosses months', () => {
    const html = view(edition({ week_start: '2026-11-23' }), '2026-11-25')
    expect(html).toContain('Coming up 30 November – 6 December 2026')
  })
  it('hides a line that has passed and keeps one that has not', () => {
    const e = edition({
      week_start: '2026-12-07',
      sections: {
        decisions: [],
        meetings: [],
        topics: [],
        next_week: [upcoming(1, '2026-12-15', 'Past Board'), upcoming(2, '2026-12-18', 'Future Board'), upcoming(3, null, 'Undated Board')],
        analysed_since: [],
      },
    })
    const html = view(e, '2026-12-17')
    expect(html).not.toContain('Past Board')
    expect(html).toContain('Future Board')
    expect(html).toContain('Undated Board')
  })
  it('links to the town\'s Meetings tab instead of an empty section when every line has passed (release review 2026-12-18)', () => {
    const e = edition({
      week_start: '2026-12-07',
      sections: { decisions: [], meetings: [], topics: [], next_week: [upcoming(1, '2026-12-15', 'Past Board')], analysed_since: [] },
    })
    const html = view(e, '2026-12-17')
    expect(html).not.toContain('These meetings have now been held.')
    expect(html).not.toContain('data-testid="next_week"')
    expect(html).not.toContain('No agenda posted yet.')
    expect(html).toContain(`href="/jurisdiction/${SHERBORN}/meetings"`)
    expect(html).toContain('See the next meetings in Sherborn')
    expect(html).toContain('data-testid="next_week-later"')
  })
  it('dates the section from the reader\'s day once part of the week has passed', () => {
    expect(comingUpTitle('2026-12-07', '2026-12-18')).toBe('Coming up 18–20 December 2026')
    expect(comingUpTitle('2026-12-07', '2026-12-10')).toBe('Coming up 14–20 December 2026')
    expect(comingUpTitle('2026-12-07', '2026-12-20')).toBe('Coming up 20 December 2026')
    expect(comingUpTitle('2026-12-07', '2026-12-21')).toBe('Coming up')
    expect(comingUpTitle('2026-11-23', '2026-12-01')).toBe('Coming up 1–6 December 2026')
    expect(rangeLabel('2026-12-29', '2027-01-03')).toBe('29 December 2026 – 3 January 2027')
    const e = edition({
      week_start: '2026-12-07',
      sections: { decisions: [], meetings: [], topics: [], next_week: [upcoming(1, '2026-12-19', 'Future Board')], analysed_since: [] },
    })
    expect(view(e, '2026-12-18')).toContain('Coming up 18–20 December 2026')
  })
  it('shows the posted start time and room on a Coming up line (#4577)', () => {
    const e = edition({
      week_start: '2026-12-07',
      sections: {
        decisions: [],
        meetings: [],
        topics: [],
        next_week: [line('next_week', 'upcoming', 1, {
          title: 'Council',
          occurred_on: '2026-12-18',
          source_url: 'https://example.gov/agenda.pdf',
          start_time: '5:30 PM',
          location: 'Council Chamber',
        })],
        analysed_since: [],
      },
    })
    expect(view(e, '2026-12-18')).toContain('5:30 PM · Council Chamber')
  })
  it('hides an empty topics section; the counts line already says what was recorded', () => {
    const html = view(edition({ week_start: '2026-12-07' }), '2026-12-10')
    expect(html).not.toContain('No topics found')
    expect(html).not.toContain('What came up')
    expect(html).toContain('data-testid="counts"')
  })
  it('still says no agenda is posted when there were no lines', () => {
    const html = view(edition({ week_start: '2026-12-07' }), '2026-12-17')
    expect(html).toContain('No agenda posted yet.')
    expect(html).not.toContain('These meetings have now been held.')
  })
})

describe('headlines open our own pages, never the source site (#4893)', () => {
  const view = (e: EditionDetail) =>
    renderToStaticMarkup(
      <QueryClientProvider client={new QueryClient()}>
        <MemoryRouter>
          <EditionView edition={e} archive={[]} today="2026-12-01" />
        </MemoryRouter>
      </QueryClientProvider>,
    )
  const op = 'https://www.openpublica.com/meetings/6a8e5d4821c997fc88e9f3c9'
  const html = view(
    edition({
      sections: {
        decisions: [line('decisions', 'decision', 1, { title: 'Brewery permit', source_id: 'd1', source_url: 'https://example.gov/minutes.pdf' })],
        meetings: [
          line('meetings', 'meeting', 1, { title: 'Council meeting', source_id: 'openpublica:6a8e5d4821c997fc88e9f3c9', source_url: op }),
          line('meetings', 'meeting', 2, { title: 'Board clip', source_id: 'granicus:dakota.granicus.com:clip1129', source_url: 'https://dakota.granicus.com/MediaPlayer.php?clip_id=1129' }),
        ],
        topics: [line('topics', 'topic', 1, { title: 'Housing', source_id: 'md5', start_seconds: 95, meeting_count: 2 })],
        next_week: [line('next_week', 'upcoming', 1, { title: 'Council agenda', occurred_on: '2026-12-03', source_url: 'https://example.gov/agenda.pdf' })],
        analysed_since: [],
      },
    }),
  )
  it('opens a decision, a meeting and the moment a topic came up on our pages, in the same tab', () => {
    expect(html).toContain('href="/decisions/d1"')
    expect(html).toContain('href="/meetings/openpublica/6a8e5d4821c997fc88e9f3c9"')
    expect(html).toContain('href="/meetings/video/abcdefghijk?t=95"')
    expect(html).not.toContain('openpublica.com')
    expect(html).not.toContain('minutes.pdf')
    expect(html).not.toContain('granicus.com')
  })
  it('shows a line we hold no page for as plain words, with a separate link named as the source', () => {
    expect(html).toContain('<span class="font-semibold text-gray-900">Board clip</span>')
    expect(html).toContain('<p class="font-semibold text-gray-900">Council agenda</p>')
    expect(html).toMatch(/<a href="https:\/\/example\.gov\/agenda\.pdf" target="_blank" rel="noopener noreferrer"[^>]*>View the source<\/a>/)
    expect(html.match(/target="_blank"/g)).toHaveLength(1)
  })
})

describe('a week whose recordings are not read yet (#5243)', () => {
  it('never says 0 decisions were found', () => {
    expect(countsLine({ meeting_count: 17, decision_count: 0, pending_analysis_count: 17 })).toBe('17 meetings recorded · decisions not read yet')
    expect(countsLine({ meeting_count: 17, decision_count: 0, pending_analysis_count: 5 })).toBe('17 meetings recorded · 0 decisions found')
    expect(noDecisionsText({ meeting_count: 17, pending_analysis_count: 17 })).toBe('We haven’t read these recordings for decisions yet.')
    const e = edition({ meeting_count: 17, decision_count: 0, pending_analysis_count: 17 })
    const html = render(`/this-week/${SHERBORN}/2026-11-30`, SHERBORN, list([e]), [e])
    expect(html).toContain('17 meetings recorded · decisions not read yet')
    expect(html).not.toContain('0 decisions found')
  })
})

describe('small-town weekly newspaper layout and town desks (#5394)', () => {
  it('shows the masthead, lead decision, neutrality line, and omits empty news/events/safety rails', () => {
    const e = edition({
      sections: {
        decisions: [
          line('decisions', 'decision', 1, { title: 'Library roof repair funded', summary: 'Council voted to replace the main roof.' }),
          line('decisions', 'decision', 2, { title: 'Sidewalk ordinance updated' }),
        ],
        meetings: [],
        topics: [],
        next_week: [],
        analysed_since: [],
      },
    })
    const html = render(`/this-week/${SHERBORN}/2026-11-30`, SHERBORN, list([e]), [e])
    expect(html).toContain('otw-masthead')
    expect(html).toContain('Lead Decision')
    expect(html).toContain('Library roof repair funded')
    expect(html).toContain('Council voted to replace the main roof.')
    expect(html).toContain('Sidewalk ordinance updated')
    expect(html).toContain(NEUTRAL_LINE)
    expect(html).not.toContain('data-testid="otw-local-news"')
    expect(html).not.toContain('data-testid="otw-events"')
    expect(html).not.toContain('data-testid="otw-public-safety"')
  })

  it('renders local news, community calendar events, and public safety briefs when available', () => {
    const e = edition()
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    qc.setQueryData(['editions', 'list', SHERBORN], list([e]))
    qc.setQueryData(['editions', 'edition', SHERBORN, e.week_start], e)
    qc.setQueryData(['town', 'news', SHERBORN], {
      total: 1,
      items: [
        {
          news_story_id: 'n1',
          title: 'Main Street paving begins Monday',
          url: 'https://example.org/story',
          url_kind: 'article',
          publisher: 'Sherborn Gazette',
          story_at: '2026-12-01',
          story_at_precision: 'day',
        },
      ],
    })
    qc.setQueryData(['town', 'events', SHERBORN], {
      total: 1,
      events: [
        {
          local_event_id: 'ev1',
          title: 'Winter Library Book Sale',
          event_date: '2026-12-12',
          start_time: '10:00',
          location: 'Sherborn Library',
          host_name: 'Friends of the Library',
          source_url: 'https://example.org/event',
          host_kind: 'library',
        },
      ],
    })
    qc.setQueryData(['town', 'public-safety-news', SHERBORN], {
      total: 1,
      items: [
        {
          news_story_id: 'ps1',
          title: 'Fire department winter safety reminder',
          url: 'https://example.org/safety',
          url_kind: 'article',
          publisher: 'Local Dispatch',
          story_at: '2026-12-02',
          story_at_precision: 'day',
        },
      ],
    })
    const html = renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={[`/this-week/${SHERBORN}/${e.week_start}`]}>
          <Routes>
            <Route path="/this-week/:jurisdictionId/:weekStart" element={<ThisWeek />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    )
    expect(html).toContain('data-testid="otw-local-news"')
    expect(html).toContain('Main Street paving begins Monday')
    expect(html).toContain('Sherborn Gazette')
    expect(html).toContain(`/jurisdiction/${SHERBORN}/news`)
    expect(html).toContain('data-testid="otw-events"')
    expect(html).toContain('Winter Library Book Sale')
    expect(html).toContain('Sherborn Library')
    expect(html).toContain(`/jurisdiction/${SHERBORN}/events`)
    expect(html).toContain('data-testid="otw-public-safety"')
    expect(html).toContain('Fire department winter safety reminder')
    expect(html).toContain(`/jurisdiction/${SHERBORN}/public-safety`)
  })
})

describe('decision count matches listed decisions and hides empty card (#5386)', () => {
  it('omits the decision count and hides Decisions made when meetings sum decisions but the list is empty', () => {
    const e = edition({
      meeting_count: 6,
      decision_count: 0,
      pending_analysis_count: 0,
      sections: {
        decisions: [],
        meetings: [
          line('meetings', 'meeting', 1, { title: 'Council A', decision_count: 20 }),
          line('meetings', 'meeting', 2, { title: 'Council B', decision_count: 13 }),
        ],
        topics: [line('topics', 'topic', 1, { title: 'Housing', meeting_count: 2, summary: null, start_seconds: 95 })],
        next_week: [],
        analysed_since: [],
      },
    })
    const html = render(`/this-week/${SHERBORN}/2026-11-30`, SHERBORN, list([e]), [e])
    expect(html).toContain('6 meetings recorded')
    expect(html).not.toContain('33 decisions found')
    expect(html).not.toContain('data-testid="decisions"')
    expect(html).not.toContain('Decisions made')
    // Without a summary, the topic title itself links to the meeting moment instead of repeating "Hear it in the meeting".
    expect(html).toContain('href="/meetings/video/abcdefghijk?t=95"')
    expect(html).not.toContain('Hear it in the meeting')
  })

  it('uses the count of listed decision records when decisions are present', () => {
    const e = edition({
      meeting_count: 2,
      decision_count: 5,
      pending_analysis_count: 0,
      sections: {
        decisions: [
          line('decisions', 'decision', 1, { title: 'One' }),
          line('decisions', 'decision', 2, { title: 'Two' }),
        ],
        meetings: [],
        topics: [],
        next_week: [],
        analysed_since: [],
      },
    })
    const html = render(`/this-week/${SHERBORN}/2026-11-30`, SHERBORN, list([e]), [e])
    expect(html).toContain('2 meetings recorded · 2 decisions found')
    expect(html).not.toContain('5 decisions found')
    expect(html).toContain('data-testid="decisions"')
  })
})
