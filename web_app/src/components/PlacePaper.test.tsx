import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import PlacePaper, { comingUpLines, paperHeadline } from './PlacePaper'
import type { EditionDetail, EditionLine, EditionList } from '../api/editions'

vi.mock('../lib/api', () => ({ default: { get: vi.fn() } }))

const TUSC = 'tuscaloosa_0177256'
const TODAY = '2026-12-14'

function line(kind: EditionLine['source_kind'], rank: number, over: Partial<EditionLine> = {}): EditionLine {
  return {
    weekly_edition_item_id: `${kind}-${rank}-${over.from_jurisdiction_id ?? TUSC}`,
    rank_in_section: rank,
    from_jurisdiction_id: TUSC,
    from_name: 'Tuscaloosa, Alabama',
    title: `${kind} ${rank}`,
    summary: null,
    source_kind: kind,
    source_id: `${kind}-${rank}`,
    source_url: 'https://www.youtube.com/watch?v=abcdefghijk',
    start_seconds: null,
    occurred_on: '2026-12-08',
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
    jurisdiction_id: TUSC,
    display_name: 'Tuscaloosa, Alabama',
    edition_kind: 'place',
    week_start: '2026-12-07',
    week_end: '2026-12-13',
    meeting_count: 4,
    decision_count: 0,
    pending_analysis_count: 0,
    upcoming_count: 0,
    topic_count: 0,
    is_quiet: false,
    is_live: false,
    published_at: '2026-12-14T12:00:00+00:00',
    previous_week_start: null,
    next_week_start: null,
    last_meeting_week_start: null,
    sections: { decisions: [], meetings: [], topics: [], next_week: [], analysed_since: [] },
    ...over,
  }
}

function list(editions: EditionDetail[], over: Partial<EditionList> = {}): EditionList {
  return {
    jurisdiction_id: editions[0]?.jurisdiction_id ?? TUSC,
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

/** Renders the paper for `pathId` (the id in the place page URL, maybe a geoid) with the API answers pre-loaded. */
function render(pathId: string, listData: EditionList, editions: EditionDetail[] = [], fallbackName: string | null = null) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  qc.setQueryData(['editions', 'list', pathId], listData)
  for (const e of editions) qc.setQueryData(['editions', 'edition', e.jurisdiction_id, e.week_start], e)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <PlacePaper jurisdictionId={pathId} fallbackName={fallbackName} today={TODAY} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('place paper (#3555)', () => {
  it('a full week: masthead, the top decision as headline, 3 lines a section, the full edition link', () => {
    const e = edition({
      decision_count: 5,
      sections: {
        decisions: [1, 2, 3, 4, 5].map((r) =>
          line('decision', r, { title: r === 1 ? 'Council adopts the 2027 budget' : `Decision ${r}`, summary: 'AI summary text' }),
        ),
        meetings: [1, 2, 3, 4].map((r) => line('meeting', r, { title: `City Council ${r}`, decision_count: 1 })),
        topics: [line('topic', 1, { title: 'Housing', meeting_count: 2 })],
        next_week: [
          line('upcoming', 1, { title: 'City Council Regular Meeting', occurred_on: '2026-12-15', source_url: 'https://example.gov/a.pdf' }),
          line('upcoming', 2, { title: 'Planning Commission', occurred_on: '2026-12-10', source_url: 'https://example.gov/b.pdf' }),
        ],
        analysed_since: [],
      },
    })
    const html = render(TUSC, list([e]), [e])
    expect(html).toContain('Our Town Weekly · Tuscaloosa, Alabama<span class=\"block font-normal text-gray-600\">Week of 7–13 December 2026')
    expect(html).toContain('data-testid="place-paper-headline">Council adopts the 2027 budget<')
    expect(html).toContain('Decision 3')
    expect(html).not.toContain('Decision 4')
    expect(html).toContain('City Council 3')
    expect(html).not.toContain('City Council 4')
    expect(html).toContain('City Council Regular Meeting')
    // Lines open our own pages, never the source site; an agenda item we hold no page for is plain words (#4893).
    expect(html).not.toContain('https://example.gov/a.pdf')
    expect(html).not.toContain('target="_blank"')
    expect(html).toContain('href="/meetings/video/abcdefghijk"')
    // Passed agenda items aren't "coming up"; topics and summaries aren't on the paper.
    expect(html).not.toContain('Planning Commission')
    expect(html).not.toContain('Housing')
    expect(html).not.toContain('AI summary text')
    expect(html).toContain(`href="/this-week/${TUSC}/2026-12-07"`)
    expect(html).toContain('Read the full edition')
    expect(html).not.toMatch(/rising|falling|more than usual|trend/i)
  })

  it('a quiet latest week: the masthead is the last week with meetings; coming up comes from the newest edition', () => {
    const quiet = edition({
      week_start: '2026-12-07',
      week_end: '2026-12-13',
      meeting_count: 0,
      is_quiet: true,
      sections: {
        decisions: [],
        meetings: [],
        topics: [],
        next_week: [line('upcoming', 1, { title: 'Board of Education', occurred_on: '2026-12-16', source_url: 'https://example.gov/c.pdf' })],
        analysed_since: [],
      },
    })
    const older = edition({
      week_start: '2026-11-23',
      week_end: '2026-11-29',
      meeting_count: 2,
      sections: {
        decisions: [],
        meetings: [line('meeting', 1, { title: 'City Council', occurred_on: '2026-11-24' })],
        topics: [],
        next_week: [line('upcoming', 1, { title: 'Old agenda', occurred_on: '2026-12-01' })],
        analysed_since: [],
      },
    })
    const html = render(TUSC, list([quiet, older]), [quiet, older])
    expect(html).toContain('Our Town Weekly · Tuscaloosa, Alabama<span class=\"block font-normal text-gray-600\">Week of 23–29 November 2026')
    expect(html).toContain('data-testid="place-paper-headline">2 meetings recorded<')
    expect(html).toContain('City Council')
    expect(html).toContain('Board of Education')
    expect(html).not.toContain('Old agenda')
    expect(html).not.toContain('data-testid="place-paper-decisions"')
    expect(html).toContain(`href="/this-week/${TUSC}/2026-11-23"`)
  })

  it('no editions: names the place and shows nothing else', () => {
    const empty = list([], { jurisdiction_id: 'bucyrus_3910030', display_name: 'Bucyrus, Ohio' })
    const html = render('3910030', empty)
    expect(html).toContain('No meetings recorded for Bucyrus, Ohio yet.')
    expect(html).not.toMatch(/\d+ meetings?/)
    expect(html).not.toContain('Read the full edition')
    expect(html).not.toContain('3910030')
    expect(html).not.toContain('this place')
  })

  it('no editions and no name from the API: uses the page name, never the raw id', () => {
    const html = render('9999999', list([], { jurisdiction_id: '9999999', display_name: null }), [], 'Casa Grande')
    expect(html).toContain('No meetings recorded for Casa Grande yet.')
    expect(html).not.toContain('9999999')
  })

  it('a county roll-up names the government each line came from; a geoid path reads the canonical id', () => {
    const county = edition({
      jurisdiction_id: 'tuscaloosa_01125',
      display_name: 'Tuscaloosa County, Alabama',
      edition_kind: 'county_rollup',
      meeting_count: 2,
      sections: {
        decisions: [],
        meetings: [
          line('meeting', 1, { from_jurisdiction_id: 'tuscaloosa_01125', from_name: 'Tuscaloosa County, Alabama', title: 'County Commission' }),
          line('meeting', 2, { from_jurisdiction_id: 'northport_0155200', from_name: 'Northport, Alabama', title: 'City Council' }),
        ],
        topics: [],
        next_week: [],
        analysed_since: [],
      },
    })
    const html = render('01125', list([county]), [county])
    expect(html).toContain('Our Town Weekly · Tuscaloosa County, Alabama<span class=\"block font-normal text-gray-600\">Week of 7–13 December 2026')
    expect(html).toContain('Tuscaloosa County: </span>')
    expect(html).toContain('Northport: </span>')
    expect(html).toContain('href="/this-week/tuscaloosa_01125/2026-12-07"')
  })
})

describe('paper helpers (#3555)', () => {
  it('headline falls back to the plain meeting count', () => {
    expect(paperHeadline(edition({ meeting_count: 1 }))).toBe('1 meeting recorded')
  })
  it('coming up keeps titled items from today on', () => {
    const e = edition({
      sections: {
        decisions: [],
        meetings: [],
        topics: [],
        next_week: [
          line('upcoming', 1, { occurred_on: '2026-12-14' }),
          line('upcoming', 2, { occurred_on: '2026-12-13' }),
          line('upcoming', 3, { occurred_on: '2026-12-15', title: null }),
        ],
        analysed_since: [],
      },
    })
    expect(comingUpLines(e, TODAY).map((l) => l.rank_in_section)).toEqual([1])
    expect(comingUpLines(null, TODAY)).toEqual([])
  })
})
